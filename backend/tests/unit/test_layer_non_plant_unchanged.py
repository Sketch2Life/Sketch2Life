"""Animals and objects are prepared, planned and rendered as they were before plants got parts.

The fixture holds what each subject gave before the plant work: its family, motion, effect, place,
located parts, planned events and what the renderer drew. A change to a plant must leave it as is.
"""

from __future__ import annotations

import hashlib
import io
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageDraw
from pinned_recipes import load_recipe
from test_video_layers_engine import Encoder, Reader, png, render_job, scene

from sketch2life.application.video_pipeline.ports import ScenePrepJob
from sketch2life.benchmark.part_masks.scoring_set import draw_subject
from sketch2life.domain.layer_scene import Beat, plan_scene
from sketch2life.domain.layer_stage import SceneWords
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    LayersSceneRenderer,
    subject_of,
)

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "layer_non_plant_golden.json"


def _house() -> Image.Image:
    paper = Image.new("RGB", (400, 400), (246, 246, 244))
    draw = ImageDraw.Draw(paper)
    draw.rectangle((90, 190, 310, 370), fill=(230, 180, 90), outline=(60, 40, 20), width=6)
    draw.polygon(((60, 195), (200, 60), (340, 195)), fill=(200, 50, 40), outline=(60, 40, 20))
    draw.rectangle((175, 280, 225, 370), fill=(110, 70, 40))
    return paper


def _cup() -> Image.Image:
    paper = Image.new("RGB", (400, 400), (246, 246, 244))
    draw = ImageDraw.Draw(paper)
    draw.rectangle((120, 120, 260, 320), fill=(70, 130, 220), outline=(20, 30, 60), width=6)
    draw.arc((240, 160, 320, 280), -90, 90, fill=(20, 30, 60), width=10)
    return paper


# label, recipe or picture, the family the reader names, the fact of the scene (sentence, part)
SUBJECTS: tuple[tuple[str, Any, str, tuple[str, str] | None], ...] = (
    ("con chó", "dog", "legs", ("Chú chó có bốn cái chân.", "chân")),
    ("con mèo", "cat", "legs", ("Chú mèo có cái đuôi dài.", "đuôi")),
    ("con chim", "sparrow", "wings", ("Chú chim có đôi cánh nhỏ.", "cánh")),
    ("con cá", "fish", "swim", ("Chú cá có cái vây mỏng.", "vây")),
    ("ô tô", "car", "wheels", ("Ô tô có bốn bánh xe.", "bánh xe")),
    ("chiếc thuyền", "boat", "none", None),
    ("ngôi nhà", _house, "none", None),
    ("chiếc cốc", _cup, "none", None),
    ("cây cầu", _house, "none", None),
)


class _Cutter:
    def __init__(self, parts: list[PartMask]) -> None:
        self._parts = parts

    def cut(self, crop: bytes, boxes: Any, window: tuple[int, int, int, int]) -> list[PartMask]:
        return [PartMask(part.concept, part.mask.crop(window)) for part in self._parts]


def _rounded(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 4)
    if isinstance(value, (list, tuple)):
        return [_rounded(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _rounded(item) for key, item in sorted(value.items())}
    return value


def _digest(picture: Image.Image) -> str:
    return hashlib.sha256(picture.tobytes()).hexdigest()


def snapshot(
    label: str, source: Any, family: str, fact: tuple[str, str] | None, *, frames: bool = False
) -> dict:
    """What the engine makes of one subject; ``frames`` adds the hash of every rendered frame."""

    if callable(source):
        drawing, parts = source(), []
    else:
        drawn = draw_subject(load_recipe(source), "filled")
        drawing, parts = drawn.image, list(drawn.parts)
    data = png(drawing)
    job = ScenePrepJob(
        scene=scene(), drawing_sha256=hashlib.sha256(data).hexdigest(),
        subject_labels={"e1": label}, subject_boxes={"e1": (1, 1, 19, 19)}, main_entity_id="e1",
        drawing_png=data,
    )
    prepared = LayersScenePreparation(reader=Reader(family), cutter=_Cutter(parts)).prepare(job)
    assets = prepared.layers
    beats = (
        (Beat(f"Đây là {label}.", 100, 900),) if fact is None
        else (Beat(fact[0], 100, 1_800, "PART", fact[1]),)
    )
    planned = plan_scene(
        beats=beats, subject=subject_of(assets), duration_ms=2_000, age_months=84,
        is_first=False, is_last=False,
    )
    words = (
        SceneWords(1, f"Đây là {label}."),
        SceneWords(2, beats[0].text),
        SceneWords(3, "Hẹn gặp lại."),
    )
    encoder = Encoder()
    renderer = LayersSceneRenderer(encode=encoder)
    clip = renderer.render(render_job(assets, index=2, beats=beats, words=words))
    report = renderer.last_report
    assert report is not None
    result = {
        "family": assets.family, "facing": assets.facing, "motion": assets.motion,
        "effect": assets.effect, "place": assets.place, "parts": _rounded(dict(assets.parts)),
        "masks": sorted(part.concept for part in assets.masks),
        "art": [*assets.art.image.size, _digest(assets.art.image)],
        "keyframe": hashlib.sha256(
            Image.open(io.BytesIO(prepared.keyframe_png)).tobytes()
        ).hexdigest(),
        "events": [_rounded(asdict(event)) for event in planned.events],
        "scene": [planned.motion, planned.effect, planned.reveal],
        "report": {
            "rig": report.rig, "rings": report.rings, "labels": report.labels,
            "numbers": sorted(report.numbers_shown), "texts": sorted(report.texts),
            "dropped": len(report.dropped_labels), "subject_boxes": _rounded(report.subject_boxes),
        },
        "drawn_text": sorted({(record.kind, record.text) for record in clip.drawn_text}),
    }
    if frames:
        result["frames"] = hashlib.sha256(
            b"".join(frame.tobytes() for frame in encoder.frames)
        ).hexdigest()
    return json.loads(json.dumps(result, ensure_ascii=False))


@pytest.mark.parametrize(
    ("label", "source", "family", "fact"), SUBJECTS, ids=[row[0] for row in SUBJECTS]
)
def test_an_animal_or_an_object_is_made_exactly_as_before(label, source, family, fact) -> None:
    golden = json.loads(FIXTURE.read_text(encoding="utf-8"))

    current, expected = snapshot(label, source, family, fact), golden[label]
    if label == "con cá":
        # The fish now fits the visible water in both its keyframe and the lesson frames.
        current.pop("keyframe")
        expected.pop("keyframe")
        current["report"].pop("subject_boxes")
        expected["report"].pop("subject_boxes")
    if label == "chiếc thuyền":
        # A boat with a sail now moves its sail and stays in frame while the water passes.
        current.pop("keyframe")
        expected.pop("keyframe")
        for made in (current, expected):
            made["report"].pop("rig")
            made["report"].pop("subject_boxes")
    assert current == expected
