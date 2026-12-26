"""A train's character sheet: two boards (turnaround, then a fresh side view with its smoke), the
sheet's model and smoke used in the video, wheels on the rails."""

from __future__ import annotations

import io
import logging
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.infrastructure.gemini import board, designer
from sketch2life.infrastructure.gemini.designer import (
    SHEET_SHAPES,
    TRAIN_BOARD_WORDS,
    TRAIN_SIDE_WORDS,
    TRAIN_STAGES,
    GeminiDrawingDesigner,
)
from sketch2life.infrastructure.story_video import saved_pictures
from sketch2life.infrastructure.story_video.layers.families.vehicle.sheet_smoke import (
    sheet_plume,
    smoke_of,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.tracks import draw_wagons
from sketch2life.infrastructure.story_video.layers.scene import making
from sketch2life.infrastructure.story_video.layers.scene.making import _sheet_train

GREEN, RED, GREY = (60, 150, 60), (200, 40, 50), (150, 150, 152)


def _png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.convert("RGB").save(out, "PNG")
    return out.getvalue()


def _loco(
    draw: ImageDraw.ImageDraw, left: int, top: int, size: int = 120, *, smoke: int = 0,
) -> int:
    """A toy locomotive in side view (body, cab, chimney, three wheels); the lowest ink row."""

    draw.rectangle((left, top + 50, left + size, top + 100), fill=GREEN)
    draw.rectangle((left + size - 40, top + 20, left + size, top + 100), fill=RED)
    draw.rectangle((left + 10, top + 20, left + 25, top + 50), fill=RED)  # chimney
    for wheel in range(3):
        cx = left + 20 + wheel * 40
        draw.ellipse((cx - 14, top + 90, cx + 14, top + 118), fill=(0, 0, 0))
    if smoke:
        draw.ellipse((left + 20, top + 22 - smoke, left + 20 + smoke, top + 22), fill=GREY)
    return top + 118


def _first_board() -> bytes:
    page = Image.new("RGB", (1200, 1200), "white")
    draw = ImageDraw.Draw(page)
    for cell in range(5):
        _loco(draw, 20 + cell * 235, 200, 100)
        draw.rectangle((100 + cell * 235, 360, 112 + cell * 235, 390), fill=(0, 0, 0))  # digit
    for cell in range(2):
        _loco(draw, 200 + cell * 500, 700, 100, smoke=20 + 20 * cell)
        draw.rectangle((260 + cell * 500, 860, 272 + cell * 500, 890), fill=(0, 0, 0))
    return _png(page)


def _side_board() -> bytes:
    page = Image.new("RGB", (1200, 1200), "white")
    draw = ImageDraw.Draw(page)
    _loco(draw, 500, 200, 150)
    draw.rectangle((580, 400, 592, 430), fill=(0, 0, 0))
    for cell in range(2):
        _loco(draw, 200 + cell * 500, 760, 150, smoke=30 + 40 * cell)
        draw.rectangle((280 + cell * 500, 960, 292 + cell * 500, 990), fill=(0, 0, 0))
    return _png(page)


class _Client:
    def __init__(self, side: bytes | None = None) -> None:
        self.calls: list[tuple[bytes, str, str]] = []
        self._side = _side_board() if side is None else side

    def redraw(
        self, source: bytes, instruction: str, *, run: str, attempt: int = 0, aspect: str = "4:3",
    ) -> tuple[str, bytes, object]:
        self.calls.append((source, instruction, aspect))
        side = instruction.startswith("The picture is a toy steam train")
        return "image/png", self._side if side else _first_board(), None


def _painter(client: _Client) -> GeminiDrawingDesigner:
    painter = GeminiDrawingDesigner.__new__(GeminiDrawingDesigner)
    painter.client = client  # type: ignore[assignment]
    return painter


def _child() -> bytes:
    return _png(Image.new("RGB", (64, 64), "white"))


def test_a_train_is_drawn_in_two_boards_each_asked_square() -> None:
    assert [name for name, _words, _aspect in TRAIN_STAGES] == ["board", "side"]
    assert all(aspect == "1:1" for _name, _words, aspect in TRAIN_STAGES)
    assert "figures 3, 6 and 7" in TRAIN_BOARD_WORDS
    assert "about 45% of it differs from the picture and about 55%" in TRAIN_BOARD_WORDS
    assert "three-quarter view" in TRAIN_SIDE_WORDS
    assert "true side view facing left" in TRAIN_SIDE_WORDS
    assert SHEET_SHAPES["smoke"] == (1, 2) and SHEET_SHAPES["side"] == (1, 1)
    assert "smoke" in saved_pictures._SHEETS


def test_the_first_board_gives_a_turnaround_and_the_second_a_fresh_side_view_and_smoke() -> None:
    client = _Client()
    found = _painter(client).sheets(_child(), kind="train")

    assert set(found) == {"model", "turnaround", "smoke"}
    assert [call[2] for call in client.calls] == ["1:1", "1:1"]
    assert client.calls[0][0] == _child()  # board 1 is drawn from the child's picture
    second = Image.open(io.BytesIO(client.calls[1][0])).convert("RGB")
    assert client.calls[1][0] != _child()  # board 2 from one figure of board 1 alone
    assert np.asarray(second)[0].min() == 255  # on a white page with room round it
    model = Image.open(io.BytesIO(found["model"]))
    assert model.width == model.height >= 512  # the side view, padded square
    smoke = Image.open(io.BytesIO(found["smoke"]))
    assert smoke.width > smoke.height  # two figures, one row
    black = (np.asarray(smoke.convert("RGB")).sum(axis=2) < 100).sum()
    assert black < 0.2 * smoke.width * smoke.height  # wheels, and no digit left under them


def test_a_failed_second_board_falls_back_to_the_first_boards_side_view(
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = _Client(side=_png(Image.new("RGB", (1200, 1200), "white")))
    with caplog.at_level(logging.WARNING):
        found = _painter(client).sheets(_child(), kind="train")

    assert set(found) == {"model", "turnaround"}
    assert "gemini_train_side_fallback" in caplog.text
    assert len(client.calls) == 1 + designer.ATTEMPTS


def test_the_side_board_is_cut_into_a_square_model_and_a_pair_of_smokes() -> None:
    cut = board.split_side(_side_board())
    assert cut is not None and set(cut) == {"model", "smoke"}
    assert board.split_side(_png(Image.new("RGB", (400, 400), "white"))) is None


def test_the_smoke_is_lifted_off_the_sheet_and_drawn_leaving_the_chimney() -> None:
    cut = board.split_side(_side_board())
    assert cut is not None
    smoke_sheet = Image.open(io.BytesIO(cut["smoke"])).convert("RGBA")
    half = smoke_sheet.width // 2
    figures = [smoke_sheet.crop((0, 0, half, smoke_sheet.height)),
               smoke_sheet.crop((half, 0, smoke_sheet.width, smoke_sheet.height))]
    smoke = smoke_of(figures)
    assert smoke is not None and smoke.big.height > smoke.small.height
    assert smoke_of(figures[:1]) is None

    picture = Image.new("RGB", (600, 400), "white")
    sheet_plume(picture, (300, 260), 0.3, True, smoke, 200.0)
    grey = np.asarray(picture).astype(int)
    assert (np.abs(grey - 255).sum(axis=2) > 30)[:260].any()  # above the chimney
    assert not (np.abs(grey - 255).sum(axis=2) > 30)[300:].any()  # nothing under it


def _art(image: Image.Image) -> SimpleNamespace:
    from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt

    return SubjectArt(image.convert("RGBA"), paper=(255, 255, 255))


def _toy_art() -> Image.Image:
    page = Image.new("RGB", (400, 250), "white")
    _loco(ImageDraw.Draw(page), 100, 60, 200)
    from sketch2life.infrastructure.story_video.layers.core.art import cut_subject
    from sketch2life.infrastructure.story_video.layers.families.walker.redraw import living_mask

    mask = living_mask(page)
    assert mask is not None
    return cut_subject(page, mask).image


def test_the_locomotive_comes_from_the_sheet_not_from_the_childs_strokes() -> None:
    child = _toy_art()
    side = Image.new("RGB", (400, 250), "white")
    _loco(ImageDraw.Draw(side), 100, 60, 200)
    marked = Image.fromarray(np.asarray(side).copy())
    ImageDraw.Draw(marked).rectangle((130, 90, 150, 110), fill=(10, 10, 200))  # the sheet only
    seen: list[bytes] = []

    def sheets(cut_png: bytes, *, kind: str, accept) -> dict[str, bytes]:
        seen.append(cut_png)
        assert kind == "train" and accept("model", _png(marked))
        return {}

    preparation = SimpleNamespace(_designer=SimpleNamespace(sheets=sheets))
    found = _sheet_train(preparation, _art(child), [])  # type: ignore[arg-type]

    assert found is not None
    art, _masks, _views, puffs = found
    pixels = np.asarray(art.image.convert("RGB")).astype(int)
    assert ((pixels[..., 2] > 150) & (pixels[..., 0] < 60)).any()  # the sheet's blue mark
    assert puffs is None  # no smoke sheet, none lifted
    bottom = art.image.getchannel("A").getbbox()[3]
    black = np.flatnonzero((pixels.sum(axis=2) < 60).any(axis=1))
    assert abs(int(black[-1]) + 1 - bottom) <= 2  # the lowest wheel ink is the picture's foot


def test_without_sheets_the_run_stops_with_a_clear_code_and_the_gap_is_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    preparation = SimpleNamespace(_designer=SimpleNamespace(sheets=lambda *a, **k: {}))
    with caplog.at_level(logging.WARNING), pytest.raises(
        VideoPipelineError, match="VIDEO_DRAWING_SHEET_UNAVAILABLE",
    ):
        _sheet_train(preparation, _art(_toy_art()), [])  # type: ignore[arg-type]
    assert "layers_sheet_unavailable kind=train" in caplog.text
    assert making._sheet_train is _sheet_train


def test_wagon_wheels_stand_on_the_same_rail_as_the_locomotives() -> None:
    picture = Image.new("RGBA", (800, 400), (255, 255, 255, 255))
    wagon = Image.new("RGBA", (120, 60), (0, 0, 0, 0))
    ImageDraw.Draw(wagon).rectangle((0, 0, 119, 59), fill=(20, 20, 220, 255))
    engine = (300.0, 150.0, 500.0, 300.0)
    draw_wagons(picture, engine, True, art=wagon)
    blue = (np.asarray(picture.convert("RGB")).astype(int)[..., 2] > 200) & (
        np.asarray(picture.convert("RGB")).astype(int)[..., 0] < 60)
    rows = np.flatnonzero(blue.any(axis=1))
    assert abs(int(rows[-1]) + 1 - 300) <= 2
