"""Paired-frame evidence is checked before the picture model runs."""

import io
import shutil
import subprocess
import wave
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from PIL import Image
from test_ffmpeg_assembler import _job, _plan, _Runner
from test_video_pipeline_orchestrator import _pipeline
from test_video_publication_gate import GEN, REQUEST, RUN, Renderer, World, expected_of

from sketch2life.application.services.video_frame_sampling import (
    FRAME_POLICY_VERSION,
    TEXT_FREE_FRAME_POLICY_VERSION,
    sample_frames,
)
from sketch2life.application.services.video_manifest_verification import verify_video_manifest
from sketch2life.application.services.video_safety_receipts import frame_rule_version
from sketch2life.application.video_pipeline.age_profile import FPS
from sketch2life.application.video_pipeline.caption_plan import Cue
from sketch2life.application.video_pipeline.ports import AssembleJob, PlacedChunk, SceneClip
from sketch2life.application.video_pipeline.text_free_check import (
    G4_TEXT_FREE_MISMATCH,
    TextFreeTolerance,
    compare_frame,
)
from sketch2life.domain.drawn_text_check import DrawnText, TextMaskRegion
from sketch2life.domain.video_manifest import RECEIPT_NOT_PASS, ManifestEntry, ManifestKind
from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.story_video.ffmpeg_assembler import (
    FfmpegAssembler,
    encode_text_free_pair_clip,
)
from sketch2life.infrastructure.story_video.layers.core.encoder import encode_mp4
from sketch2life.infrastructure.story_video.layers.core.safety_grid import grid_png
from sketch2life.infrastructure.story_video.pipeline_renderer import PipelineVideoRenderer
from sketch2life.infrastructure.story_video.technical_validator import _faststart, ffprobe
from sketch2life.infrastructure.story_video.video_safety import (
    FRAMES_UNSAFE,
    VideoAssetReceipts,
    VideoPublicationGate,
)
from sketch2life.infrastructure.story_video.video_worker import _text_free_tolerance

TOLERANCE = TextFreeTolerance(0, 0, 0.1, 36)
OPTIONS = {
    "story_video_drawn_text_check": True,
    "story_video_text_free_difference_level": 0,
    "story_video_text_free_max_changed_share": 0,
    "story_video_text_free_max_masked_share": 0.1,
    "story_video_text_free_max_delivery_block_difference": 36,
}


def test_masks_active_boxes_and_counts_outside_changes() -> None:
    published = Image.new("RGB", (10, 10), "black")
    other = published.copy()
    other.putpixel((2, 2), (255, 0, 0))
    record = DrawnText("caption", "x", 1, 0, 100, (1, 1, 4, 4))
    result = compare_frame(published, other, [record], frame_ms=50, difference_level=0)
    assert result.masked_share == 0.09
    assert result.changed_share == 0
    other.putpixel((8, 8), (0, 255, 0))
    result = compare_frame(published, other, [record], frame_ms=50, difference_level=0)
    assert result.changed_share == 0.01
    result = compare_frame(published, other, [record], frame_ms=100, difference_level=0)
    assert result.masked_share == 0
    assert result.changed_share == 0.02


def test_invalid_boxes_and_different_sizes_refuse() -> None:
    picture = Image.new("RGB", (10, 10))
    record = DrawnText("caption", "x", 1, 0, 100, (-1, 1, 4, 4))
    with pytest.raises(ValueError, match=G4_TEXT_FREE_MISMATCH):
        compare_frame(picture, picture, [record], frame_ms=0, difference_level=0)
    with pytest.raises(ValueError, match=G4_TEXT_FREE_MISMATCH):
        compare_frame(picture, Image.new("RGB", (9, 10)), [], frame_ms=0, difference_level=0)


@pytest.mark.parametrize("missing", OPTIONS)
def test_enabled_worker_requires_drawn_text_and_each_tolerance(missing) -> None:
    options = {name: value for name, value in OPTIONS.items() if name != missing}
    with pytest.raises(ValueError, match="requires drawn-text checking and all tolerances"):
        Settings(_env_file=None, story_video_text_free_check=True, **options)
    settings = Settings(_env_file=None, story_video_text_free_check=True, **OPTIONS)
    assert _text_free_tolerance(settings) == TOLERANCE


@pytest.mark.parametrize(("name", "value"), [
    ("story_video_text_free_difference_level", 1),
    ("story_video_text_free_max_changed_share", 0.001),
])
def test_enabled_settings_require_an_exact_master_comparison(name, value) -> None:
    with pytest.raises(ValueError, match="requires an exact comparison outside masks"):
        Settings(_env_file=None, story_video_text_free_check=True, **{**OPTIONS, name: value})


def test_default_assembler_keeps_the_legacy_output_and_runs_one_pass() -> None:
    assert _text_free_tolerance(Settings(_env_file=None)) is None
    job = _job(_plan())
    runner = _Runner()
    assembler = FfmpegAssembler(runner=runner)
    result = assembler.assemble_recorded(job)
    assert result.video == b"FINAL"
    assert result.text_free_video is None
    assert result.published_master is None
    assert result.text_mask_regions is None
    muxes = [command for command in runner.commands if command[-1].endswith("final.mp4")]
    assert len(muxes) == 1
    assert "libx264" in muxes[0]
    assert "yuv420p" in muxes[0]


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="local FFmpeg required")
@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="local ffprobe required")
def test_real_delivery_preserves_the_legacy_format_and_refuses_wrong_master(tmp_path) -> None:
    first = replace(_plan().scenes[0], target_frames=12, hold_frames=0)
    plan = replace(_plan(), scenes=(first,), total_frames=12)
    picture = Image.new("RGB", (1280, 720), (128, 128, 128))
    clip = SceneClip(1, encode_mp4([picture] * 12, size=picture.size, fps=FPS), 12, final=True)
    tone = io.BytesIO()
    with wave.open(tone, "wb") as wav:
        wav.setparams((1, 2, 48_000, 0, "NONE", "not compressed"))
        wav.writeframes((b"\x00\x0c" * 24 + b"\x00\xf4" * 24) * 500)
    job = AssembleJob(
        plan, (clip,), (PlacedChunk(0, tone.getvalue(), 0, 0, 500),),
        (Cue(0, 500, "Dog", "narration"),),
    )
    assembler = FfmpegAssembler()
    baseline = assembler.assemble_recorded(job)
    stale_evidence = replace(clip, text_free_video=b"unreadable", text_mask_regions=())
    assert assembler.assemble_recorded(replace(job, clips=(stale_evidence,))) == baseline

    master_clip = encode_text_free_pair_clip([picture] * 12, size=picture.size, fps=FPS)
    paired_clip = replace(clip, video=master_clip, text_free_video=master_clip)
    paired = assembler.assemble_recorded(replace(job, clips=(paired_clip,), text_free_check=True))
    fields = (
        "codec_name", "profile", "pix_fmt", "color_range", "color_space", "color_transfer",
        "color_primaries", "chroma_location",
    )
    path = tmp_path / "delivery.mp4"
    path.write_bytes(baseline.video)
    legacy, _ = ffprobe(path)["streams"]
    path.write_bytes(paired.video)
    delivery, audio = ffprobe(path)["streams"]
    assert (delivery["codec_name"], delivery["profile"], delivery["pix_fmt"]) == (
        "h264", "High", "yuv420p",
    )
    assert tuple(delivery.get(key) for key in fields) == tuple(legacy.get(key) for key in fields)
    assert audio["codec_name"] == "aac" and _faststart(paired.video)

    world, _, _, _ = _paired_world()
    gate = VideoPublicationGate(
        lambda: world.session,
        frame_check=lambda png: world.looked.append(png) or "PASS",
        repository=lambda _session: world.store, expected=lambda *_args: expected_of(world.video),
        drawn_text_check=True, text_free_tolerance=TOLERANCE,
    )
    evidence = replace(
        world.rendered.evidence, plan=plan, published_master=paired.published_master,
        text_free_video=paired.text_free_video, text_mask_regions=paired.text_mask_regions,
    )

    def rendered(video: bytes):
        sections = {
            **evidence.manifest.sections,
            ManifestKind.FINAL_MP4: (ManifestEntry(0, sha256(video).hexdigest()),),
        }
        bound = replace(evidence, manifest=replace(evidence.manifest, sections=sections))
        return replace(world.rendered, content=video, evidence=bound)

    assert gate.refusals(world.record, rendered(paired.video)) == ()
    assert len(world.looked) == 1
    world.looked.clear()
    assert paired.published_master
    with TemporaryDirectory(dir=tmp_path) as directory:
        master_path = Path(directory) / "master.mp4"
        master_path.write_bytes(paired.published_master)
        for size, color in ((8, "magenta"), (6, "0x404040")):
            changed = Path(directory) / f"fault-{size}.mp4"
            command = assembler._delivery_command(master_path, changed)
            codec_index = command.index("-c:v")
            command[codec_index:codec_index] = [
                "-vf", f"drawbox=x=29:y=553:w={size}:h={size}:color={color}:t=fill",
            ]
            subprocess.run(command, check=True, capture_output=True, timeout=120)
            fault = changed.read_bytes()
            assert gate.refusals(world.record, rendered(fault)) == (G4_TEXT_FREE_MISMATCH,)
            assert not world.mp4_receipts(fault)
    assert world.looked == []


def test_pipeline_passes_paired_video_and_text_regions_to_publication() -> None:
    class PairedRenderer(Renderer):
        def render(self, job):
            assert job.text_free_check
            return replace(
                super().render(job), final=True, drawn_text=(),
                text_free_video=b"scene without text", text_mask_regions=(),
            )

    class Reader:
        def read(self, _request):
            return world.video

    world = World()
    pipeline, _ = _pipeline(
        render=PairedRenderer(), assembler=FfmpegAssembler(runner=_Runner()),
    )
    renderer = PipelineVideoRenderer(
        pipeline=pipeline, reader=Reader(), drawn_text_check=True, text_free_check=True,
        safety=lambda _request: VideoAssetReceipts(
            lambda: world.session, RUN, lambda _s: world.store,
        ),
    )
    rendered = renderer.render(REQUEST)
    assert rendered.evidence.published_master == b"x"
    assert rendered.evidence.text_free_video == b"FINAL"
    assert rendered.evidence.text_mask_regions
    assert rendered.evidence.drawn_text_sha256


def _paired_world(fault=None, verdict="PASS"):
    world = World(frames=[verdict], drawn_text_check=True)
    evidence = world.with_evidence(DRAWN_TEXT=(_drawn_entry(),)).evidence
    total = evidence.plan.total_frames
    region = TextMaskRegion(0, total * 1000 / 24, (0, 0, 2, 2))
    if fault == "large mask":
        region = replace(region, box=(0, 0, 64, 36))
    evidence = replace(
        evidence, drawn_text_sha256=_drawn_entry().sha256,
        published_master=None if fault == "missing master" else b"master",
        text_free_video=None if fault == "missing bytes" else b"clean",
        text_mask_regions=None if fault == "missing regions" else (region,),
    )
    world.rendered = replace(world.rendered, evidence=evidence)
    published = Image.new("RGB", (64, 36))
    published.putpixel((1, 1), (255, 255, 255))
    clean = Image.new("RGB", (63 if fault == "size" else 64, 36))
    if fault == "changed pixels":
        clean.putpixel((20, 20), (255, 0, 0))

    delivery = published.copy()
    if fault == "delivery differs in mask":
        delivery.paste("magenta", (0, 0, 2, 2))

    def frames(mp4, numbers):
        if mp4 == b"clean" and fault == "unreadable":
            raise ValueError("decode failed")
        wanted = len(numbers) - int(mp4 == b"clean" and fault == "unreadable sample")
        pictures = {b"clean": clean, b"master": published}
        return [pictures.get(mp4, delivery)] * wanted

    gate = VideoPublicationGate(
        lambda: world.session,
        frame_check=lambda png: world.looked.append(png) or world.answers.pop(0),
        repository=lambda _session: world.store, expected=lambda *_args: expected_of(world.video),
        frames=frames, drawn_text_check=True, text_free_tolerance=TOLERANCE,
        frame_layout=lambda mp4: (64, 36, total + int(mp4 == b"clean" and fault == "count")),
    )
    return world, gate, published, clean


def _drawn_entry():
    return ManifestEntry(0, "a" * 64)


@pytest.mark.parametrize("fault", [
    "missing bytes", "missing regions", "large mask", "changed pixels", "size",
    "count", "unreadable", "unreadable sample", "missing master", "delivery differs in mask",
])
def test_missing_or_mismatched_evidence_blocks_before_the_picture_check(fault) -> None:
    world, gate, _, _ = _paired_world(fault)
    assert gate.refusals(world.record, world.rendered) == (G4_TEXT_FREE_MISMATCH,)
    assert world.looked == []
    assert not world.mp4_receipts()


@pytest.mark.parametrize(("answer", "codes"), [("PASS", ()), ("UNSAFE", (FRAMES_UNSAFE,))])
def test_model_sees_the_text_free_grid_and_the_receipt_binds_both_grids(answer, codes) -> None:
    world, gate, published, clean = _paired_world(verdict=answer)
    assert gate.refusals(world.record, world.rendered) == codes
    count = len(sample_frames(world.rendered.evidence.plan))
    shown = grid_png([clean] * count)
    original = grid_png([published] * count)
    assert world.looked == [shown]
    (receipt,) = world.mp4_receipts()
    binding = frame_rule_version(TEXT_FREE_FRAME_POLICY_VERSION, original, shown)
    assert receipt.rule_version == binding
    assert len(receipt.rule_version) <= 128


@pytest.mark.parametrize("paired_first", [True, False])
def test_final_receipts_are_not_reused_across_modes(paired_first) -> None:
    world, paired, _, _ = _paired_world()
    world.answers = ["PASS", "PASS"]
    count = len(sample_frames(world.rendered.evidence.plan))
    legacy_png = grid_png([Image.new("RGB", (64, 36))] * count)
    gates = (paired, world.gate) if paired_first else (world.gate, paired)
    for gate in gates:
        assert gate.refusals(world.record, world.rendered) == ()
    assert len(world.looked) == 2
    assert len(world.mp4_receipts()) == 2
    assert any(
        receipt.rule_version == frame_rule_version(FRAME_POLICY_VERSION, legacy_png)
        for receipt in world.mp4_receipts()
    )


def test_manifest_verification_requires_the_exact_paired_binding() -> None:
    world, gate, _, _ = _paired_world()
    assert gate.refusals(world.record, world.rendered) == ()
    (receipt,) = world.mp4_receipts()
    evidence = world.rendered.evidence
    common = {
        "run_id": RUN, "generation_id": GEN, "expected": expected_of(world.video),
        "receipts": world.store, "mp4_bytes": world.rendered.content, "require_drawn_text": True,
    }
    decision = verify_video_manifest(
        evidence.manifest, final_frame_bindings=(receipt.rule_version,), **common,
    )
    assert decision.ok
    wrong = frame_rule_version(TEXT_FREE_FRAME_POLICY_VERSION, b"original", b"different text-free")
    decision = verify_video_manifest(evidence.manifest, final_frame_bindings=(wrong,), **common)
    assert decision.reasons == (RECEIPT_NOT_PASS,)
