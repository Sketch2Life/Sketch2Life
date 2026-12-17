"""Measure the paired G4 render locally with synthetic drawings and no services."""

from __future__ import annotations

import io
import subprocess
import tempfile
import time
import wave
from collections.abc import Sequence
from copy import copy
from dataclasses import replace
from pathlib import Path

from PIL import Image, ImageDraw

from sketch2life.application.services.video_frame_sampling import sample_frames
from sketch2life.application.video_pipeline.age_profile import FPS
from sketch2life.application.video_pipeline.caption_plan import Cue
from sketch2life.application.video_pipeline.orchestrator import (
    published_text_mask_regions,
)
from sketch2life.application.video_pipeline.ports import (
    AssembledVideo,
    AssembleJob,
    PlacedChunk,
    ScenePrepJob,
    SceneRenderJob,
)
from sketch2life.application.video_pipeline.text_free_check import (
    PixelComparison,
    compare_frame,
    delivery_block_difference,
)
from sketch2life.application.video_pipeline.video_plan import (
    PLAN_SCHEMA,
    ScenePlan,
    VideoPlan,
)
from sketch2life.benchmark.part_masks.scoring_set import draw_subject, load_recipe
from sketch2life.domain.drawn_text_check import ExpectedDrawnText, TextMaskRegion
from sketch2life.domain.layer_scene import INVITATION_TEXT, MOVE_WORDS, Beat
from sketch2life.infrastructure.story_video.ffmpeg_assembler import (
    DELIVERY_VIDEO,
    FfmpegAssembler,
    encode_text_free_pair_clip,
)
from sketch2life.infrastructure.story_video.layers.core.backdrop import painted_backdrop
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayerAssets,
    LayersScenePreparation,
    LayersSceneRenderer,
)
from sketch2life.infrastructure.story_video.technical_validator import _faststart, ffprobe
from sketch2life.infrastructure.story_video.video_frames import extract_frames
from sketch2life.infrastructure.story_video.video_safety import _extract_pair_frames, _frame_layout

ROOT = Path(__file__).resolve().parents[1]
MASK_CAP = 0.08
VIDEO_FIELDS = (
    "codec_name", "profile", "pix_fmt", "color_range", "color_space",
    "color_transfer", "color_primaries", "chroma_location",
)


def _tone() -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setparams((1, 2, 48_000, 0, "NONE", "not compressed"))
        wav.writeframes((b"\x00\x0c" * 24 + b"\x00\xf4" * 24) * 2000)
    return buffer.getvalue()


def _video(
    *, hold: bool, enabled: bool,
) -> tuple[AssembledVideo, tuple[TextMaskRegion, ...], VideoPlan, float]:
    out = io.BytesIO()
    draw_subject(load_recipe("dog"), "filled").image.save(out, "PNG")
    scene = ScenePlan(1, "scene-1", 0, 72, 0, 19, "Dog", "", "", ("dog",), (), (), ())
    prep = LayersScenePreparation().prepare(ScenePrepJob(
        scene=scene, drawing_sha256="a" * 64, drawing_png=out.getvalue(), main_entity_id="dog",
        subject_labels={"dog": "chó"}, subject_boxes={"dog": (0, 0, 20, 20)},
    ))
    assert isinstance(prep.layers, LayerAssets)
    backdrop = Image.new("RGB", (1280, 720), (128, 128, 128))
    draw = ImageDraw.Draw(backdrop)
    draw.rectangle((640, 0, 1279, 359), fill=(240, 90, 20))
    draw.ellipse((920, 120, 1090, 320), fill=(25, 50, 235))
    painter = copy(prep.layers.renderer)
    painter._backdrop = painted_backdrop(backdrop, 0.74, backdrop.size, prep.layers.place)
    assets = replace(prep.layers, renderer=painter, parts={
        "chân": ((0.22, 0.66, 0.32, 0.88), (0.6, 0.66, 0.7, 0.88)),
        "đuôi": ((0.7, 0.28, 0.95, 0.53),),
    })
    text = "Chó có hai chân." if hold else "Chó có đuôi."
    expected = ExpectedDrawnText(
        text, {1: ("chân", "đuôi"), 2: ("đuôi",)}, "chó", MOVE_WORDS, INVITATION_TEXT,
        ("chân", "đuôi"), {1: text, 2: "Chó chạy."}, {1: 2}, "chó",
    )
    scenes = (scene,) if not hold else (
        replace(scene, hold_frames=4),
        replace(scene, index=2, scene_id="scene-2", start_frame=76, target_frames=48),
    )
    total = sum(s.target_frames + s.hold_frames for s in scenes)
    plan = VideoPlan(PLAN_SCHEMA, "b" * 64, "3-5", "dog", "Dog", total, scenes)
    jobs = [
        SceneRenderJob(
            s, prep.keyframe_png, scene_count=len(scenes), age_months=48, layers=assets,
            beats=(Beat(text, 120, 2000, "PART", "chân" if hold else "đuôi", True),)
            if s.index == 1 else (Beat("Chó chạy.", 120, 1700, "USE"),),
            expected_drawn_text=expected, text_free_check=enabled,
        )
        for s in scenes
    ]
    started = time.perf_counter()
    renderer = LayersSceneRenderer(asset_safety=lambda _grid: "PASS")
    renderer.check_safety_assets(jobs)
    clips = renderer.render_many(jobs)
    records = [record for clip in clips for record in clip.drawn_text or ()]
    assert any(record.kind in {"part", "count"} for record in records)
    if hold:
        assert any(record.numeric_badge for clip in clips for record in clip.drawn_text or ())
        assert any(record.kind == "move" for clip in clips for record in clip.drawn_text or ())
    cues = [Cue(0, 1550, text, "narration")]
    cues.append(Cue(1550, plan.total_ms, "Hãy nhìn hình và cùng đếm với mình nhé.", "narration"))
    # The second video exercises normalisation, the last-frame hold, and assembler-drawn text.
    assembly = AssembleJob(
        plan, clips, (PlacedChunk(0, _tone(), 0, 0, 1700),), cues,
        part_labels={1: "đuôi"} if hold else {},
        expected_drawn_text=expected, text_free_check=enabled,
    )
    result = FfmpegAssembler().assemble_recorded(assembly)
    elapsed = time.perf_counter() - started
    regions = published_text_mask_regions(assembly, result) if enabled else ()
    return result, regions or (), plan, elapsed


def _measure(
    result: AssembledVideo, regions: Sequence[TextMaskRegion], plan: VideoPlan,
) -> tuple[list[PixelComparison], list[int], tuple[float, int, int]]:
    assert result.published_master and result.text_free_video and regions
    for video in (result.video, result.published_master, result.text_free_video):
        assert _frame_layout(video) == (1280, 720, plan.total_frames)
    good: list[PixelComparison] = []
    scores: list[int] = []
    for start in range(0, plan.total_frames, 16):
        numbers = tuple(range(start, min(start + 16, plan.total_frames)))
        originals = extract_frames(result.published_master, numbers)
        counterparts = extract_frames(result.text_free_video, numbers)
        deliveries = _extract_pair_frames(result.video, numbers)
        references = _extract_pair_frames(result.published_master, numbers, delivery_reference=True)
        for index, left, right, delivery, reference in zip(
            numbers, originals, counterparts, deliveries, references, strict=True,
        ):
            good.append(compare_frame(
                left, right, regions, frame_ms=index * 1000 / FPS, difference_level=0,
            ))
            scores.append(delivery_block_difference(delivery, reference))
    index = sample_frames(plan)[1]
    (left,) = extract_frames(result.published_master, (index,))
    (clean,) = extract_frames(result.text_free_video, (index,))
    (reference,) = _extract_pair_frames(result.published_master, (index,), delivery_reference=True)
    ImageDraw.Draw(clean).rectangle((29, 553, 36, 560), fill="magenta")
    outside_fault = compare_frame(
        left, clean, regions, frame_ms=index * 1000 / FPS, difference_level=0,
    ).changed_share

    square = left.copy()
    dark = left.copy()
    assert dark.getpixel((32, 556)) == (128, 128, 128), dark.getpixel((32, 556))
    ImageDraw.Draw(square).rectangle((29, 553, 36, 560), fill="magenta")
    ImageDraw.Draw(dark).ellipse((29, 553, 34, 558), fill=(64, 64, 64))
    return good, scores, (
        outside_fault, _fault_score(square, reference), _fault_score(dark, reference),
    )


def _fault_score(changed: Image.Image, master: Image.Image) -> int:
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "changed.mp4"
        output = Path(folder) / "delivery.mp4"
        source.write_bytes(encode_text_free_pair_clip([changed], size=changed.size, fps=FPS))
        subprocess.run(  # noqa: S603 - local files, fixed arguments
            ["ffmpeg", "-v", "error", "-xerror", "-i", str(source), *DELIVERY_VIDEO, str(output)],
            check=True, capture_output=True, timeout=120,
        )
        (delivery,) = extract_frames(output.read_bytes(), (0,))
        return delivery_block_difference(delivery, master)


def _probe(video: bytes) -> tuple[str, ...]:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "delivery.mp4"
        path.write_bytes(video)
        streams = ffprobe(path)["streams"]
    picture, sound = streams
    return (
        *(str(picture.get(name, "unknown")) for name in VIDEO_FIELDS),
        str(sound["codec_name"]), str(_faststart(video)),
    )


def main() -> None:
    report = ROOT / "tmp/day47/s3/MEASUREMENT.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    tempfile.tempdir = str(report.parent)
    rows = [
        "# Local G4 text-free pixel measurement", "",
        "1280x720 at 24 fps. Synthetic scenes, stubbed asset verdict, local FFmpeg and Pillow.",
        "Render timing includes asset checking, scene drawing, audio mux and delivery encoding.",
        "The comparison covers every frame. The runtime gate checks only the policy samples.", "",
        "| Scene fixture | Frames | Changed outside masks, max | Masked share, max "
        "| Outside 8x8 fault | Good delivery p95 / max | Delivery 8x8 fault "
        "| Delivery dark fault |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    greatest_good = 0
    smallest_fault = 255
    valid = True
    for label, hold in (("Part and captions", False), ("Count, movement, captions and hold", True)):
        result, regions, plan, on_seconds = _video(hold=hold, enabled=True)
        good, scores, (outside, square, dark) = _measure(result, regions, plan)
        changed = max(pair.changed_share for pair in good)
        masked = max(pair.masked_share for pair in good)
        p95 = sorted(scores)[(95 * len(scores) + 99) // 100 - 1]
        rows.append(
            f"| {label} | {len(scores)} | {changed:.6%} | {masked:.4%} | {outside:.6%} "
            f"| {p95} / {max(scores)} | {square} | {dark} |"
        )
        valid &= changed == 0 and masked <= MASK_CAP and outside > 0
        greatest_good = max(greatest_good, max(scores))
        smallest_fault = min(smallest_fault, square, dark)

    off, _, _, off_seconds = _video(hold=True, enabled=False)
    off_probe, on_probe = _probe(off.video), _probe(result.video)
    assert result.published_master and result.text_free_video
    rows.extend((
        "", "## Two-scene render and ffprobe comparison", "",
        "| Mode | Seconds | Delivery bytes | Published master bytes | Text-free master bytes |",
        "|---|---:|---:|---:|---:|",
        f"| Off | {off_seconds:.2f} | {len(off.video):,} | 0 | 0 |",
        f"| On | {on_seconds:.2f} | {len(result.video):,} | {len(result.published_master):,} "
        f"| {len(result.text_free_video):,} |",
        "", "| ffprobe field | Off | On |", "|---|---|---|",
    ))
    names = (*VIDEO_FIELDS, "audio codec", "faststart (MP4 atom order)")
    rows.extend(
        f"| {name} | {before} | {after} |"
        for name, before, after in zip(names, off_probe, on_probe, strict=True)
    )
    (off_frame,) = _extract_pair_frames(off.video, (0,))
    (on_frame,) = _extract_pair_frames(result.video, (0,))
    rows.extend(("", "| Flat backdrop RGB check | Off | On |", "|---|---|---|"))
    for name, position in (
        ("Gray", (32, 556)), ("Orange", (800, 80)), ("Blue", (1000, 210)),
    ):
        off_pixel, on_pixel = off_frame.getpixel(position), on_frame.getpixel(position)
        rows.append(f"| {name} | {off_pixel} | {on_pixel} |")
    rows.extend((
        "", f"Delivery size change: {len(result.video) / len(off.video) - 1:+.1%}.",
        "", "Proposed master-to-master tolerance: exact RGB outside masks, with an 8% mask cap.",
        "", "Delivery score: maximum rounded mean of the largest absolute RGB channel delta "
        "over sliding 5x5 windows after subjecting the master to the delivery chroma "
        "conversion. Faults were encoded with the same video codec settings. "
        "The dark fault is a 6x6 ellipse (RGB 64 on RGB 128).",
    ))
    if greatest_good < smallest_fault:
        threshold = (greatest_good + smallest_fault) // 2
        rows.append(
            f"Proposed delivery limit: {threshold}/255. Good maximum {greatest_good}, "
            f"smallest fault {smallest_fault}, gap {smallest_fault - greatest_good} levels."
        )
    else:
        rows.append(
            f"No separating tolerance for this measure. Good maximum {greatest_good}, "
            f"smallest fault {smallest_fault}."
        )
    rows.extend((
        "", "The fixtures establish a local margin only. Peak process RSS and handset playback "
        "were not measured.",
    ))
    newline = "\r\n" if report.exists() and b"\r\n" in report.read_bytes() else "\n"
    report.write_text("\n".join(rows) + "\n", encoding="utf-8", newline=newline)
    if not valid or greatest_good >= smallest_fault or off_probe != on_probe:
        raise SystemExit("Measurement failed. See MEASUREMENT.md.")


if __name__ == "__main__":
    main()
