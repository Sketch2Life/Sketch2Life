"""G4: the backend builds the manifest from what it composed and fences publication on it."""

from __future__ import annotations

import hashlib
import io
import subprocess
from dataclasses import replace
from datetime import UTC, datetime
from itertools import count
from types import SimpleNamespace

import pytest
from PIL import Image
from test_ffmpeg_assembler import _Runner
from test_video_pipeline_orchestrator import _learning_source, _pipeline, _Render

from sketch2life.application.ports.parent_story_inputs import drawing_check_evidence
from sketch2life.application.ports.story_video import VideoRenderRequest, VideoRenderResult
from sketch2life.application.services.input_safety_receipts import (
    append_drawing_receipts,
    append_text_receipts,
    context_texts,
)
from sketch2life.application.services.safety_receipt_policy import DRAWN_TEXT_POLICY
from sketch2life.application.services.story_output_receipts import (
    DISPLAYED_KIND,
    append_story_receipt,
    decide_displayed,
)
from sketch2life.application.services.video_check_bound import FRAME_GRIDS
from sketch2life.application.services.video_frame_sampling import (
    FRAME_POLICY_VERSION,
    FrameSamplingError,
    frame_grid_count,
    frame_grids,
    sample_frames,
)
from sketch2life.application.services.video_manifest_builder import (
    build_video_evidence,
    story_text_digest,
)
from sketch2life.application.services.video_safety_receipts import frame_rule, frame_rule_version
from sketch2life.application.video_pipeline.caption_plan import Cue
from sketch2life.application.video_pipeline.ports import AssetVerdict, ComposedAsset
from sketch2life.domain import video_manifest as codes
from sketch2life.domain.drawn_text_check import G4_DRAWN_TEXT_MISMATCH
from sketch2life.domain.safety_receipt import SafetyReceipt, SafetyVerdict, picture_decision
from sketch2life.domain.video_manifest import (
    REQUIRED_KINDS,
    ExpectedInputs,
    ManifestEntry,
    ManifestKind,
)
from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    InMemorySafetyReceiptRepository,
)
from sketch2life.infrastructure.story_video import video_safety
from sketch2life.infrastructure.story_video.ffmpeg_assembler import FfmpegAssembler
from sketch2life.infrastructure.story_video.fixture_runner import FixtureVideoRunner
from sketch2life.infrastructure.story_video.layers.core.safety_grid import (
    check_asset_grid,
    picture_tile,
)
from sketch2life.infrastructure.story_video.pipeline_renderer import PipelineVideoRenderer
from sketch2life.infrastructure.story_video.video_frames import extract_frames
from sketch2life.infrastructure.story_video.video_safety import (
    DrawingProvenanceMissing,
    VideoAssetReceipts,
    VideoPublicationGate,
    expected_inputs,
)
from sketch2life.infrastructure.story_video.video_worker import (
    build_runner,
    revoked_checker_versions,
)

RUN = "22222222-2222-4222-8222-222222222222"
GEN = "33333333-3333-4333-8333-333333333333"
REQUEST = VideoRenderRequest(GEN, RUN, "rev-1", "a" * 64, 0, "job-1")
BACKGROUND = hashlib.sha256(b"background").hexdigest()
PROP = hashlib.sha256(b"prop").hexdigest()
CONTEXT = ("con rùa", "Rùa đi tìm lá")
_NUMBER = count(1)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def source():
    return replace(_learning_source(), run_id=RUN, context_texts=CONTEXT)


class Renderer(_Render):
    verdict = "PASS"
    swapped = False

    def check_safety_assets(self, jobs, *, record=None, history=None):
        record([
            AssetVerdict("BACKGROUND", BACKGROUND, self.verdict),
            AssetVerdict("PROP", PROP, self.verdict),
        ])

    def composed_assets(self, jobs):
        prop = digest(b"swapped after the check") if self.swapped else PROP
        return (ComposedAsset("BACKGROUND", BACKGROUND), ComposedAsset("PROP", prop))


class Session:
    fail = False

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def scalar(self, _statement):
        return "GENERATING"

    def commit(self):
        if self.fail:
            raise RuntimeError("database away")


def add(store, gate, kind, value, verdict="PASS", checker="checker-v1", *,
        rule_id="rule", rule_version="1"):
    key = f"{next(_NUMBER):036d}"
    store.append_once(SafetyReceipt(
        receipt_id=key, run_id=RUN, decision_id=key, gate=gate, subject_kind=kind,
        subject_sha256=value, hash_format="sha256-bytes-v1", checker_version=checker,
        rule_id=rule_id, rule_version=rule_version, verdict=SafetyVerdict(verdict),
        reason_code="PASS" if verdict == "PASS" else f"{gate}_{verdict}",
        created_at=datetime.now(UTC),
    ))


def expected_of(video) -> ExpectedInputs:
    return ExpectedInputs(
        artwork_sha256=digest(video.drawing_png),
        story_text_sha256=story_text_digest(video.story, video.learning),
        g0_input_sha256s=tuple(digest(text.encode()) for text in video.context_texts),
    )


class World:
    """One composed video with the receipts of its inputs, and a gate over them."""

    def __init__(self, renderer: Renderer | None = None, *, frames: list[str] | None = None,
                 revoked=(), drawn_text_check=False) -> None:
        self.store = InMemorySafetyReceiptRepository()
        self.video = source()
        expected = expected_of(self.video)
        append_text_receipts(
            self.store, run_id=RUN, attempt="context", texts=self.video.context_texts,
            verdict=SafetyVerdict.PASS, reason_code="PASS",
        )
        append_drawing_receipts(
            self.store, run_id=RUN, evidence=drawing_check_evidence(
                upload_sha256=expected.artwork_sha256, model_input_png=self.video.drawing_png,
                verdict="PASS", reason_code="PASS", checker_version="checker-v1",
            ),
        )
        append_story_receipt(
            self.store, run_id=RUN, attempt="story", kind=DISPLAYED_KIND,
            digest=expected.story_text_sha256, verdict=SafetyVerdict.PASS, reason_code="PASS",
        )
        self.session = Session()
        pipeline, _ = _pipeline(render=renderer or Renderer())
        recorder = VideoAssetReceipts(lambda: self.session, RUN, lambda _s: self.store)
        self.result = pipeline.run(self.video, safety=recorder)
        self.rendered = VideoRenderResult(
            content=self.result.video, media_type="video/mp4",
            evidence=build_video_evidence(self.video, self.result, generation_id=GEN),
        )
        self.answers = list(frames or ["PASS"])
        self.looked: list[bytes] = []
        self.gate = VideoPublicationGate(
            lambda: self.session,
            frame_check=lambda png: self.looked.append(png) or self.answers.pop(0),
            frames=lambda _mp4, numbers: [Image.new("RGB", (64, 36)) for _ in numbers],
            repository=lambda _s: self.store,
            expected=lambda _s, _record: expected,
            revoked_checkers=revoked,
            drawn_text_check=drawn_text_check,
        )
        self.record = SimpleNamespace(
            generation_id=GEN, run_id=RUN, story_revision_id="rev-1", script_hash="a" * 64,
            scope_kind="PARENT_ACCOUNT", scope_ref="p" * 64,
        )

    def refusals(self, rendered=None):
        return self.gate.refusals(self.record, rendered or self.rendered)

    def with_evidence(self, **sections):
        evidence = self.rendered.evidence
        manifest = evidence.manifest
        changes = {key: sections.pop(key) for key in ("version", "run_id") if key in sections}
        merged = dict(manifest.sections)
        for name, value in sections.items():
            kind = ManifestKind[name]
            if value is None:
                del merged[kind]
            else:
                merged[kind] = value
        manifest = replace(manifest, sections=merged, **changes)
        return replace(self.rendered, evidence=replace(evidence, manifest=manifest))

    def mp4_receipts(self, content=None):
        return self.store.find_by_subject(
            run_id=RUN, subject_kind="FINAL_VIDEO",
            subject_sha256=digest(content or self.result.video),
        )


def test_a_complete_video_passes_and_its_frame_receipt_is_bound_to_the_mp4() -> None:
    world = World()

    assert world.refusals() == ()

    (row,) = world.mp4_receipts()
    assert (row.gate, row.verdict, row.rule_version) == (
        "G4", SafetyVerdict.PASS, frame_rule_version(FRAME_POLICY_VERSION, world.looked[0])
    )
    assert not world.mp4_receipts(b"another mp4")
    sections = world.rendered.evidence.manifest.sections
    assert set(sections) == REQUIRED_KINDS
    assert {item.subject_kind for item in world.store._receipts.values()} == {
        "STORY_TEXT", "DRAWING_MODEL_INPUT", "DRAWING_UPLOAD",
        DISPLAYED_KIND, "ASSET_BYTES", "FINAL_VIDEO",
    }
    assert Settings.model_fields["story_video_drawn_text_check"].default is False
    assert [entry.sha256 for entry in sections[ManifestKind.PROP]] == [PROP]
    assert len(sections[ManifestKind.NARRATION_AUDIO]) >= 5


@pytest.mark.parametrize("fault", ["missing clip", "missing", "empty", "one character", None])
def test_drawn_text_check_runs_through_the_worker_and_publication(fault, caplog) -> None:
    class RecordedRenderer(Renderer):
        def render(self, job):
            assert job.expected_drawn_text.approved_narration
            records = None if fault == "missing clip" else ()
            return replace(super().render(job), drawn_text=records)

    class RecordedAssembler(FfmpegAssembler):
        def assemble_recorded(self, job):
            result = super().assemble_recorded(job)
            if fault == "missing":
                return replace(result, drawn_text=None)
            if fault == "empty":
                return replace(result, drawn_text=())
            if fault == "one character":
                first, *rest = result.drawn_text
                last = "x" if first.text[-1] != "x" else "y"
                changed = replace(first, text=first.text[:-1] + last)
                return replace(result, drawn_text=(changed, *rest))
            return result

    world = World(drawn_text_check=True)
    pipeline, _ = _pipeline(
        render=RecordedRenderer(), assembler=RecordedAssembler(runner=_Runner()),
    )
    composing = PipelineVideoRenderer(
        pipeline=pipeline, reader=SimpleNamespace(read=lambda _request: world.video),
        safety=lambda _request: VideoAssetReceipts(
            lambda: world.session, RUN, lambda _s: world.store,
        ),
        drawn_text_check=True,
    )
    with caplog.at_level("INFO"):
        rendered = composing.render(REQUEST)
    if fault:
        assert rendered.content == b""
        assert rendered.safety_finding_codes == (G4_DRAWN_TEXT_MISMATCH,)
        assert world.looked == []
        return

    assert world.refusals(rendered) == ()
    assert world.looked
    (entry,) = rendered.evidence.manifest.sections[ManifestKind.DRAWN_TEXT]
    (receipt,) = world.store.find_by_subject(
        run_id=RUN, subject_kind="DRAWN_TEXT", subject_sha256=entry.sha256,
    )
    assert receipt.gate == "G4"
    assert receipt.verdict is SafetyVerdict.PASS
    assert DRAWN_TEXT_POLICY.filter_history([receipt]) == [receipt]
    assert "drawn_text_labels_dropped count=0" in caplog.messages


def test_a_video_without_props_declares_an_empty_list() -> None:
    class NoProps(Renderer):
        def composed_assets(self, jobs):
            return (ComposedAsset("BACKGROUND", BACKGROUND),)

    world = World(NoProps())

    assert world.rendered.evidence.manifest.sections[ManifestKind.PROP] == ()
    assert world.refusals() == ()


def test_an_asset_swapped_after_its_check_has_no_receipt() -> None:
    class Swapped(Renderer):
        swapped = True

    world = World(Swapped())

    assert world.refusals() == (codes.UNKNOWN_HASH,)
    assert not world.looked


def _entry(text: str, ordinal: int = 0) -> ManifestEntry:
    return ManifestEntry(ordinal, digest(text.encode()))


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"version": "old"}, codes.VERSION_UNSUPPORTED),
        ({"run_id": "another"}, codes.RUN_MISMATCH),
        ({"PROP": None}, codes.SECTION_OMITTED),
        ({"PROP": (ManifestEntry(0, PROP), ManifestEntry(0, PROP))}, codes.DUPLICATE_ORDINAL),
        ({"G0_INPUT": ()}, codes.ASSET_OMITTED),
        ({"PROP": (_entry("never checked"),)}, codes.UNKNOWN_HASH),
        ({"FINAL_MP4": ()}, codes.MP4_MISSING),
        ({"FINAL_MP4": (_entry("another mp4"),)}, codes.MP4_HASH_MISMATCH),
        ({"CAPTIONS": ()}, codes.OUTPUT_UNDECLARED),
    ],
)
def test_every_manifest_fault_blocks(change, code) -> None:
    world = World()

    assert code in world.refusals(world.with_evidence(**change))


def test_a_refused_asset_receipt_outweighs_a_pass() -> None:
    world = World()
    add(world.store, "G3", "ASSET_BYTES", PROP, "UNSAFE")

    assert world.refusals() == (codes.RECEIPT_NOT_PASS,)


def test_a_revoked_checker_blocks() -> None:
    world = World(revoked=("checker-v1",))

    assert world.refusals() == (codes.RECEIPT_REVOKED,)
    assert revoked_checker_versions(" a, ,b ") == ("a", "b")
    assert revoked_checker_versions("") == ()


def test_an_input_with_only_a_mismatched_pass_blocks_before_frame_checking() -> None:
    world = World()
    legacy_prop = digest(b"prop checked by another policy")
    add(world.store, "G3", "ASSET_BYTES", legacy_prop)
    rendered = world.with_evidence(PROP=(ManifestEntry(0, legacy_prop),))

    assert world.refusals(rendered) == ("MANIFEST_RECEIPT_POLICY_MISMATCH",)
    assert not world.looked


@pytest.mark.parametrize(
    ("answers", "refused", "verdict"),
    [
        (["UNKNOWN", "PASS"], (), "PASS"),
        (["UNSAFE"], ("G4_UNSAFE",), "UNSAFE"),
        (["UNKNOWN", "UNKNOWN"], ("G4_UNKNOWN",), "UNKNOWN"),
    ],
)
def test_the_frame_grid_decides_with_one_retry_of_unknown(answers, refused, verdict) -> None:
    world = World(frames=answers)

    assert world.refusals() == refused

    assert not world.answers
    rows = world.mp4_receipts()  # one row for every answer of the model
    assert sorted(row.verdict for row in rows) == sorted(answers)
    assert picture_decision(rows).verdict == SafetyVerdict(verdict)


def test_an_earlier_frame_refusal_of_the_same_mp4_is_not_bypassed() -> None:
    world = World(frames=["UNSAFE", "PASS"])
    world.refusals()

    assert world.refusals() == ("G4_UNSAFE",)
    assert world.answers == ["PASS"]  # refused bytes are not asked about again


def test_frame_pass_reuse_requires_the_same_grid_and_policy(monkeypatch) -> None:
    world = World(frames=["PASS", "PASS", "PASS"])
    assert world.refusals() == ()
    assert world.refusals() == ()
    assert len(world.looked) == 1

    world.gate._frames = lambda _mp4, numbers: [
        Image.new("RGB", (64, 36), "white") for _ in numbers
    ]
    assert world.refusals() == ()
    assert len(world.looked) == 2
    assert world.looked[0] != world.looked[1]

    monkeypatch.setattr(
        "sketch2life.infrastructure.story_video.video_safety.FRAME_POLICY_VERSION", "new-policy"
    )
    assert world.refusals() == ()
    assert len(world.looked) == 3
    assert {row.rule_version for row in world.mp4_receipts()} == {
        frame_rule_version(FRAME_POLICY_VERSION, world.looked[0]),
        frame_rule_version(FRAME_POLICY_VERSION, world.looked[1]),
        frame_rule_version("new-policy", world.looked[2]),
    }


@pytest.mark.parametrize(
    ("answers", "before", "after", "rechecked"),
    [
        pytest.param(
            ["UNKNOWN", "UNKNOWN", "PASS"], ("G4_UNKNOWN",), ("G4_UNKNOWN",), False,
            id="exhausted-budget",
        ),
        pytest.param(["PASS", "UNSAFE"], (), ("G4_UNSAFE",), True, id="exact-pass-required"),
    ],
)
def test_reencoding_a_frame_grid(answers, before, after, rechecked, monkeypatch) -> None:
    world = World(frames=answers)
    assert world.refusals() == before
    assert world.refusals() == before  # unchanged bytes reuse PASS or retain the refusal
    checked = world.looked[0]
    calls = len(world.looked)
    with Image.open(io.BytesIO(checked)) as first, io.BytesIO() as encoded:
        first.save(encoded, format="PNG", compress_level=0)
        reencoded = encoded.getvalue()
        with Image.open(io.BytesIO(reencoded)) as second:
            assert (first.mode, first.size, first.tobytes()) == (
                second.mode, second.size, second.tobytes()
            )
    assert reencoded != checked
    monkeypatch.setattr(video_safety, "grid_png", lambda _pictures: reencoded)

    assert world.refusals() == after
    assert world.looked[calls:] == ([reencoded] if rechecked else [])


@pytest.mark.parametrize("legacy", [False, True])
def test_one_unknown_from_a_prior_grid_binding_leaves_one_check(legacy, monkeypatch) -> None:
    world = World(frames=["UNKNOWN", "PASS"])
    old_png = video_safety.grid_png([Image.new("RGB", (64, 36), "white")])
    old_binding = (
        FRAME_POLICY_VERSION if legacy else frame_rule_version(FRAME_POLICY_VERSION, old_png)
    )
    for verdict in ("UNKNOWN", "PASS"):
        add(
            world.store, "G4", "FINAL_VIDEO", digest(world.result.video), verdict,
            rule_id=frame_rule(1), rule_version=old_binding,
        )
    monkeypatch.setattr(video_safety, "FRAME_POLICY_VERSION", "another-sampling-policy")

    assert world.refusals() == ("G4_UNKNOWN",)
    assert len(world.looked) == 1 and world.looked[0] != old_png
    assert world.answers == ["PASS"]


@pytest.mark.parametrize("first, second", [("UNSAFE", "PASS"), ("PASS", "UNSAFE")])
def test_unsafe_blocks_across_frame_bindings(first, second) -> None:
    world = World(frames=[first, second])
    assert world.refusals() == (() if first == "PASS" else ("G4_UNSAFE",))
    world.gate._frames = lambda _mp4, numbers: [
        Image.new("RGB", (64, 36), "white") for _ in numbers
    ]
    assert world.refusals() == ("G4_UNSAFE",)
    assert len(world.looked) == (2 if first == "PASS" else 1)


def test_frame_extraction_failure_blocks_even_after_pass() -> None:
    world = World()
    assert world.refusals() == ()

    def fail(_mp4, _numbers):
        raise ValueError("extraction failed")

    world.gate._frames = fail
    assert world.refusals() == ("G4_CHECK_UNAVAILABLE",)


def test_unrelated_rule_does_not_grant_pass_or_spend_grid_budget() -> None:
    world = World(frames=["PASS"])
    for verdict in ("PASS", "UNKNOWN", "UNKNOWN"):
        add(world.store, "G4", "FINAL_VIDEO", digest(world.result.video), verdict)
    assert world.refusals() == ()
    assert len(world.looked) == 1


def test_a_receipt_that_cannot_be_written_blocks() -> None:
    world = World()
    world.session.fail = True

    assert world.refusals() == ("G4_CHECK_UNAVAILABLE",)


def test_a_video_without_evidence_is_refused() -> None:
    world = World()

    assert world.refusals(replace(world.rendered, evidence=None)) == ("G4_EVIDENCE_MISSING",)


def test_captions_or_narration_that_differ_from_the_approved_story_block() -> None:
    world = World()
    first, *rest = world.result.assembly.cues
    altered = Cue(first.start_ms, first.end_ms, "Một câu khác hẳn.", first.lane, None)
    result = replace(world.result, assembly=replace(world.result.assembly, cues=(altered, *rest)))
    rendered = replace(
        world.rendered, evidence=build_video_evidence(world.video, result, generation_id=GEN)
    )
    assert world.refusals(rendered) == ("G4_CAPTION_TEXT_MISMATCH",)

    plan = world.result.assembly.plan
    scene = plan.scenes[0]
    said = replace(scene, lines=(replace(scene.lines[0], text="Một câu khác hẳn."),))
    assembly = replace(world.result.assembly, plan=replace(plan, scenes=(said, *plan.scenes[1:])))
    rendered = replace(world.rendered, evidence=build_video_evidence(
        world.video, replace(world.result, assembly=assembly), generation_id=GEN
    ))
    found = world.refusals(rendered)
    assert "G4_NARRATION_TEXT_MISMATCH" in found and codes.ASSET_OMITTED in found


def test_the_sampled_frames_cover_every_scene_and_both_ends_in_one_grid() -> None:
    plan = World().result.plan

    numbers = sample_frames(plan)

    assert numbers == sample_frames(plan) and len(numbers) == 7
    assert numbers[0] == 0 and numbers[-1] == plan.total_frames - 1
    for scene in plan.scenes:
        end = scene.start_frame + scene.target_frames + scene.hold_frames
        assert any(scene.start_frame < number < end - 1 for number in numbers)


def scenes_plan(plan, count: int):
    """The plan with ``count`` scenes of two seconds each."""

    scenes = tuple(
        replace(
            plan.scenes[0], index=number + 1, start_frame=48 * number, target_frames=48,
            hold_frames=0,
        )
        for number in range(count)
    )
    return replace(plan, scenes=scenes, total_frames=48 * count)


@pytest.mark.parametrize(
    ("count", "sizes"), [(7, [9]), (8, [9, 1]), (9, [9, 2]), (15, [9, 8])]
)
def test_every_scene_and_both_ends_are_sampled_in_grids_of_at_most_nine(count, sizes) -> None:
    plan = scenes_plan(World().rendered.evidence.plan, count)

    grids = frame_grids(plan)

    numbers = [number for grid in grids for number in grid]
    assert [len(grid) for grid in grids] == sizes
    assert numbers == sorted(set(numbers)) and numbers[0] == 0
    assert numbers[-1] == plan.total_frames - 1
    assert all(48 * scene + 24 in numbers for scene in range(count))
    assert len(grids) == frame_grid_count(count + 2) <= FRAME_GRIDS == 2


def test_more_scenes_than_the_maximum_are_not_sampled() -> None:
    plan = World().rendered.evidence.plan

    with pytest.raises(FrameSamplingError, match="VIDEO_FRAMES_TOO_MANY"):
        frame_grids(scenes_plan(plan, 16))


def long_video(count: int, answers: list[str], *, declared: int | None = None):
    """A world whose video and approved story both have ``count`` scenes."""

    world = World(frames=answers)
    evidence = world.rendered.evidence
    plan = scenes_plan(evidence.plan, count)
    needed = frame_grid_count(count + 2)
    manifest = replace(evidence.manifest, frame_grids=needed if declared is None else declared)
    rendered = replace(world.rendered, evidence=replace(evidence, plan=plan, manifest=manifest))
    expected = replace(expected_of(world.video), frame_grids=needed)
    world.gate._expected = lambda _session, _record: expected
    return world, rendered


@pytest.mark.parametrize(("count", "grids"), [(7, 1), (8, 2), (9, 2), (15, 2)])
def test_a_long_video_is_published_when_every_frame_grid_passes(count, grids) -> None:
    world, rendered = long_video(count, ["PASS"] * grids)

    assert world.refusals(rendered) == ()
    assert len(world.looked) == grids
    rows = world.mp4_receipts()
    assert sorted(row.rule_id for row in rows) == [
        f"video-frames-grid-{number}" for number in range(1, grids + 1)
    ]


@pytest.mark.parametrize(
    ("answers", "refused"),
    [
        (["PASS", "UNSAFE"], "G4_UNSAFE"),
        (["PASS", "UNKNOWN", "UNKNOWN"], "G4_UNKNOWN"),
        (["PASS", "UNKNOWN", "PASS"], None),  # each grid has its own one re-check
        (["UNKNOWN", "PASS", "UNKNOWN", "PASS"], None),
    ],
)
def test_every_frame_grid_has_to_pass(answers, refused) -> None:
    world, rendered = long_video(9, answers)

    assert world.refusals(rendered) == (() if refused is None else (refused,))
    assert not world.answers


def test_a_manifest_that_declares_fewer_frame_grids_than_the_story_needs_blocks() -> None:
    world, rendered = long_video(9, ["PASS", "PASS"], declared=1)

    assert world.refusals(rendered) == ("MANIFEST_FRAME_GRID_MISSING",)
    assert not world.looked


def test_a_grid_without_its_receipt_is_looked_at_and_an_unsafe_one_refuses_the_file() -> None:
    world, rendered = long_video(9, ["UNSAFE"])
    assert world.refusals(rendered) == ("G4_UNSAFE",)

    world.answers.extend(["PASS", "PASS"])

    assert world.refusals(rendered) == ("G4_UNSAFE",)
    assert world.answers == ["PASS", "PASS"]


def test_an_unknown_of_a_revoked_checker_does_not_use_the_grid_re_check_budget() -> None:
    world, rendered = long_video(7, ["UNKNOWN", "PASS"])
    world.gate._revoked = frozenset({"old-checker"})
    for _ in range(2):
        add(
            world.store, "G4", "FINAL_VIDEO", digest(world.result.video), "UNKNOWN",
            "old-checker", rule_id=frame_rule(1), rule_version=FRAME_POLICY_VERSION,
        )

    # Both checks of the current checker are still there: one UNKNOWN, then the re-check.
    assert world.refusals(rendered) == ()
    assert len(world.looked) == 2


def test_unsafe_from_another_grid_and_revoked_checker_blocks_the_file() -> None:
    world, rendered = long_video(9, ["PASS"])
    world.gate._revoked = frozenset({"old-checker"})
    add(
        world.store, "G4", "FINAL_VIDEO", digest(world.result.video), "UNSAFE", "old-checker",
        rule_id=frame_rule(2), rule_version=FRAME_POLICY_VERSION,
    )

    assert world.refusals(rendered) == ("G4_UNSAFE",)
    assert not world.looked


def test_the_chosen_frames_are_read_from_the_mp4_itself(tmp_path) -> None:
    clip = tmp_path / "clip.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=64x36:rate=24:duration=1",
         "-pix_fmt", "yuv420p", str(clip)],
        check=True,
    )

    frames = extract_frames(clip.read_bytes(), (0, 11, 23))

    assert [frame.size for frame in frames] == [(64, 36)] * 3
    assert frames[0].tobytes() != frames[2].tobytes()


class Service:
    def __init__(self) -> None:
        self.events: list = []

    def apply(self, _generation, event):
        self.events.append(event)
        return SimpleNamespace(applied=True, record=None)


class Storage:
    def __init__(self) -> None:
        self.puts = 0

    def put_object(self, *_args, **_kwargs):
        self.puts += 1


def conclude(world: World, rendered) -> tuple[Service, Storage]:
    service, storage = Service(), Storage()
    runner = FixtureVideoRunner(None, storage, None, gate=world.gate)  # type: ignore[arg-type]
    runner._write_asset = lambda *_args: None  # type: ignore[method-assign]
    runner._output_key = lambda *_args: ("parent/run/video/output.mp4", False)  # type: ignore[method-assign]
    if rendered is not None:
        runner._rendered[GEN] = rendered
    runner._conclude(service, world.record)  # type: ignore[arg-type]
    return service, storage


@pytest.mark.parametrize("scope", ["PARENT_ACCOUNT", "ORGANIZATION"])
def test_parent_and_teacher_videos_become_ready_only_through_the_gate(scope) -> None:
    world = World()
    world.record.scope_kind = scope

    service, storage = conclude(world, world.rendered)

    assert [event.target_state for event in service.events] == ["READY"] and storage.puts == 1


def test_a_blocked_video_is_never_stored() -> None:
    world = World(frames=["UNSAFE"])

    service, storage = conclude(world, world.rendered)

    (event,) = service.events
    assert (event.target_state, event.safe_failure_code) == ("SAFETY_BLOCKED", "SAFETY_BLOCKED")
    assert event.safety_finding_codes == ("G4_UNSAFE",)
    assert event.safety_policy_version == "video_publication_g4_v1"
    assert event.output_asset_ref is None and storage.puts == 0


class Crash(BaseException):
    """The worker process dies."""


class Composing(Renderer):
    """Checks two real pictures through the grid code, and can die while the scenes are drawn."""

    def __init__(self, check, dies: bool = False) -> None:
        super().__init__()
        self.check, self.dies = check, dies
        self.tiles = [
            picture_tile(kind, Image.new("RGB", (24, 24), colour))
            for kind, colour in (("BACKGROUND", "red"), ("PROP", "blue"))
        ]

    def check_safety_assets(self, jobs, *, record=None, history=None):
        check_asset_grid(self.tiles, self.check, record, history)

    def composed_assets(self, jobs):
        return tuple(ComposedAsset(tile.kind, tile.sha256) for tile in self.tiles)

    def render(self, *args, **kwargs):
        if self.dies:
            raise Crash()
        return super().render(*args, **kwargs)


def worker(world: World, renderer: Composing) -> FixtureVideoRunner:
    """A worker process of its own: nothing is carried over but the receipt store."""

    pipeline, _ = _pipeline(render=renderer)
    composing = PipelineVideoRenderer(
        pipeline=pipeline,
        reader=SimpleNamespace(read=lambda _request: world.video),
        safety=lambda _request: VideoAssetReceipts(
            lambda: world.session, RUN, lambda _s: world.store
        ),
    )
    runner = FixtureVideoRunner(None, Storage(), None, composing, world.gate)  # type: ignore[arg-type]
    runner._write_asset = lambda *_args: None  # type: ignore[method-assign]
    runner._output_key = lambda *_args: ("parent/run/video/output.mp4", False)  # type: ignore[method-assign]
    world.record.story_revision_id, world.record.job_ref = "rev-1", "job-1"
    return runner


def test_a_worker_restart_in_mid_composition_resumes_with_a_complete_manifest() -> None:
    world, asked, service = World(), [], Service()

    def check(grid):
        asked.append(grid)
        return "PASS"

    with pytest.raises(Crash):
        worker(world, Composing(check, dies=True))._generate(service, world.record)
    assert len(asked) == 1 and not service.events

    resumed = worker(world, Composing(check))
    resumed._generate(service, world.record)
    rendered = resumed._rendered[GEN]
    resumed._conclude(service, world.record)

    assert [event.target_state for event in service.events] == ["TECHNICAL_VALIDATING", "READY"]
    assert len(asked) == 1  # the pictures that had passed are not asked about again
    assert set(rendered.evidence.manifest.sections) == REQUIRED_KINDS
    assert len(rendered.evidence.manifest.sections[ManifestKind.PROP]) == 1


def test_a_worker_that_restarts_before_publication_composes_again_and_publishes() -> None:
    world, service = World(), Service()

    worker(world, Composing(lambda _grid: "PASS"))._conclude(service, world.record)

    assert [event.target_state for event in service.events] == ["READY"]



def test_resumed_publication_uses_measurements_of_the_new_composition() -> None:
    from dataclasses import replace

    world, service = World(), Service()
    measurements = {"schema_version": "sketch2life.video-technical-measurements.v1",
                    "raw_silence_share": 0.2, "longest_gap_ms": 1400,
                    "gaps_over_900ms": 1, "voice_rate": 0.91}
    resumed = worker(world, Composing(lambda _grid: "PASS"))
    resumed._renderer = SimpleNamespace(
        render=lambda _request: replace(
            world.rendered, technical_validation_measurements=measurements
        )
    )
    resumed._conclude(service, world.record)
    assert service.events[-1].target_state == "READY"
    assert service.events[-1].technical_validation_measurements == measurements


def test_a_resumed_composition_that_cannot_be_made_is_a_technical_failure() -> None:
    world, service = World(), Service()
    runner = worker(world, Composing(lambda _grid: "PASS"))
    runner._renderer = SimpleNamespace(
        render=lambda _request: VideoRenderResult(
            content=b"", media_type="video/mp4", technical_passed=False,
            failure_code="VIDEO_SOURCE_UNAVAILABLE",
        )
    )

    runner._conclude(service, world.record)

    (event,) = service.events
    assert (event.expected_state, event.target_state) == ("SAFETY_VALIDATING", "FAILED")
    assert event.safe_failure_code == "VIDEO_SOURCE_UNAVAILABLE" and event.return_to_script_review


def test_a_real_renderer_cannot_be_run_without_the_gate() -> None:
    renderer = PipelineVideoRenderer(pipeline=None, reader=None)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="G4 gate"):
        FixtureVideoRunner(None, None, None, renderer=renderer)  # type: ignore[arg-type]

    built = build_runner(None, None, None, None, frame_check=lambda _png: "PASS")  # type: ignore[arg-type]
    assert isinstance(built._gate, VideoPublicationGate)


class Rows:
    def __init__(self, *rows) -> None:
        self.rows = list(rows)

    def scalar(self, _statement):
        return "lineage-row"

    def execute(self, _statement):
        row = self.rows.pop(0)
        return SimpleNamespace(
            mappings=lambda: SimpleNamespace(one_or_none=lambda: row, all=lambda: row)
        )


def test_the_expected_story_digest_from_rows_is_the_one_the_g2_receipt_covers() -> None:
    sections = {"opening": "Mở đầu.", "middle": "Giữa.", "ending": "Kết."}
    planned = [{"scene_index": i, "key_term": f"từ {i}"} for i in range(1, 6)]
    told = [{"scene_index": i, "title": f"Cảnh {i}", "narration": f"Câu {i}."} for i in range(1, 6)]
    facts = [{"id": "f1", "text": "Rùa có mai."}]
    completed, _verdict, _reason = decide_displayed(
        {"title": "Rùa", "story": sections, "scenes": told},
        {"scenes": planned, "facts": facts},
    )
    context = {"topic": "rùa", "interests_summary": "", "objectives": ["quan sát"],
               "selected_entries": [{"text": "thích lá"}]}
    revision = {
        "status": "CONFIRMED", "story_sha256": "a" * 64, "title": "Rùa",
        # Stored as JSONB: the order of the keys is not kept.
        "story_content": {
            "ending": "Kết.", "middle": "Giữa.", "opening": "Mở đầu.",
            "learning": {"scenes": planned, "facts": facts},
        },
        "context_revision": 1, "source_asset_sha256": "o" * 64,
    }
    input_row = {"derived_sha256": "d" * 64, "original_sha256": "o" * 64,
                 "derived_asset_ref": "parent/run/derived.png",
                 "original_asset_ref": "parent/run/o.png",
                 "context_snapshot": context}
    record = SimpleNamespace(run_id=RUN, story_revision_id="rev-1", script_hash="a" * 64)

    expected = expected_inputs(Rows(revision, told, input_row), record)  # type: ignore[arg-type]

    assert expected is not None
    assert expected.story_text_sha256 == completed
    assert expected.artwork_sha256 == "d" * 64
    assert context_texts(context) == ("rùa", "thích lá", "quan sát")
    assert len(expected.g0_input_sha256s) == 3
    unconfirmed = {**revision, "status": "DRAFT"}
    assert expected_inputs(Rows(unconfirmed), record) is None  # type: ignore[arg-type]
    unlinked = Rows(revision, told, input_row)
    unlinked.scalar = lambda _statement: None  # type: ignore[method-assign]
    with pytest.raises(DrawingProvenanceMissing):
        expected_inputs(unlinked, record)  # type: ignore[arg-type]
