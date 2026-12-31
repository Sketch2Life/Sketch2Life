"""The Parent video pipeline (FEAT-093 plan Rev 2, section 4): plan, prepare, narrate, render, assemble, check.

One GPU container prepares every scene frame and then renders every scene (FEAT-094, ADR-0026): the two sets of models do
not fit on the card together, so the run never switches back. Narration runs beside both on its own thread, on a CPU
container.

Pure orchestration: every effect goes through a port, so the whole flow is tested with fakes.
"""

from __future__ import annotations

import contextlib
import heapq
import logging
import math
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, replace
from typing import Any

from sketch2life.application.video_pipeline.age_profile import (
    FPS,
    MAX_SCENE_FRAMES,
    MIN_SCENE_FRAMES,
    MIN_TOTAL_SECONDS,
    AgeBandProfile,
    profile_for_age_months,
)
from sketch2life.application.video_pipeline.call_sound import (
    LibraryCall,
    invitation_index,
    prepare_call,
    sound_index,
)
from sketch2life.application.video_pipeline.caption_plan import (
    CLAUSE_GAP_MS,
    Cue,
    LineAudio,
    build_cues,
    caption_prefix,
    clause_slot_ms,
    cue_words_match_script,
    extend_short_cues,
    lint_cues,
    split_clauses,
    to_webvtt,
    voice_chunks,
)
from sketch2life.application.video_pipeline.drawn_text import expected_drawn_text
from sketch2life.application.video_pipeline.learning_timeline import (
    profile_for_learning_source,
    timeline_from_learning,
)
from sketch2life.application.video_pipeline.narration_qc import (
    analyse_wav,
    audio_problems,
    normalize_for_tts,
)
from sketch2life.application.video_pipeline.ports import (
    AssembledVideo,
    AssembleJob,
    AssemblerPort,
    AssetSafetyRecorderPort,
    NarrationPort,
    PipelineResult,
    PlacedChunk,
    PreparedScene,
    SceneCheckPort,
    SceneClip,
    ScenePreparationPort,
    ScenePrepJob,
    SceneRenderJob,
    SceneRenderPort,
    VideoPipelineCancelled,
    VideoPipelineError,
    VideoSource,
    VideoValidatorPort,
    VoiceTempoPort,
)
from sketch2life.application.video_pipeline.staging_builder import StagingError, build_staging
from sketch2life.application.video_pipeline.story_timeline import TimelineError, TimelineLine
from sketch2life.application.video_pipeline.text_free_check import G4_TEXT_FREE_MISMATCH
from sketch2life.application.video_pipeline.timeline_planner import (
    LEAD_IN_MS,
    VideoTimelineGeneratorPort,
    plan_timeline,
)
from sketch2life.application.video_pipeline.told_rooms import in_told_rooms
from sketch2life.application.video_pipeline.video_plan import (
    ScenePlan,
    VideoPlan,
    apply_durations,
    apply_extensions,
    apply_stretches,
    build_video_plan,
)
from sketch2life.application.video_pipeline.visual_prompt_guard import (
    drawn_only_prompt,
    is_airborne,
    person_is_drawn,
)
from sketch2life.application.video_pipeline.word_timing import word_count, word_spans
from sketch2life.domain.drawn_text_check import DrawnText, TextMaskRegion
from sketch2life.domain.layer_beats import scene_beats, scene_facts
from sketch2life.domain.layer_scene import Beat
from sketch2life.domain.layer_stage import light_of, scene_words
from sketch2life.domain.learning_script import LearningScriptError, fits_voice, voice_tempo_of
from sketch2life.domain.video_direction import checked_direction

_LOG = logging.getLogger(__name__)
TAIL_AFTER_VOICE_MS = 80
NARRATION_ATTEMPTS = 2
_TOLERATED_AUDIO_PROBLEMS = frozenset({"AUDIO_SPEECH_RATE_OUT_OF_BAND", "AUDIO_EDGE_SILENCE"})
LINE_GAP_MS = 100
SENTENCE_PAUSE_MS = 60
# FEAT-098: a learning scene is rendered as long as its voice, up to this; beyond it the last frame
# is held.
MAX_MOTION_SCENE_SECONDS = 12
# The narration is slowed to about this many letters a second when the 30 s would otherwise hold
# long silences; the pause between clauses it leaves room for.
_PACE_LETTERS_PER_SECOND = 10.0
_PACE_BREATH_MS = 700
FRAME_WAIT_SECONDS = 90  # a cold checking model is not worth more waiting than this
# FEAT-094 phase 5 (FR-AI-06): a scene the check rejects is rendered again with a new seed at most
# this often.
VISUAL_REGENERATIONS = 2
VISUAL_CHECK_MODES = ("off", "report", "enforce")
REPORT_WAIT_SECONDS = 45.0  # report mode never holds a finished video back for a cold checker
_SEED_STEP = 7_919
# FEAT-093 Amendment C: one more try for a call that failed with a known outcome. An unknown
# dispatch outcome is never sent again, and input errors would only fail the same way.
STEP_ATTEMPTS = 2
_RETRYABLE_CODE_ENDINGS = ("_FAILED", "_TIMEOUT", "_OUTPUT_INVALID", "_OUTPUT_UNAVAILABLE", "_HASH_MISMATCH")

STAGE_PLANNING = "PLANNING"
STAGE_PREPARING = "PREPARING_SCENES"
STAGE_RENDERING = "RENDERING"
STAGE_NARRATING = "NARRATING"
STAGE_ASSEMBLING = "ASSEMBLING"
STAGE_CHECKING = "CHECKING"

ProgressCallback = Callable[[str, int | None, int], None]


def _retried[T](call: Callable[[], T], *, before_retry: Callable[[], None] | None = None) -> T:
    for attempt in range(1, STEP_ATTEMPTS + 1):
        try:
            return call()
        except VideoPipelineError as error:
            if attempt == STEP_ATTEMPTS or not error.code.endswith(_RETRYABLE_CODE_ENDINGS):
                raise
            if before_retry is not None:
                before_retry()
    raise AssertionError("unreachable")


@dataclass(frozen=True, slots=True)
class _LineAudioResult:
    line: TimelineLine
    lane: str
    scene_index: int
    chunks: tuple[tuple[bytes, int, int, int], ...]  # (wav, trim_head, trim_tail, speech_ms) per clause
    calls: tuple[LibraryCall | None, ...] = ()
    line_position: int = 0

    @property
    def clause_durations(self) -> tuple[int, ...]:
        return tuple(chunk[3] for chunk in self.chunks)

    def slots(self, labels: dict[str, str], max_cps: float, sentence_pause_ms: int = 0) -> tuple[int, ...]:
        """Clock time of each clause, long enough for its voice and for reading its captions.

        Sentence breaks can use quiet time already reserved for reading.
        """

        prefix = caption_prefix(self.lane, self.line.speaker_ref, labels)
        clauses = voice_chunks(self.line.text)
        slots = []
        calls = self.calls or (None,) * len(clauses)
        for position, (clause, duration) in enumerate(zip(clauses, self.clause_durations, strict=True)):
            slot = clause_slot_ms(clause, duration, max_cps=max_cps, prefix=prefix if position == 0 else "")
            call = calls[position]
            if call is not None:
                # The call is heard whole after the words, before anything else is said.
                slot = max(slot, call.offset_ms(duration) + call.duration_ms)
            if position < len(clauses) - 1 and clause.endswith((".", "!", "?", "…")):
                slot = max(slot, duration + CLAUSE_GAP_MS + sentence_pause_ms)
            slots.append(slot)
        return tuple(slots)


def _speaker_labels(source: VideoSource) -> dict[str, str]:
    """``speaker_ref`` codes (short, accent-free) mapped to the subject label they stand for."""

    from sketch2life.application.subject_role_scoring import fold

    labels: dict[str, str] = {}
    for subject in source.subjects:
        for token in fold(subject.label).split():
            if token != "con" and len(token) > 1:
                labels.setdefault(token, subject.label.removeprefix("con ").strip().capitalize())
    return labels


def _lay_out(
    source: VideoSource, timeline: Any, main: str
) -> tuple[VideoPlan, dict[str, str], tuple[dict[str, Any], tuple[str, ...]]]:
    """The scene plan (drawn-only prompts), the subject names and the staging of every scene."""

    plan = build_video_plan(timeline, story_sha256=source.story_sha256, main_entity_id=main)
    labels = {item.entity_id: item.label for item in source.subjects}
    person_drawn = person_is_drawn(labels.values())
    plan = replace(
        plan,
        scenes=tuple(
            replace(
                scene,
                visual_prompt=drawn_only_prompt(scene.visual_prompt, person_drawn=person_drawn),
                background_prompt=drawn_only_prompt(
                    scene.background_prompt, person_drawn=person_drawn
                ),
            )
            for scene in plan.scenes
        ),
    )
    secondary_ids = tuple(item.entity_id for item in source.subjects if item.entity_id != main)
    try:
        staging = build_staging(
            plan,
            subject_boxes=source.subject_boxes,
            secondary_ids=secondary_ids,
            grounded=not is_airborne(labels[main]),
        )
    except StagingError as error:
        raise VideoPipelineError(f"VIDEO_{error.code}") from None
    return plan, labels, (staging, secondary_ids)


def _prep_job(
    scene: ScenePlan,
    source: VideoSource,
    labels: dict[str, str],
    main: str,
    staged: tuple[dict[str, Any], tuple[str, ...]],
    plate_attempt: int = 0,
) -> ScenePrepJob:
    direction, light = _painting_of(source, scene.index)
    return ScenePrepJob(
        scene=scene,
        drawing_sha256=source.drawing_sha256,
        subject_labels=labels,
        subject_boxes=source.subject_boxes,
        main_entity_id=main,
        drawing_png=source.drawing_png,
        staging=staged[0],
        secondary_ids=staged[1],
        plate_attempt=plate_attempt,
        direction=direction,
        light=light,
    )


def _painting_of(source: VideoSource, index: int) -> tuple[Mapping[str, Any] | None, str]:
    """What a learning script asks to be painted for one scene, and the scene's light."""

    learning = source.learning or {}
    for scene, words in zip(learning.get("scenes", ()), scene_words(learning), strict=True):
        if words.index == index:
            asked = scene.get("direction")
            kept = checked_direction(asked)
            if asked is not None and kept is None:
                # Never silent: a dropped direction leaves the scene on plain paper.
                _LOG.error("video_direction_dropped scene=%s", index)
            return kept, light_of(words)
    return None, "day"


def _spoken_clauses(plan: VideoPlan) -> list[str]:
    """Every clause of a plan as the narrator is asked for it, each once, in order."""

    return list(
        dict.fromkeys(
            normalize_for_tts(clause).spoken
            for scene in plan.scenes
            for line in scene.lines
            for clause in voice_chunks(line.text)
        )
    )


def prepare_ahead(
    source: VideoSource, preparation: Any, renderer: Any, narration: Any = None
) -> int:
    """FEAT-098: while the adult reviews a learning script, ask for what its video will need: the
    voice (FEAT-101), the scene pictures and a loaded renderer. Nothing is waited for; the number
    of scenes asked for is returned. A port that cannot work ahead is left out.

    Only a learning script is planned without a model, so everything can be asked for exactly as
    the run will.
    """

    if not source.learning:
        return 0
    main = next((item.entity_id for item in source.subjects if item.role == "main"), None)
    if main is None:
        raise VideoPipelineError("VIDEO_MAIN_SUBJECT_MISSING")
    try:
        timeline = timeline_from_learning(source)
    except TimelineError as error:
        raise VideoPipelineError(f"VIDEO_PLAN_{error.code}") from None
    plan, labels, staged = _lay_out(source, timeline, main)
    speak = getattr(narration, "prepare_ahead", None)
    if speak is not None:
        with contextlib.suppress(VideoPipelineError):  # the video run asks for it again
            speak(_spoken_clauses(plan))
    paint = getattr(preparation, "prepare_ahead", None)
    if paint is not None:
        for scene in plan.scenes:
            paint(_prep_job(scene, source, labels, main, staged))
    prime = getattr(renderer, "prime", None)
    if prime is not None:
        prime([scene.visual_prompt for scene in plan.scenes])
    return len(plan.scenes)


def _motion_family(renderer: object, jobs: Mapping[int, SceneRenderJob]) -> str | None:
    read = getattr(renderer, "motion_family", None)
    return None if read is None else read(tuple(jobs.values()))


class VideoPipeline:
    def __init__(
        self,
        *,
        timeline_generator: VideoTimelineGeneratorPort,
        preparation: ScenePreparationPort,
        renderer: SceneRenderPort,
        narration: NarrationPort,
        assembler: AssemblerPort,
        validator: VideoValidatorPort,
        scene_check: SceneCheckPort | None = None,
        check_mode: str = "off",
        report_wait_seconds: float = REPORT_WAIT_SECONDS,
        frame_wait_seconds: float = FRAME_WAIT_SECONDS,
        voice_tempo: VoiceTempoPort | None = None,
    ) -> None:
        self._tempo = voice_tempo
        self._generator = timeline_generator
        self._preparation = preparation
        self._renderer = renderer
        self._narration = narration
        self._assembler = assembler
        self._validator = validator
        if check_mode not in VISUAL_CHECK_MODES:
            raise ValueError("VIDEO_CHECK_MODE_INVALID")
        self._scene_check = scene_check if check_mode != "off" else None
        self._check_mode = check_mode
        self._report_wait = report_wait_seconds
        self._frame_wait = frame_wait_seconds

    def run(
        self,
        source: VideoSource,
        *,
        progress: ProgressCallback | None = None,
        cancelled: Callable[[], bool] | None = None,
        safety: AssetSafetyRecorderPort | None = None,
        drawn_text_check: bool = False,
        text_free_check: bool = False,
    ) -> PipelineResult:
        if text_free_check and not drawn_text_check:
            raise VideoPipelineError(G4_TEXT_FREE_MISMATCH)
        if source.learning:
            # Words that put the subject inside a room of the story show that room.
            source = replace(source, learning=in_told_rooms(source.learning))
        def report(stage: str, scene: int | None, count: int) -> None:
            if progress is not None:
                progress(stage, scene, count)

        def check_cancel() -> None:
            if cancelled is not None and cancelled():
                raise VideoPipelineCancelled()

        profile = (
            profile_for_learning_source(source)
            if source.learning else profile_for_age_months(source.age_months)
        )
        main = next((item.entity_id for item in source.subjects if item.role == "main"), None)
        if main is None:
            raise VideoPipelineError("VIDEO_MAIN_SUBJECT_MISSING")

        tempo = self._checked_tempo(source, profile)
        report(STAGE_PLANNING, None, profile.scene_count)
        check_cancel()
        self._warm_up()
        try:
            # FEAT-094: a learning script is spoken as the adult confirmed it; older stories are
            # planned by a model.
            timeline = (
                timeline_from_learning(source)
                if source.learning
                else plan_timeline(
                    profile=profile,
                    story=source.story,
                    subjects=source.subjects,
                    activity=source.activity,
                    topic=source.topic,
                    generator=self._generator,
                )
            )
        except TimelineError as error:
            raise VideoPipelineError(f"VIDEO_PLAN_{error.code}") from None
        plan, labels, staged = _lay_out(source, timeline, main)
        count = len(plan.scenes)

        looker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="video-check")
        c2 = ThreadPoolExecutor(
            # FEAT-101: a preparation that mostly waits for pictures works on several scenes at once.
            max_workers=max(1, getattr(self._preparation, "parallel", 1)),
            thread_name_prefix="video-prepare",
        )
        voice = ThreadPoolExecutor(max_workers=1, thread_name_prefix="video-voice")
        try:
            prep: dict[int, Future[PreparedScene]] = {}
            batch_prepare = getattr(self._preparation, "prepare_many", None)
            narration_future = voice.submit(self._narrate_all, plan, profile, source, tempo)
            if batch_prepare is not None:
                prep_jobs = [_prep_job(scene, source, labels, main, staged) for scene in plan.scenes]
                prepared_batch = c2.submit(lambda: _retried(lambda: batch_prepare(prep_jobs)))
            else:
                prepared_batch = None
                for scene in plan.scenes:
                    prep[scene.index] = c2.submit(self._prepare, scene, source, labels, main, staged)

            def check_step() -> None:
                check_cancel()
                if narration_future.done():
                    narration_future.result()  # a narration failure surfaces now, before more GPU work

            prepared: dict[int, PreparedScene] = {}
            frame_checks: dict[int, Future[tuple[str, ...]]] = {}
            look = getattr(self._scene_check, "check_keyframe", None)
            batch = None
            for position, scene in enumerate(plan.scenes):
                check_step()
                report(STAGE_PREPARING, scene.index, count)
                if batch is None and prepared_batch is not None:
                    batch = prepared_batch.result()
                    if len(batch) != count:
                        raise VideoPipelineError("VIDEO_SCENE_PREPARE_OUTPUT_INVALID")
                item = prepared[scene.index] = batch[position] if batch is not None else prep[scene.index].result()
                if look is not None and item.background == "AI":
                    # Looked at on the checking container while the next frame is prepared.
                    frame_checks[scene.index] = looker.submit(look, source.drawing_png, item.keyframe_png)
            for index in self._bad_backgrounds(frame_checks):
                check_step()
                scene = next(item for item in plan.scenes if item.index == index)
                # No new progress report: the shown preparation count must not go backwards.
                prepared[index] = c2.submit(self._prepare, scene, source, labels, main, staged, 1).result()
            backgrounds = {index: item.background for index, item in prepared.items()}
            # Sent only now: it loads the renderer, which takes the GPU from preparation.
            self._prime([scene.visual_prompt for scene in plan.scenes])
            spoken: _Slots = {}
            fits_motion = getattr(self._renderer, "fits_voice", False)
            if source.learning or fits_motion:
                # Use measured timing before rendering any motion tied to the words.
                check_step()
                if not narration_future.done():
                    report(STAGE_NARRATING, None, count)
                line_audio = self._fitting_calls(narration_future.result(), prepared)
                if fits_motion:
                    line_audio = self._pace_for_continuity(line_audio)
                spoken = _slots(line_audio, profile, source)
                plan = _start_lines_at_scene_lead(plan)
                if fits_motion:
                    plan, spoken = self._fitted(plan, spoken)
                else:
                    plan = self._lengthened(plan, spoken)
                _check_band_length(plan, spoken, profile)
                plan = _time_scene_lines(plan, spoken)
            clips: list[SceneClip] = []
            words = scene_words(source.learning or {})
            jobs = {
                scene.index: SceneRenderJob(
                    scene=scene,
                    keyframe_png=prepared[scene.index].keyframe_png,
                    storyboard_sha256=plan.story_sha256,
                    scene_count=count,
                    beats=_beats(scene, spoken, source),
                    age_months=source.age_months,
                    layers=prepared[scene.index].layers,
                    words=words,
                )
                for scene in plan.scenes
            }
            expected_text = None
            if drawn_text_check:
                read_subject = getattr(self._renderer, "prepared_subject", None)
                readings = (
                    {index: read_subject(job) for index, job in jobs.items()}
                    if read_subject else {}
                )
                expected_text = expected_drawn_text(source, tuple(jobs.values()), readings)
                jobs = {
                    index: replace(
                        job, expected_drawn_text=expected_text, text_free_check=text_free_check,
                    )
                    for index, job in jobs.items()
                }
            check_assets = getattr(self._renderer, "check_safety_assets", None)
            if not callable(check_assets):
                raise VideoPipelineError("G3_UNKNOWN")
            check_step()
            if safety is None:
                check_assets(tuple(jobs.values()))
            else:
                check_assets(
                    tuple(jobs.values()),
                    record=safety.record_assets,
                    history=safety.asset_history,
                )
            checks: dict[int, Future[tuple[str, ...]]] = {}
            # A batch-capable renderer gets all scenes unless per-scene checking is enabled.
            many = None if self._scene_check else getattr(self._renderer, "render_many", None)
            if many is None:
                for index, job in jobs.items():
                    check_step()
                    report(STAGE_RENDERING, index, count)
                    clip = _retried(
                        lambda job=job: self._renderer.render(job), before_retry=check_cancel,
                    )
                    clips.append(clip)
                    if self._scene_check is not None:
                        checks[index] = looker.submit(
                            self._scene_check.check, clip, job.keyframe_png,
                        )
            else:
                drawn: set[int] = set()

                def scene_drawn(index: int) -> None:
                    drawn.add(index)
                    if len(drawn) < count:
                        report(STAGE_RENDERING, plan.scenes[len(drawn)].index, count)

                report(STAGE_RENDERING, plan.scenes[0].index, count)
                clips = list(
                    _retried(
                        lambda: many(list(jobs.values()), on_done=scene_drawn, check=check_step),
                        before_retry=check_cancel,
                    )
                )
            findings = self._findings(checks)
            if self._check_mode == "enforce":
                clips, findings = self._regenerate(clips, jobs, findings, check_step)
                if findings:
                    raise VideoPipelineError("VIDEO_SCENE_VISUAL_CHECK_FAILED")
            check_cancel()
            if not narration_future.done():
                report(STAGE_NARRATING, None, count)
            line_audio = self._fitting_calls(narration_future.result(), prepared)
        finally:
            looker.shutdown(wait=False, cancel_futures=True)
            c2.shutdown(wait=True, cancel_futures=True)
            voice.shutdown(wait=True, cancel_futures=True)

        report(STAGE_ASSEMBLING, None, count)
        check_cancel()
        if not spoken:
            plan = _start_lines_at_scene_lead(plan)
        placements = spoken or _slots(line_audio, profile, source)
        plan, chunks, cues, effects = self._place(plan, profile, placements, source)
        soundbed = getattr(self._renderer, "soundbed", None)
        on_top = getattr(self._renderer, "captions_on_top", None)
        assembly = AssembleJob(
            plan=plan, clips=tuple(clips), chunks=tuple(chunks), cues=tuple(cues),
            # Part overlays use the renderer's spoken beats. Assembler labels have fixed timing.
            expected_drawn_text=expected_text,
            text_free_check=text_free_check,
            bed=None if soundbed is None else soundbed(plan, None),
            effects=tuple(effects),
            captions_top=bool(on_top is not None and on_top(plan)),
        )
        assemble_recorded = getattr(self._assembler, "assemble_recorded", None)
        assembled: AssembledVideo | None = (
            assemble_recorded(assembly) if drawn_text_check and assemble_recorded else None
        )
        if text_free_check and (
            assembled is None or not assembled.published_master or not assembled.text_free_video
        ):
            raise VideoPipelineError(G4_TEXT_FREE_MISMATCH)
        video = self._assembler.assemble(assembly) if assembled is None else assembled.video
        # G4: hashed again after composition, so an asset swapped since its check has no receipt.
        composed_assets = getattr(self._renderer, "composed_assets", None)
        composed = (
            composed_assets(tuple(jobs.values()))
            if safety is not None and composed_assets is not None else None
        )

        report(STAGE_CHECKING, None, count)
        check_cancel()
        validation = self._validator.validate(video, plan)
        if validation.failure_code is not None or not (
            validation.technical_ok and validation.consistency_ok and validation.safety_ok
        ):
            raise VideoPipelineError(validation.failure_code or "VIDEO_VALIDATION_FAILED")
        return PipelineResult(
            video=video,
            captions_vtt=to_webvtt(cues),
            cues=tuple(cues),
            plan=plan,
            report=validation,
            backgrounds=backgrounds,
            findings=findings,
            assembly=assembly,
            composed=composed,
            motion_family=_motion_family(self._renderer, jobs),
            voice_tempo=tempo,
            drawn_text=None if assembled is None else _published_drawn_text(assembly, assembled),
            expected_drawn_text=expected_text,
            text_free_video=assembled.text_free_video if text_free_check and assembled else None,
            published_master=assembled.published_master if text_free_check and assembled else None,
            text_mask_regions=published_text_mask_regions(assembly, assembled)
            if text_free_check and assembled else None,
            dropped_labels=0 if assembled is None else (
                assembled.dropped_labels + sum(clip.dropped_labels for clip in clips)
            ),
        )

    def _bad_backgrounds(self, checks: dict[int, Future[tuple[str, ...]]]) -> list[int]:
        """Scenes whose painted background is rejected. Decided before the renderer takes the preparation's GPU."""

        if not checks:
            return []
        wait(checks.values(), timeout=self._frame_wait)
        for future in checks.values():
            future.cancel()  # a check that has not started yet must not delay the scene checks that follow
        return sorted(
            index
            for index, future in checks.items()
            if future.done() and not future.cancelled() and future.exception() is None and future.result()
        )

    def _findings(self, checks: dict[int, Future[tuple[str, ...]]]) -> dict[int, tuple[str, ...]]:
        """What the checks saw. A check that cannot run reports nothing: it must never fail a video by itself."""

        if not checks:
            return {}
        wait(checks.values(), timeout=None if self._check_mode == "enforce" else self._report_wait)
        findings: dict[int, tuple[str, ...]] = {}
        for index, future in checks.items():
            if future.done() and not future.cancelled() and future.exception() is None and future.result():
                findings[index] = tuple(future.result())
        return findings

    def _regenerate(
        self,
        clips: list[SceneClip],
        jobs: dict[int, SceneRenderJob],
        findings: dict[int, tuple[str, ...]],
        check_step: Callable[[], None],
    ) -> tuple[list[SceneClip], dict[int, tuple[str, ...]]]:
        by_index = {clip.scene_index: clip for clip in clips}
        remaining: dict[int, tuple[str, ...]] = {}
        for index, problems in findings.items():
            for attempt in range(1, VISUAL_REGENERATIONS + 1):
                check_step()
                scene = replace(jobs[index].scene, seed=(jobs[index].scene.seed + attempt * _SEED_STEP) % 2_147_483_647)
                job = replace(jobs[index], scene=scene)
                by_index[index] = _retried(lambda job=job: self._renderer.render(job))
                try:
                    problems = tuple(self._scene_check.check(by_index[index], job.keyframe_png))
                except VideoPipelineError:
                    problems = ()
                if not problems:
                    break
            if problems:
                remaining[index] = problems
        return [by_index[clip.scene_index] for clip in clips], remaining

    def _warm_up(self) -> None:
        """Start the video container while the timeline is planned, so its cold start overlaps it (best effort)."""

        warm_up = getattr(self._preparation, "warm_up", None)
        if callable(warm_up):
            with contextlib.suppress(Exception):
                warm_up()

    def _prime(self, prompts: list[str]) -> None:
        """Load the renderer with every scene prompt encoded (best effort)."""

        prime = getattr(self._renderer, "prime", None)
        if callable(prime):
            with contextlib.suppress(Exception):
                prime(prompts)

    # ----------------------------------------------------------- preparation
    def _prepare(
        self,
        scene: ScenePlan,
        source: VideoSource,
        labels: dict[str, str],
        main: str,
        staged: tuple[dict[str, Any], tuple[str, ...]],
        plate_attempt: int = 0,
    ) -> PreparedScene:
        job = _prep_job(scene, source, labels, main, staged, plate_attempt)
        return _retried(lambda: self._preparation.prepare(job))

    def _checked_tempo(self, source: VideoSource, profile: AgeBandProfile) -> float:
        """The tempo of the stored story, refused before any work: a run never falls back to 1.0,
        because the accepted lengths assume the stored tempo."""

        try:
            tempo = voice_tempo_of(source.learning)
        except LearningScriptError:
            raise VideoPipelineError("VIDEO_NARRATION_TEMPO_INVALID") from None
        if tempo == 1.0:
            return tempo
        if not fits_voice(profile.scene_count, profile.scene_seconds):
            raise VideoPipelineError("VIDEO_NARRATION_TEMPO_INVALID")
        if self._tempo is None:
            raise VideoPipelineError("VIDEO_NARRATION_TEMPO_UNAVAILABLE")
        return tempo

    def _fitting_calls(
        self, line_audio: list[_LineAudioResult], prepared: Mapping[int, Any]
    ) -> list[_LineAudioResult]:
        """The voice without the library's call where what is drawn has none (a sailing boat has
        no ship's horn). Asked here: the voice is made while the drawing is still being read."""

        takes = getattr(self._renderer, "takes_call", None)
        if takes is None or all(takes(item.layers) for item in prepared.values()):
            return line_audio
        return [replace(result, calls=()) for result in line_audio]

    def _narrate_all(
        self, plan: VideoPlan, profile: AgeBandProfile, source: VideoSource, tempo: float = 1.0
    ) -> list[_LineAudioResult]:
        ready = self._spoken_together(_spoken_clauses(plan))
        eligible = [
            (scene.index, clause if plan.main_entity_id in scene.subjects else None)
            for scene in plan.scenes for line in scene.lines for clause in voice_chunks(line.text)
        ]
        called_at = None
        if source.call_sound:
            called_at = invitation_index([clause or "" for _, clause in eligible])
            if called_at is None:
                # The call is heard where the words tell of it, never over a line about
                # something else.
                called_at = sound_index([clause or "" for _, clause in eligible])
            if called_at is None:
                # Prefer an outdoor scene. The opening can still be on the drawing paper.
                called_at = next((i for i, (scene, clause) in enumerate(eligible) if scene > 1 and clause), None)
                if called_at is None:
                    called_at = next((i for i, (_, clause) in enumerate(eligible) if clause), None)
        results: list[_LineAudioResult] = []
        number = 0
        for scene in plan.scenes:
            for position, line in enumerate(scene.lines):
                lane = "dialogue" if line.speaker_ref else "narration"
                chunks = []
                calls: list[LibraryCall | None] = []
                for clause in voice_chunks(line.text):
                    chunk = self._synthesize_checked(clause, profile, ready, tempo)
                    call = None
                    if number == called_at and source.call_sound:
                        try:
                            call = prepare_call(source.call_sound, chunk[0])
                        except ValueError:
                            _LOG.warning("call_sound_skipped code=CALL_SOUND_UNREADABLE")
                    chunks.append(chunk)
                    calls.append(call)
                    number += 1
                results.append(
                    _LineAudioResult(
                        line=line, lane=lane, scene_index=scene.index, chunks=tuple(chunks),
                        calls=tuple(calls), line_position=position,
                    )
                )
        return results

    def _spoken_together(self, spoken: list[str]) -> dict[str, bytes]:
        """The voice of every clause from one call (FEAT-101); none when the narrator cannot or the
        call fails, and each clause is then asked for alone."""

        together = getattr(self._narration, "synthesize_many", None)
        if together is None:
            return {}
        try:
            return dict(zip(spoken, together(spoken), strict=True))
        except VideoPipelineError:
            return {}

    def _synthesize_checked(
        self, clause: str, profile: AgeBandProfile, ready: dict[str, bytes], tempo: float = 1.0
    ) -> tuple[bytes, int, int, int]:
        spoken = normalize_for_tts(clause).spoken
        last_problem = "AUDIO_UNKNOWN"
        for attempt in range(NARRATION_ATTEMPTS):
            wav = ready.get(spoken) if attempt == 0 else None
            if wav is None:
                wav = _retried(lambda: self._narration.synthesize(spoken))
            if tempo != 1.0:
                # Before measuring, so quality checks, trimming, fitting, captions and the track
                # all see the same audio.
                assert self._tempo is not None  # checked at the start of the run
                wav = self._tempo.stretch(wav, tempo)
            try:
                measured = analyse_wav(wav)
            except ValueError as error:
                last_problem = str(error)
                continue
            problems = audio_problems(measured, spoken_text=spoken, profile=profile)
            # Single clauses are short, so the speech-rate band is relaxed to the whole range of the three bands; silence
            # at the edges is cut off by the assembler.
            problems = [item for item in problems if item not in _TOLERATED_AUDIO_PROBLEMS]
            if not problems:
                speech = measured.duration_ms - measured.leading_silence_ms - measured.trailing_silence_ms
                return wav, measured.leading_silence_ms, measured.trailing_silence_ms, speech
            last_problem = problems[0]
        raise VideoPipelineError(f"VIDEO_NARRATION_{last_problem}")

    def _pace_for_continuity(self, lines: list[_LineAudioResult]) -> list[_LineAudioResult]:
        """Use spare time in the 30-second floor for speech when the source voice is fast."""

        pace = getattr(self._tempo, "pace", None)
        if pace is None:
            return lines
        chunks = [chunk for line in lines for chunk in line.chunks]
        speech_ms = sum(chunk[3] for chunk in chunks)
        letters = sum(char.isalnum() for line in lines for char in line.line.text)
        # Leave a breath between clauses and keep the resulting pace conversational. A voice that
        # is left short spreads the rest of the 30 s as silences over 1.2 s: a slower, still
        # conversational pace (about 10 letters a second) keeps every pause near a breath.
        wanted = min(
            MIN_TOTAL_SECONDS * 1000 - _PACE_BREATH_MS * (len(chunks) + 1),
            letters * 1000 / _PACE_LETTERS_PER_SECOND,
        )
        speed = max(0.72, speech_ms / wanted) if wanted > 0 else 1.0
        if speed >= 0.97:
            return lines

        def slowed(chunk: tuple[bytes, int, int, int]) -> tuple[bytes, int, int, int]:
            wav = pace(chunk[0], round(speed, 3))
            measured = analyse_wav(wav)
            head, tail = measured.leading_silence_ms, measured.trailing_silence_ms
            return wav, head, tail, measured.duration_ms - head - tail

        try:
            return [replace(line, chunks=tuple(slowed(chunk) for chunk in line.chunks)) for line in lines]
        except (VideoPipelineError, ValueError) as error:
            _LOG.warning("video_narration_pace_unavailable error=%s", type(error).__name__)
            return lines

    # ----------------------------------------------------------- placement
    def _lengthened(
        self,
        plan: VideoPlan,
        slots: _Slots,
    ) -> VideoPlan:
        """The plan with each scene as long as its voice, up to the longest rendered motion."""

        needed = _frames_needed(plan, slots)
        longest = MAX_MOTION_SCENE_SECONDS * FPS
        extra = {
            scene.index: min(needed[scene.index], longest - scene.target_frames)
            for scene in plan.scenes
            if scene.index in needed and scene.target_frames < longest
        }
        if not extra:
            return plan
        try:
            return apply_extensions(plan, extra)
        except ValueError as error:
            raise VideoPipelineError(f"VIDEO_NARRATION_{error}") from None

    def _fitted(
        self,
        plan: VideoPlan,
        slots: _Slots,
    ) -> tuple[VideoPlan, _Slots]:
        """Fit motion to the voice and spread any remaining time across breaks."""

        frames, padded = _spread_fitted_padding(plan, slots)
        try:
            return apply_durations(plan, frames), padded
        except ValueError as error:
            raise VideoPipelineError(f"VIDEO_NARRATION_{error}") from None

    def _place(
        self,
        plan: VideoPlan,
        profile: AgeBandProfile,
        slots: _Slots,
        source: VideoSource,
    ) -> tuple[VideoPlan, list[PlacedChunk], list[Cue], list[PlacedChunk]]:
        labels = _speaker_labels(source)
        # Pass 1: what the voice still needs beyond the clip is held on the last frame.
        extra = _frames_needed(plan, slots)
        try:
            plan = apply_stretches(plan, extra) if extra else plan
        except ValueError as error:
            raise VideoPipelineError(f"VIDEO_NARRATION_{error}") from None

        # Pass 2: absolute placement on the final clock (longer scenes moved the later ones and
        # their lines).
        placements: list[LineAudio] = []
        chunks: list[PlacedChunk] = []
        effects: list[PlacedChunk] = []
        plan = _time_scene_lines(plan, slots)
        for scene in plan.scenes:
            for position, line in enumerate(scene.lines):
                result, line_slots = slots[scene.index, position]
                placements.append(
                    LineAudio(
                        line=line,
                        lane=result.lane,
                        placed_start_ms=line.start_ms,
                        clause_durations_ms=result.clause_durations,
                        clause_slots_ms=line_slots,
                    )
                )
                clause_start = line.start_ms
                calls = result.calls or (None,) * len(result.chunks)
                for (wav, head, tail, speech), slot, call in zip(result.chunks, line_slots, calls, strict=True):
                    chunks.append(PlacedChunk(clause_start, wav, head, tail, speech))
                    if call is not None:
                        offset = clause_start + call.offset_ms(speech)
                        room = scene.start_ms + scene.duration_ms - offset
                        effects.append(PlacedChunk(offset, call.wav, 0, 0, min(call.duration_ms, room)))
                    clause_start += slot
        cues = build_cues(placements, speaker_labels=labels, max_cps=profile.caption_max_cps)
        cues = extend_short_cues(
            cues, duration_ms=plan.total_ms, max_cps=profile.caption_max_cps,
            scene_ends_ms=[scene.start_ms + scene.duration_ms for scene in plan.scenes],
        )
        if not cues or not cue_words_match_script(
            [placement.line for placement in placements], cues, speaker_labels=labels
        ):
            raise VideoPipelineError("VIDEO_CAPTIONS_INCOMPLETE")
        problems = lint_cues(cues, duration_ms=plan.total_ms, max_cps=profile.caption_max_cps)
        if problems:
            raise VideoPipelineError(f"VIDEO_CAPTIONS_{problems[0]}")
        return plan, chunks, cues, effects


def _published_drawn_text(
    assembly: AssembleJob, assembled: AssembledVideo,
) -> tuple[DrawnText, ...] | None:
    if assembled.drawn_text is None:
        return None
    records = list(assembled.drawn_text)
    clips = {clip.scene_index: clip for clip in assembly.clips}
    for scene in assembly.plan.scenes:
        clip = clips[scene.index]
        if clip.drawn_text is None:
            return None
        start = scene.start_frame * 1000 / FPS
        last_frame = (scene.target_frames - 1) * 1000 / FPS
        for record in clip.drawn_text:
            if record.start_ms > last_frame:
                continue  # the assembler trims any extra frames
            held = scene.hold_frames if record.start_ms == last_frame else 0
            records.append(replace(
                record, start_ms=start + record.start_ms,
                end_ms=start + record.end_ms + held * 1000 / FPS,
            ))
    return tuple(records)


def published_text_mask_regions(
    assembly: AssembleJob, assembled: AssembledVideo,
) -> tuple[TextMaskRegion, ...] | None:
    if assembled.text_mask_regions is None:
        return None
    regions = list(assembled.text_mask_regions)
    clips = {clip.scene_index: clip for clip in assembly.clips}
    for scene in assembly.plan.scenes:
        clip_regions = clips[scene.index].text_mask_regions
        if clip_regions is None:
            return None
        for region in clip_regions:
            frame = round(region.start_ms * FPS / 1000)
            if frame >= scene.target_frames:
                continue
            end = round(region.end_ms * FPS / 1000)
            if end == scene.target_frames:
                end += scene.hold_frames
            regions.append(replace(
                region, start_ms=(scene.start_frame + frame) * 1000 / FPS,
                end_ms=(scene.start_frame + end) * 1000 / FPS,
            ))
    return tuple(regions)


_Slots = dict[tuple[int, int], tuple[_LineAudioResult, tuple[int, ...]]]


def _start_lines_at_scene_lead(plan: VideoPlan) -> VideoPlan:
    """Replace estimated line offsets with the scene lead and the measured speech clock."""

    return replace(plan, scenes=tuple(
        replace(scene, lines=tuple(replace(line, start_ms=scene.start_ms + LEAD_IN_MS) for line in scene.lines))
        for scene in plan.scenes
    ))


def _spread_fitted_padding(plan: VideoPlan, slots: _Slots) -> tuple[dict[int, int], _Slots]:
    """Use the shortest gaps first when speech and captions need less than the duration floor."""

    frames: dict[int, int] = {}
    padding: dict[tuple[int, int, int], int] = {}
    boundaries: list[tuple[int, int, int, int]] = []

    def add_frame(gaps: list[tuple[int, int, int, int]]) -> None:
        gap, index, line, clause = heapq.heappop(gaps)
        frames[index] += 1
        key = (index, line, clause)
        added = padding.get(key, 0)
        padding[key] = added + 1
        frame_ms = round((added + 1) * 1000 / FPS) - round(added * 1000 / FPS)
        if frames[index] < MAX_SCENE_FRAMES:
            heapq.heappush(gaps, (gap + frame_ms, index, line, clause))

    for scene in plan.scenes:
        index = scene.index
        needed_ms = _voice_end_ms(scene, slots) - scene.start_ms + TAIL_AFTER_VOICE_MS
        frames[index] = min(math.ceil(needed_ms * FPS / 1000), MAX_SCENE_FRAMES)
        if frames[index] == MAX_SCENE_FRAMES:
            continue
        gaps = []
        for line_position in range(len(scene.lines)):
            result, line_slots = slots[index, line_position]
            for clause, (slot, speech) in enumerate(zip(line_slots, result.clause_durations, strict=True)):
                gap = slot - speech
                if clause < len(line_slots) - 1:
                    gaps.append((gap, index, line_position, clause))
                elif line_position < len(scene.lines) - 1:
                    gaps.append((gap + LINE_GAP_MS, index, line_position, clause))
                else:
                    tail = round(frames[index] * 1000 / FPS) - needed_ms + TAIL_AFTER_VOICE_MS
                    next_lead = LEAD_IN_MS if scene != plan.scenes[-1] else 0
                    gaps.append((gap + tail + next_lead, index, -1, -1))
        heapq.heapify(gaps)
        while frames[index] < MIN_SCENE_FRAMES:
            add_frame(gaps)
        boundaries.extend(gaps)

    heapq.heapify(boundaries)
    for _ in range(MIN_TOTAL_SECONDS * FPS - sum(frames.values())):
        while boundaries and frames[boundaries[0][1]] == MAX_SCENE_FRAMES:
            heapq.heappop(boundaries)
        if not boundaries:
            break
        add_frame(boundaries)
    padded = {
        (index, line): (result, tuple(
            slot + math.floor(padding.get((index, line, clause), 0) * 1000 / FPS)
            for clause, slot in enumerate(line_slots)
        ))
        for (index, line), (result, line_slots) in slots.items()
    }
    return frames, padded


def _slots(
    line_audio: Sequence[_LineAudioResult], profile: AgeBandProfile, source: VideoSource
) -> _Slots:
    """The clock time of every clause of every line, by scene and line text."""

    labels = _speaker_labels(source)
    # FEAT-094: the child gets a breath between two ideas.
    pause = SENTENCE_PAUSE_MS if source.learning else 0
    return {
        (result.scene_index, result.line_position): (
            result,
            result.slots(labels, profile.caption_max_cps, pause),
        )
        for result in line_audio
    }


def _timed_lines(scene: ScenePlan, slots: _Slots) -> tuple[TimelineLine, ...]:
    lines = []
    cursor = scene.start_ms
    for position, line in enumerate(scene.lines):
        start = max(line.start_ms, cursor)
        end = start + sum(slots[scene.index, position][1])
        lines.append(replace(line, start_ms=start, end_ms=end))
        cursor = end + LINE_GAP_MS
    return tuple(lines)


def _time_scene_lines(plan: VideoPlan, slots: _Slots) -> VideoPlan:
    return replace(plan, scenes=tuple(replace(scene, lines=_timed_lines(scene, slots)) for scene in plan.scenes))


def _voice_end_ms(scene: ScenePlan, slots: _Slots) -> int:
    """When the last line of a scene has been spoken and read, on the master clock."""

    return _timed_lines(scene, slots)[-1].end_ms


def _frames_needed(plan: VideoPlan, slots: _Slots) -> dict[int, int]:
    """Frames each scene lacks for its voice and the breath after it (fitting scenes left out)."""

    needed: dict[int, int] = {}
    for scene in plan.scenes:
        voice_end_ms = _voice_end_ms(scene, slots) + TAIL_AFTER_VOICE_MS
        missing_ms = voice_end_ms - (scene.start_ms + scene.duration_ms)
        if missing_ms > 0:
            needed[scene.index] = math.ceil(missing_ms * FPS / 1000)
    return needed


def _check_band_length(plan: VideoPlan, slots: _Slots, profile: AgeBandProfile) -> None:
    """Check 2 (story plan Rev7 F): alert above the band target, fail above the hard maximum.

    Only scene numbers and planned lengths are logged.
    """
    held = _frames_needed(plan, slots)  # what placement will still add on the last frames
    frames = {
        scene.index: scene.target_frames + scene.hold_frames + held.get(scene.index, 0)
        for scene in plan.scenes
    }
    total = sum(frames.values())
    scenes = ",".join(f"{index}:{count / FPS:.2f}" for index, count in frames.items())
    for index, count in frames.items():
        if count > profile.scene_seconds * FPS:
            _LOG.info("video_plan_long_scene scene=%d seconds=%.2f", index, count / FPS)
    if total > profile.hard_max_seconds * FPS:
        _LOG.error("video_plan_refused code=VIDEO_PLAN_OVER_BAND_LIMIT scenes=%s", scenes)
        raise VideoPipelineError("VIDEO_PLAN_OVER_BAND_LIMIT")
    if total > profile.total_seconds * FPS:
        _LOG.error(
            "operational_alert code=VIDEO_PLAN_OVER_BAND_TARGET total_seconds=%.2f scenes=%s",
            total / FPS, scenes,
        )


def _beats(scene: ScenePlan, slots: _Slots, source: VideoSource) -> tuple[Beat, ...]:
    """When each sentence of a learning scene is spoken, from the scene's start (FEAT-099)."""

    if not slots:
        return ()
    Spans = tuple[tuple[int, int], ...]
    clauses: list[tuple[str, int, int, Spans, Spans]] = []
    for position, line in enumerate(scene.lines):
        result, line_slots = slots[scene.index, position]
        start = line.start_ms
        texts = voice_chunks(line.text)
        called = result.calls or (None,) * len(result.chunks)
        for text, chunk, call, slot in zip(texts, result.chunks, called, line_slots, strict=True):
            wav, head, _tail, speech = chunk
            begins = min(start - scene.start_ms, scene.duration_ms)
            bursts = () if call is None else tuple(
                (first + call.offset_ms(speech), min(end + call.offset_ms(speech), scene.duration_ms - begins))
                for first, end in call.bursts_ms if first + call.offset_ms(speech) < scene.duration_ms - begins
            )
            # The mouth keeps time with the voice itself, word by word, and with the call.
            words = word_spans(wav, head, speech, word_count(text))
            # The actions still follow each clause of the chunk, timed by its own words.
            parts = split_clauses(text)
            if len(parts) < 2 or len(words) != word_count(text):
                parts = [text]
            taken = 0
            for at, part in enumerate(parts):
                last = at == len(parts) - 1
                count = word_count(part)
                own = words[taken:taken + count]
                taken += count
                offset = own[0][0] if at and own else 0
                ends = speech if last or not own else own[-1][1]
                clauses.append((
                    part, min(begins + offset, scene.duration_ms),
                    min(begins + ends, scene.duration_ms),
                    tuple((start_ms - offset, end_ms - offset) for start_ms, end_ms in own),
                    bursts if at == 0 else (),
                ))
            start += slot
    learning = source.learning or {}
    direction, _light = _painting_of(source, scene.index)
    return scene_beats(clauses, scene_facts(learning, scene.index), visible_parts=direction is not None)


__all__ = [
    "SENTENCE_PAUSE_MS",
    "STAGE_ASSEMBLING",
    "STAGE_CHECKING",
    "STAGE_NARRATING",
    "STAGE_PLANNING",
    "STAGE_PREPARING",
    "STAGE_RENDERING",
    "VideoPipeline",
]
