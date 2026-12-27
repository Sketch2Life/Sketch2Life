"""The clean redraw of a vehicle and its told journey, with a fake painter (no paid call)."""

from __future__ import annotations

import base64
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from motion_drawings import car_drawing
from PIL import Image, ImageDraw
from test_video_layers_engine import job, png

from sketch2life.domain.layer_stage import SceneWords
from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.gemini.client import GeminiClient
from sketch2life.infrastructure.gemini.cost import Ledger
from sketch2life.infrastructure.gemini.designer import (
    GeminiDrawingDesigner,
)
from sketch2life.infrastructure.gemini.flow import drawing_designer
from sketch2life.infrastructure.story_video.layers.families.vehicle.redraw import (
    FAITHFUL,
    design_mask,
    fidelity_scores,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.story import (
    lamp_at,
)
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
)


def design_picture() -> Image.Image:
    """The car of the shared drawing, alone on white: what a good redraw looks like."""

    drawn = car_drawing()
    picture = Image.new("RGB", drawn.size, "white")
    box = (70, 100, 590, 352)
    car = drawn.crop(box).convert("RGB")
    mask = car.point(lambda v: v).convert("L").point(lambda v: 255 if v < 240 else 0)
    ImageDraw.floodfill(mask, (0, 0), 0)
    picture.paste(car, box[:2], mask)
    return picture


class Painter:
    def __init__(self, picture: Image.Image | None, status: int = 200) -> None:
        self.picture, self.status, self.sent = picture, status, []

    def __call__(self, url: str, headers: dict, body: bytes, timeout: float) -> tuple[int, bytes]:
        self.sent.append(json.loads(body))
        assert self.picture is not None
        data = {"mimeType": "image/png", "data": base64.b64encode(png(self.picture)).decode()}
        candidate = {"finishReason": "STOP", "content": {"parts": [{"inlineData": data}]}}
        return self.status, json.dumps({"candidates": [candidate]}).encode()


def designer(painter: Painter, path: Path, **limits: Decimal) -> GeminiDrawingDesigner:
    return GeminiDrawingDesigner(
        GeminiClient(
            environment="test",
            synthetic_data=True,
            transport=painter,
            values={"GEMINI_API_KEY": "fake-credential"},
            ledger=Ledger(path, **limits),
            sleep=lambda delay: None,
        )
    )


def test_the_redraw_is_off_unless_its_own_setting_is_on(monkeypatch: Any) -> None:
    monkeypatch.delenv("SKETCH2LIFE_GEMINI_DRAWING_REDRAW", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-credential")
    assert drawing_designer(Settings(env="test", gemini_synthetic_data=True)) is None
    on = Settings(env="test", gemini_synthetic_data=True, gemini_drawing_redraw=True)
    assert drawing_designer(on) is not None
    real = Settings(env="test", gemini_drawing_redraw=True)  # not declared synthetic
    assert drawing_designer(real) is None


def test_the_cut_of_a_design_keeps_its_windows_and_refuses_a_picture_not_on_white() -> None:
    mask = design_mask(design_picture())
    assert mask is not None
    assert mask.getpixel((280, 150)) == 255  # inside a window
    assert mask.getpixel((5, 5)) == 0
    assert design_mask(Image.new("RGB", (200, 200), (120, 130, 140))) is None


def recoloured(picture: Image.Image) -> Image.Image:
    """The same car painted green instead of red."""

    red, green, blue = picture.split()
    return Image.merge("RGB", (green, red, blue))


def squashed(picture: Image.Image) -> Image.Image:
    """The same car, half as tall: other proportions."""

    mask = design_mask(picture)
    assert mask is not None
    car = picture.crop(mask.getbbox())
    out = Image.new("RGB", picture.size, "white")
    out.paste(car.resize((car.width, car.height // 2)), (40, 150))
    return out


def test_fidelity_keeps_a_faithful_redraw_and_refuses_other_colours_or_shapes(
    tmp_path: Path,
) -> None:
    reference = prepared(None, tmp_path).art.image  # the cut the designer is sent
    for picture, faithful in (
        (design_picture(), True), (recoloured(design_picture()), False),
        (squashed(design_picture()), False),
    ):
        mask = design_mask(picture)
        assert mask is not None
        scores = fidelity_scores(reference, picture, mask)
        assert (scores["score"] >= FAITHFUL) is faithful, scores


def prepared(painter: Painter | None, tmp_path: Path) -> Any:
    given = None if painter is None else designer(painter, tmp_path / "ledger.json")
    preparation = LayersScenePreparation(size=(640, 360), designer=given)
    return preparation.prepare(job(label="car", drawing=car_drawing())).layers


WORDS = tuple(SceneWords(index, "Chiếc xe chạy trên con đường.") for index in range(1, 5))


def test_the_lamps_are_found_where_they_were_drawn(tmp_path: Path) -> None:
    layer = prepared(None, tmp_path).renderer._subject
    head = lamp_at(layer, "head")
    assert head is not None and head[2] == -1 and head[0] < layer.width * 0.2
