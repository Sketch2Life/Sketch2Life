"""FEAT-099 P5: sentence timings for the layers engine, part cutting and the engine switch."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
from PIL import Image
from test_video_pipeline_orchestrator import (
    _Assembler,
    _draft,
    _Generator,
    _Narration,
    _Prep,
    _Render,
    _source,
    _Validator,
)

from sketch2life.application.video_pipeline import age_profile
from sketch2life.application.video_pipeline.orchestrator import VideoPipeline
from sketch2life.application.video_pipeline.ports import SceneClip, VideoPipelineError
from sketch2life.domain.layer_beats import scene_beats
from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.story_video.layers.core.painted import PictureStudio
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    LayersSceneRenderer,
)
from sketch2life.infrastructure.story_video.modal_part_cutter import ModalPartCutter
from sketch2life.infrastructure.story_video.video_worker import build_modal_pipeline

FACTS = [
    {"id": "f1", "kind": "PART", "part": "chân", "text": "Chó có bốn chân.",
     "key_terms": ["bốn", "chân"]},
    {"id": "f2", "kind": "USE", "part": None, "text": "Chó giúp giữ nhà.",
     "key_terms": ["giữ nhà"]},
]


def test_each_fact_goes_to_the_sentence_that_says_it() -> None:
    clauses = [("Chú chó đây rồi.", 0, 900), ("Chó có bốn cái chân.", 1_200, 2_600),
               ("Chó còn giúp giữ nhà.", 2_900, 4_000)]

    beats = scene_beats(clauses, FACTS)

    assert [(beat.kind, beat.part, beat.start_ms, beat.end_ms) for beat in beats] == [
        (None, None, 0, 900), ("PART", "chân", 1_200, 2_600), ("USE", None, 2_900, 4_000)
    ]
    assert beats[1].text == "Chó có bốn cái chân."


def test_two_facts_in_one_sentence_give_it_two_beats_and_no_fact_none() -> None:
    both = scene_beats([("Chó có bốn chân và giữ nhà.", 0, 2_000)], FACTS)

    assert [beat.kind for beat in both] == ["PART", "USE"]
    assert [beat.kind for beat in scene_beats([("Xin chào.", 0, 500)], [])] == [None]
    assert scene_beats([], FACTS) == ()


class _Timed(_Render):
    def __init__(self) -> None:
        super().__init__()
        self.jobs: list[Any] = []

    def render(self, job):
        self.jobs.append(job)
        return super().render(job)


def learning_source():
    source = _source()
    scenes = [
        {"scene_index": index, "title": f"Cảnh {index}", "fact_id": "f1" if index == 2 else None,
         "part": None, "narration": "Chó có bốn chân. Chó rất vui.",
         "action_en": "a drawn dog walks along", "setting_en": "a quiet meadow with grass"}
        for index in range(1, 6)
    ]
    from dataclasses import replace

    return replace(source, learning={"title": "Chó", "scenes": scenes, "facts": FACTS})


def run(source, renderer) -> None:
    VideoPipeline(
        timeline_generator=_Generator(_draft()), preparation=_Prep(), renderer=renderer,
        narration=_Narration(), assembler=_Assembler(), validator=_Validator(),
    ).run(source)


@pytest.mark.parametrize("directed", [False, True])
def test_a_learning_video_tells_the_renderer_when_each_sentence_is_spoken(directed) -> None:
    renderer = _Timed()
    source = learning_source()
    if directed:
        source.learning["scenes"][1]["direction"] = {"background_en": "A quiet meadow with grass.", "props": []}

    run(source, renderer)

    job = renderer.jobs[1]
    assert job.age_months == source.age_months
    assert job.beats[0].visible_part is directed
    assert [beat.kind for beat in job.beats] == ["PART", None]
    assert job.beats[0].part == "chân" and job.beats[0].start_ms >= 0
    assert job.beats[0].end_ms <= job.beats[1].start_ms
    assert job.beats[1].end_ms <= job.scene.duration_ms
    assert all(beat.kind is None for beat in renderer.jobs[0].beats)


def test_an_older_story_sends_no_sentence_timings() -> None:
    renderer = _Timed()

    run(_source(), renderer)

    assert all(job.beats == () for job in renderer.jobs)


@pytest.mark.parametrize("renderer_names_parts", [True, False])
def test_the_assembler_omits_part_labels_without_sentence_timing(renderer_names_parts) -> None:

    source = learning_source()
    source.learning["scenes"][1]["part"] = "chân"
    renderer, assembler = _Render(), _Assembler()
    renderer.draws_part_labels = renderer_names_parts

    VideoPipeline(
        timeline_generator=_Generator(_draft()), preparation=_Prep(), renderer=renderer,
        narration=_Narration(), assembler=assembler, validator=_Validator(),
    ).run(source)

    assert assembler.job.part_labels == {}


def test_the_renderer_is_told_what_every_scene_of_the_script_says() -> None:
    """FEAT-099 Rev 9: each scene's place and movement are read from the script's words."""

    source = learning_source()
    source.learning["scenes"][1]["part"] = "chân"
    renderer, older = _Timed(), _Timed()

    run(source, renderer)
    run(_source(), older)

    words = renderer.jobs[0].words
    assert [item.index for item in words] == [1, 2, 3, 4, 5]
    assert all(job.words == words for job in renderer.jobs)
    assert (words[1].narration, words[1].part) == ("Chó có bốn chân. Chó rất vui.", "chân")
    assert (words[1].setting, words[1].action) == (
        "a quiet meadow with grass", "a drawn dog walks along"
    )
    assert all(job.words == () for job in older.jobs)


class _Fits(_Timed):
    fits_voice = True

    def render(self, job):
        super().render(job)
        return SceneClip(job.scene.index, b"clip", job.scene.target_frames)


def fitted(source, narration=None) -> tuple[list[Any], Any]:
    renderer, assembler = _Fits(), _Assembler()
    result = VideoPipeline(
        timeline_generator=_Generator(_draft()), preparation=_Prep(), renderer=renderer,
        narration=narration or _Narration(), assembler=assembler, validator=_Validator(),
    ).run(source)
    return renderer.jobs, result


def test_counting_and_activity_invitations_leave_room_for_the_next_scene() -> None:
    assembler = _Assembler()
    source = learning_source()
    said = ["Chó chạy.", "Chó có bốn chân.", "Chó chạy.", "Chó chạy.", "Mình cùng chạy."]
    for scene, text in zip(source.learning["scenes"], said, strict=True):
        scene["narration"] = text

    result = VideoPipeline(
        timeline_generator=_Generator(_draft()), preparation=_Prep(), renderer=_Fits(),
        narration=_Narration(), assembler=assembler, validator=_Validator(),
    ).run(source)

    chunks = assembler.job.chunks
    gaps = [next_chunk.start_ms - chunk.start_ms - chunk.duration_ms
            for chunk, next_chunk in zip(chunks, chunks[1:], strict=False)]
    gaps.append(result.plan.total_ms - chunks[-1].start_ms - chunks[-1].duration_ms)
    assert max(gaps) - min(gaps) < 90
    assert result.plan.total_ms == 30_000


def test_the_subject_call_follows_the_words_and_stays_in_the_inviting_scene() -> None:
    from dataclasses import replace

    from test_call_sound import _tone

    source = learning_source()
    source.learning["scenes"][2]["narration"] = "Mình cùng nghe chó sủa. Chó chạy đi."
    source.learning["scenes"][4]["narration"] = "Mình cùng chạy với chó."
    source = replace(source, call_sound=_tone([(40, 600)], 700, 24_000))
    renderer, assembler = _Fits(), _Assembler()
    result = VideoPipeline(
        timeline_generator=_Generator(_draft()), preparation=_Prep(), renderer=renderer,
        narration=_Narration(), assembler=assembler, validator=_Validator(),
    ).run(source)

    effect, = assembler.job.effects
    scene = result.plan.scenes[2]
    assert scene.start_ms <= effect.start_ms < effect.start_ms + effect.duration_ms <= scene.start_ms + scene.duration_ms
    voice = max((chunk for chunk in assembler.job.chunks if chunk.start_ms <= effect.start_ms),
                key=lambda chunk: chunk.start_ms)
    assert voice.start_ms == scene.lines[0].start_ms
    assert voice.start_ms + voice.duration_ms <= effect.start_ms  # it never covers a word
    assert any(beat.calls_ms for beat in renderer.jobs[2].beats)
    for chunk in assembler.job.chunks:
        owner = next(item for item in reversed(result.plan.scenes) if item.start_ms <= chunk.start_ms)
        assert chunk.start_ms + chunk.duration_ms <= owner.start_ms + owner.duration_ms


def voiced(source, words: int, sentences: int = 3):
    """The same script with this many sentences of so many words in every scene."""

    from dataclasses import replace

    spoken = ["chó", "chạy", "trên", "bãi", "cỏ", "xanh", "rất", "vui", "cùng", "bạn", "nhỏ"]
    text = " ".join(
        " ".join(spoken[index % len(spoken)] for index in range(words)).capitalize() + "."
        for _ in range(sentences)
    )
    scenes = [{**scene, "narration": text} for scene in source.learning["scenes"]]
    return replace(source, learning={**source.learning, "scenes": scenes})


def test_a_scene_ends_soon_after_its_voice_when_the_renderer_can_make_any_length() -> None:
    jobs, result = fitted(voiced(learning_source(), 5))

    for job, scene in zip(jobs, result.plan.scenes, strict=True):
        spoken_until = max(beat.end_ms for beat in job.beats)
        assert scene.hold_frames == 0 and 5_000 <= scene.duration_ms <= 10_000
        assert 80 <= scene.duration_ms - spoken_until <= 650
        assert scene.lines[0].start_ms == scene.start_ms + 100
    assert result.plan.total_frames == sum(scene.target_frames for scene in result.plan.scenes)
    assert all(
        later.start_frame == earlier.start_frame + earlier.target_frames
        for earlier, later in zip(result.plan.scenes, result.plan.scenes[1:], strict=False)
    )


@pytest.mark.parametrize("seconds_per_letter", [0.065, 0.1])
def test_fitted_narration_distributes_thirty_second_padding_without_long_gaps(seconds_per_letter) -> None:
    assembler = _Assembler()
    result = VideoPipeline(
        timeline_generator=_Generator(_draft()), preparation=_Prep(), renderer=_Fits(),
        narration=_Narration(seconds_per_letter=seconds_per_letter),
        assembler=assembler, validator=_Validator(),
    ).run(voiced(learning_source(), 5))

    chunks = assembler.job.chunks
    gaps = [chunks[0].start_ms, result.plan.total_ms - chunks[-1].start_ms - chunks[-1].duration_ms]
    gaps.extend(
        following.start_ms - current.start_ms - current.duration_ms
        for current, following in zip(chunks, chunks[1:], strict=False)
    )
    assert 30_000 <= result.plan.total_ms <= 90_000
    assert result.plan.total_ms == 30_000
    # The trimmed sine fixtures contain 1,140 or 1,700 ms of sound per sentence.
    expected = {0.065: 1_140, 0.1: 1_700}[seconds_per_letter]
    assert all(chunk.duration_ms == expected for chunk in chunks)
    average = sum(gaps[1:]) / (len(gaps) - 1)
    assert max(gaps) <= max(800, average + 85)
    assert sum(gaps) == result.plan.total_ms - len(chunks) * expected
    assert all(any(cue.start_ms <= chunk.start_ms and cue.end_ms >= chunk.start_ms + chunk.duration_ms
                   for cue in result.cues) for chunk in chunks)


def test_short_voices_keep_the_thirty_second_floor_with_evenly_spaced_scenes() -> None:
    _jobs, result = fitted(voiced(learning_source(), 2, 1))

    assert result.plan.total_frames == 30 * 24
    assert all(abs(scene.target_frames - 6 * 24) <= 2 for scene in result.plan.scenes)


@pytest.fixture
def no_band_hard_maximum(monkeypatch: pytest.MonkeyPatch) -> None:
    """Long voices that test scene lengthening; the band's hard maximum is tested on its own."""

    monkeypatch.setitem(age_profile.BAND_HARD_MAX_SECONDS, "36-71", 90)


@pytest.mark.usefixtures("no_band_hard_maximum")
def test_enough_natural_speech_meets_both_silence_targets() -> None:
    source = voiced(learning_source(), 7)
    assembler = _Assembler()
    result = VideoPipeline(
        timeline_generator=_Generator(_draft()), preparation=_Prep(), renderer=_Fits(),
        narration=_Narration(seconds_per_letter=0.1), assembler=assembler, validator=_Validator(),
    ).run(source)

    chunks = assembler.job.chunks
    gaps = [chunks[0].start_ms, result.plan.total_ms - chunks[-1].start_ms - chunks[-1].duration_ms]
    gaps.extend(next_chunk.start_ms - chunk.start_ms - chunk.duration_ms
                for chunk, next_chunk in zip(chunks, chunks[1:], strict=False))
    assert max(gaps) <= 800
    assert sum(gaps) / result.plan.total_ms < 0.10


@pytest.mark.usefixtures("no_band_hard_maximum")
def test_a_long_voice_lengthens_its_scene() -> None:
    jobs, result = fitted(voiced(learning_source(), 7), _Narration(seconds_per_letter=0.14))

    assert all(scene.duration_ms > 10_000 for scene in result.plan.scenes)
    assert all(job.scene.target_frames * 1000 / 24 - max(b.end_ms for b in job.beats) <= 2_500
               for job in jobs)


def test_a_renderer_with_fixed_clips_keeps_the_scenes_the_narration_sets() -> None:
    renderer = _Timed()

    run(voiced(learning_source(), 5), renderer)

    # Short narrations: five scenes of 6 s, the 30-second floor of the video.
    assert all(job.scene.target_frames == 144 for job in renderer.jobs)
    assert LayersSceneRenderer.fits_voice is True


def one_bit(box: tuple[int, int, int, int], size=(40, 30)) -> bytes:
    mask = Image.new("1", size, 0)
    mask.paste(1, box)
    out = io.BytesIO()
    mask.save(out, "PNG")
    return out.getvalue()


class _Function:
    def __init__(self, answers=None, error: Exception | None = None) -> None:
        self.answers, self.error, self.sent = answers or [], error, []

    def spawn(self, payload):
        self.sent.append(payload)
        function = self

        class _Call:
            def get(self, timeout):
                if function.error:
                    raise function.error
                return {"answers": function.answers}

        return _Call()


def answered(route: str, *parts, error: str | None = None) -> dict:
    return {"id": "subject", "route": route, "seconds": 1.0, "error": error,
            "parts": [{"concept": c, "score": s, "png": one_bit(b)} for c, s, b in parts]}


CROP = b"\x89PNG\r\n\x1a\ncrop"
BOXES = (("leg", (0.0, 0.5, 0.5, 1.0)),)
WINDOW = (10, 10, 50, 40)


def test_only_the_chosen_route_is_asked_and_unsure_masks_are_dropped() -> None:
    function = _Function([answered("sam3_text", ("leg", 0.8, (0, 0, 10, 10)),
                                   ("tail", 0.2, (20, 0, 30, 10)))])

    found = ModalPartCutter("sam3_text", threshold=0.3, function=function).cut(CROP, BOXES, WINDOW)

    assert [(part.concept, part.mask.size) for part in found] == [("leg", (40, 30))]
    assert function.sent == [{
        "drawings": [{"id": "subject", "png": CROP,
                      "boxes": [{"concept": "leg", "box": [0.0, 0.5, 0.5, 1.0]}]}],
        "routes": ["sam3_text"],
    }]


def test_a_part_the_model_names_twice_is_cut_once() -> None:
    function = _Function([answered("sam3_text", ("leg", 0.5, (0, 0, 10, 10)),
                                   ("leg", 0.8, (0, 0, 10, 9)))])

    found = ModalPartCutter("sam3_text", threshold=0.3, function=function).cut(CROP, BOXES, WINDOW)

    assert [part.mask.getbbox() for part in found] == [(0, 0, 10, 9)]


def test_a_chain_asks_every_route_once_and_offers_them_in_order() -> None:
    function = _Function([
        answered("sam3_box", ("leg", 0.1, (0, 0, 10, 10))),
        answered("sam2_box", error="OOM"),
        answered("sam3_text", ("leg", 0.9, (20, 0, 30, 10)), ("leg", 0.1, (0, 20, 10, 30))),
    ])

    cutter = ModalPartCutter("chain", threshold=0.3, function=function)
    offered = cutter.candidates(CROP, BOXES, WINDOW)

    assert function.sent[0]["routes"] == ["sam3_box", "sam2_box", "sam3_text"]
    assert len(function.sent) == 1
    assert [[part.mask.getbbox() for part in one] for one in offered] == [
        [(0, 0, 10, 10)], [(20, 0, 30, 10)]
    ]


def test_agreement_asks_both_and_keeps_what_both_see() -> None:
    function = _Function([
        answered("sam3_text", ("leg", 0.6, (0, 0, 10, 10))),
        answered("sam3_box", ("leg", 0.1, (0, 0, 10, 10)), ("wheel", 0.9, (20, 0, 30, 10))),
    ])

    found = ModalPartCutter("agree", threshold=0.3, function=function).cut(CROP, BOXES, WINDOW)

    assert function.sent[0]["routes"] == ["sam3_text", "sam3_box"]
    assert [part.concept for part in found] == ["leg"]


@pytest.mark.parametrize(
    "function",
    [_Function(error=RuntimeError("secret")), _Function([]),
     _Function([answered("sam2_box", error="OutOfMemoryError")]),
     _Function([{"id": "subject", "route": "sam2_box", "error": None,
                 "parts": [{"concept": "arm", "score": 1.0, "png": b"x"}]}])],
)
def test_a_failed_cut_is_one_quiet_error(function) -> None:
    with pytest.raises(VideoPipelineError) as raised:
        ModalPartCutter("sam2_box", function=function).cut(CROP, BOXES, WINDOW)

    assert raised.value.code == "VIDEO_PARTS_CUT_FAILED"


def test_an_unknown_route_is_refused() -> None:
    with pytest.raises(ValueError, match="VIDEO_PART_ROUTE_INVALID"):
        ModalPartCutter("guess")


def test_scene_pictures_are_painted_only_with_the_story_pipeline_on_the_layers_engine() -> None:
    studio = Mock(spec=PictureStudio)
    painting = build_modal_pipeline(engine="layers", paint=True, painted_by=studio)
    drawing = build_modal_pipeline(engine="layers", painted_by=studio)
    without_studio = build_modal_pipeline(engine="layers", paint=True)

    assert painting._preparation.parallel > 1
    assert painting._preparation._studio is studio
    # Not painting still gives the scenes the library's own pictures, and asks no painter.
    assert drawing._preparation._studio is not studio
    assert drawing._preparation._studio._painter is None
    assert without_studio._preparation._studio is None


def test_the_video_worker_service_is_told_about_the_story_pipeline() -> None:
    compose = (Path(__file__).resolve().parents[3] / "compose.yaml").read_text(encoding="utf-8")
    worker = compose[compose.index("\n  video-worker:\n") :]

    assert "SKETCH2LIFE_STORY_PIPELINE: ${SKETCH2LIFE_STORY_PIPELINE:-false}" in worker
    drawn_text = "SKETCH2LIFE_STORY_VIDEO_DRAWN_TEXT_CHECK"
    assert f"{drawn_text}: ${{{drawn_text}:-true}}" in worker


def test_the_layers_engine_is_the_default_engine() -> None:
    fields = Settings.model_fields

    assert fields["story_video_engine"].default == "layers"
    assert fields["story_video_engine"].annotation.__args__ == ("layers",)
    assert fields["story_video_part_route"].default == "off"
    assert "chain" in fields["story_video_part_route"].annotation.__args__
    pipeline = build_modal_pipeline()
    assert isinstance(pipeline._preparation, LayersScenePreparation)
    assert isinstance(pipeline._renderer, LayersSceneRenderer)
    with pytest.raises(ValueError, match="Unsupported video engine"):
        build_modal_pipeline(engine="ltx")


def test_the_layers_engine_is_chosen_by_name_and_checks_no_clip() -> None:
    off = build_modal_pipeline("report", engine="layers")
    cutting = build_modal_pipeline(engine="layers", part_route="sam3_box")

    assert isinstance(off._preparation, LayersScenePreparation)
    assert isinstance(off._renderer, LayersSceneRenderer)
    # Nothing paints new things into these frames, so the clip check has nothing to look for.
    assert off._scene_check is None
    assert off._preparation._reader is None and off._preparation._cutter is None
    assert cutting._preparation._reader is not None
    assert cutting._preparation._cutter is not None


class _Stretch:
    """A stand-in for the ffmpeg tempo step: every sample held ``1 / tempo`` times as long."""

    def __init__(self) -> None:
        self.tempos: list[float] = []

    def stretch(self, wav: bytes, tempo: float) -> bytes:
        import array
        import io
        import wave

        self.tempos.append(tempo)
        with wave.open(io.BytesIO(wav), "rb") as reader:
            params, raw = reader.getparams(), reader.readframes(reader.getnframes())
        samples = array.array("h", raw)
        longer = array.array(
            "h", (samples[int(i * tempo)] for i in range(int(len(samples) / tempo)))
        )
        out = io.BytesIO()
        with wave.open(out, "wb") as writer:
            writer.setparams(params)
            writer.writeframes(longer.tobytes())
        return out.getvalue()


def _voice_gaps(lines, voice_tempo=1.0):
    source = learning_source()
    if voice_tempo != 1.0:
        source.learning["voice_tempo"] = voice_tempo
    for scene, line in zip(source.learning["scenes"], lines, strict=True):
        scene["narration"] = line
    assembler = _Assembler()
    result = VideoPipeline(
        timeline_generator=_Generator(_draft()), preparation=_Prep(), renderer=_Fits(),
        # The owner's render contains 340 letters/digits spoken in 21.6 seconds.
        narration=_Narration(seconds_per_letter=21.6 / 340),
        assembler=assembler, validator=_Validator(), voice_tempo=_Stretch(),
    ).run(source)
    chunks = assembler.job.chunks
    gaps = [chunks[0].start_ms, result.plan.total_ms - chunks[-1].start_ms - chunks[-1].duration_ms]
    gaps.extend(
        after.start_ms - before.start_ms - before.duration_ms
        for before, after in zip(chunks, chunks[1:], strict=False)
    )
    return result.plan.total_ms, gaps


@pytest.mark.parametrize(
    "fixture", ["round6-real-understanding.json", "round7c-alternate-understanding.json"]
)
def test_approved_dog_fallback_voice_and_backend_contract(fixture, monkeypatch):
    import json

    modal = Path(__file__).resolve().parents[3] / "deployment/modal/srs_v23"
    monkeypatch.syspath_prepend(str(modal))
    from story_writer.pipeline import safety_fallback

    from sketch2life.domain.learning_script import check_learning_script

    path = modal / "tests/fixtures" / fixture
    subject = json.loads(path.read_text(encoding="utf-8"))["main_subject"]
    request = {
        "plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
        "fact_count": 0, "facts": [], "fact_source": "OBSERVATION",
    }
    story, block = safety_fallback({"confirmed_subject": subject["label"],
                                    "visible_features": subject["visible_features"],
                                    "adult_confirmed_idea": "Nhân vật tên là Na.",
                                    "child_age_months": 60, "learning": request})
    check_learning_script(story, block, request=request, subject=subject["label"])
    lines = [scene["narration"] for scene in story["scenes"]]
    from sketch2life.application.video_pipeline.planned_length import ESTIMATE_MARGIN_SECONDS

    assert block["voice_tempo"] == 0.91
    total_ms, gaps = _voice_gaps(lines, block["voice_tempo"])
    assert 30_000 <= total_ms <= (35 - ESTIMATE_MARGIN_SECONDS) * 1000
    # Owner pacing thresholds (not SRS): silence between the voice chunks, longest gap, long gaps.
    assert sum(gaps) / total_ms <= 0.35
    assert max(gaps) <= 1_200
    assert sum(gap > 900 for gap in gaps) <= 3, str(gaps)


def test_fable_voice_budget_at_render_calibrated_rate() -> None:
    lines = (
        "Chó Mít xuất hiện ở khu vườn nhỏ. Mít muốn dạo chơi thật vui. "
        "Nắng sớm trải nhẹ khắp mọi nơi đây.",
        "Đến con đường nhỏ, chó Mít dừng lại. Chó có bốn chân. "
        "Mít bỗng quên mất lối về quen thuộc.",
        "Qua rừng thưa, chó Mít nhận ra lối về. Chó có chiếc đuôi cong. "
        "Lối quen thuộc hiện ngay trước mặt.",
        "Ở bãi cỏ, chó Mít đi thật vui. Mít nhẹ nhõm vì tìm được lối. Nỗi lo đã biến mất rồi.",
        "Chiều xuống, chó Mít ở yên bên sân nhà. Mít yên tâm vì đã về. "
        "Buổi dạo chơi thật vui và êm đềm.",
    )
    total_ms, gaps = _voice_gaps(lines)
    assert 30_000 <= total_ms <= 90_000
    assert max(gaps) <= 1_200
    assert 1 - sum(gaps) / total_ms >= 0.65
    assert sum(gap > 900 for gap in gaps) <= 2, (total_ms, gaps)


def test_short_run_four_text_keeps_the_floor_and_caps_scene_transitions():
    lines = (
        "Béo đi vào sân. Đuôi Béo cong lên. Béo nhìn mặt trời.",
        "Chó Béo đi vào bãi cỏ. Béo nhìn chiếc bóng bay.",
        "Chó Béo đi ra khỏi bãi cỏ. Bóng bay đã bay lên cao. Béo thở phào nhẹ nhõm.",
        "Chó Béo đi vào khu vực hồ. Mặt nước gợn sóng nhẹ. Béo trông rất hạnh phúc.",
        "Chó Béo đi vào lối đi nhỏ. Lối đi lát đá sạch sẽ. Béo bước nhanh hơn.",
    )
    total_ms, gaps = _voice_gaps(lines)
    assert total_ms == 30_000
    # Entries are the two outer margins, then one gap per consecutive clause pair.
    assert max(gaps[i] for i in (4, 6, 9, 12)) <= 1_050
    assert sum(gaps) / total_ms >= 0.10  # The short input still needs the 30-second floor.


def test_scene_lengths_follow_the_narration_and_the_video_is_at_most_35_seconds() -> None:
    from sketch2life.application.video_pipeline.learning_timeline import timeline_from_learning
    from sketch2life.domain.learning_script import SPEECH_LETTERS_PER_SECOND, VOICE_MARGIN_MS

    source = learning_source()
    lines = (
        "Chó Mít xuất hiện ở khu vườn nhỏ.",
        "Chú chó Mít thong thả bước dọc theo con đường nhỏ. Những chiếc lá vàng rơi nhẹ quanh chân chú.",
        "Qua rừng thưa, chó Mít nhận ra lối về.",
        "Chú chó Mít thong thả bước dọc theo con đường nhỏ. Những chiếc lá vàng rơi nhẹ quanh chân chú.",
        "Chiều xuống, chó Mít ở yên bên sân nhà.",
    )
    for scene, line in zip(source.learning["scenes"], lines, strict=True):
        scene["narration"] = line
    timeline = timeline_from_learning(source)

    lengths = [scene.end_ms - scene.start_ms for scene in timeline.scenes]
    assert 30_000 <= sum(lengths) <= 35_000
    assert len(set(lengths)) > 1 and lengths[1] > lengths[0]
    for line, length in zip(lines, lengths, strict=True):
        letters = sum(ch.isalnum() for ch in line)
        assert letters / SPEECH_LETTERS_PER_SECOND * 1000 + VOICE_MARGIN_MS <= length, (line, length)


def test_the_opening_lead_in_is_a_short_breath() -> None:
    jobs, result = fitted(voiced(learning_source(), 5))
    plain = [scene.target_frames for scene in result.plan.scenes]
    first = result.plan.scenes[0]
    opening = first.lines[0].start_ms - first.start_ms

    assert opening == 100
    assert first.duration_ms - max(beat.end_ms for beat in jobs[0].beats) >= 80
    assert result.plan.total_frames == sum(plain) == 30 * 24
