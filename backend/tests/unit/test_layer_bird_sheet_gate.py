from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.scene import making


def _run(monkeypatch: pytest.MonkeyPatch, kind: str, living: float, board: float) -> bool:
    model = Image.new("RGBA", (100, 40), "red")
    page = Image.new("RGB", (100, 40), "white")
    for name in ("living_mask", "design_mask"):
        monkeypatch.setattr(making, name, lambda picture: Image.new("L", picture.size, 255))
    monkeypatch.setattr(making, "_picture", lambda data: page)
    monkeypatch.setattr(making, "living_fidelity", lambda *args: living)
    monkeypatch.setattr(making, "board_fidelity", lambda *args: board)
    monkeypatch.setattr(making, "cut_subject", lambda picture, mask: SubjectArt(model))
    monkeypatch.setattr(making, "carried_masks", lambda *args: [])
    monkeypatch.setattr(making, "on_white", lambda art: b"source")
    taken: list[bool] = []

    def sheets(_source: bytes, *, kind: str, accept: Any) -> None:
        taken.append(accept("model", b"model"))

    preparation: Any = SimpleNamespace(_designer=SimpleNamespace(sheets=sheets))
    try:
        making._sheet_subject(preparation, SubjectArt(model), [], kind)
    except VideoPipelineError:  # a refused model leaves no sheet: the run stops with its code
        assert not taken[0]
    return taken[0]


def test_bird_model_is_held_to_the_board_measure(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _run(monkeypatch, "bird", living=0.34, board=0.60)
    assert not _run(monkeypatch, "bird", living=0.9, board=0.3)


def test_made_thing_keeps_the_strict_measure(monkeypatch: pytest.MonkeyPatch) -> None:
    assert not _run(monkeypatch, "aircraft", living=0.34, board=0.9)
    assert _run(monkeypatch, "aircraft", living=0.9, board=0.1)
