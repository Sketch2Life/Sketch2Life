from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.gemini.designer import GEAR_WORDS, SHEET_SHAPES, sheet_instructions
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.scene import making
from sketch2life.infrastructure.story_video.layers.scene.posing import _plane_sheet
from sketch2life.infrastructure.story_video.saved_pictures import _SHEETS


def test_gear_sheet_contract() -> None:
    assert "landing gear" in GEAR_WORDS
    assert "blue" not in GEAR_WORDS.lower()
    assert SHEET_SHAPES["gear"] == (1, 3)
    assert "gear" in _SHEETS
    assert sheet_instructions("aircraft")["gear"] == ("21:9", GEAR_WORDS)
    for kind in ("vessel", "bird", "swimmer", "person"):
        assert "gear" not in sheet_instructions(kind)


def test_ground_gear_and_air_model() -> None:
    model = Image.new("RGBA", (100, 40))
    ImageDraw.Draw(model).rectangle((5, 4, 94, 25), fill="red")
    gear = Image.new("RGBA", (100, 50))
    draw = ImageDraw.Draw(gear)
    draw.rectangle((5, 4, 94, 25), fill="red")
    draw.rectangle((30, 26, 35, 44), fill="black")
    figures = (gear, gear, gear)
    assert _plane_sheet(model, model, figures, 0).tobytes() == model.tobytes()
    landed = _plane_sheet(model, model, figures, 1)
    landed_box, model_box = landed.getchannel("A").getbbox(), model.getbbox()
    assert landed_box is not None and model_box is not None
    assert landed_box[3] - landed.height // 2 > model_box[3] - model.height // 2
    assert _plane_sheet(model, model, (), 1).tobytes() == model.tobytes()
@pytest.mark.parametrize("have_gear", [False, True])
def test_sheet_subject_retains_optional_gear(
    monkeypatch: pytest.MonkeyPatch, have_gear: bool,
) -> None:
    model = Image.new("RGBA", (100, 40), "red")
    gear = [Image.new("RGBA", (100, 55), "red") for _ in range(3)]
    page = Image.new("RGB", (300, 80), "white")
    monkeypatch.setattr(making, "_picture", lambda data: page)
    monkeypatch.setattr(making, "design_mask", lambda picture: Image.new("L", picture.size, 255))
    monkeypatch.setattr(making, "living_fidelity", lambda *args: 1.0)
    monkeypatch.setattr(making, "cut_subject", lambda picture, mask: SubjectArt(model))
    monkeypatch.setattr(making, "carried_masks", lambda *args: [])
    monkeypatch.setattr(making, "on_white", lambda art: b"source")
    monkeypatch.setattr(making, "_erase_numbers", lambda picture, count: picture)
    monkeypatch.setattr(making, "sheet_cells", lambda *args: gear)

    def sheets(_source: bytes, *, kind: str, accept: Any) -> None:
        assert kind == "aircraft"
        assert accept("model", b"model")
        if have_gear:
            assert accept("gear", b"gear")

    preparation: Any = SimpleNamespace(_designer=SimpleNamespace(sheets=sheets))
    result = making._sheet_subject(preparation, SubjectArt(model), [], "aircraft")
    assert result is not None
    assert result[4] == (tuple(gear) if have_gear else ())


def test_aircraft_extra_sheet_uses_clean_turnaround_model(monkeypatch: pytest.MonkeyPatch) -> None:
    from sketch2life.infrastructure.gemini import designer

    monkeypatch.setattr(designer, "_aircraft_model", lambda turnaround, model: b"clean")
    seen = []
    instance = object.__new__(designer.GeminiDrawingDesigner)
    instance.one_board = False

    def sheet(source: bytes, name: str, words: str, aspect: str, run: str, accept: Any) -> bytes:
        seen.append((name, source))
        value = name.encode()
        assert accept(name, value)
        return value

    monkeypatch.setattr(instance, "_sheet", sheet)
    result = instance.sheets(b"child", kind="aircraft")
    assert result["model"] == b"clean"
    assert ("gear", b"clean") in seen


def test_a_hollow_strut_is_filled_between_its_two_lines() -> None:
    from PIL import Image

    from sketch2life.infrastructure.story_video.layers.families.vehicle import gear_overlay

    strut = Image.new("RGBA", (30, 10))
    for row in range(10):
        strut.putpixel((10, row), (60, 60, 60, 120))
        strut.putpixel((18, row), (60, 60, 60, 120))
    filled = gear_overlay._filled(strut).getchannel("A")
    assert filled.crop((10, 0, 19, 10)).getextrema() == (255, 255)
    assert filled.crop((0, 0, 10, 10)).getextrema() == (0, 0)
