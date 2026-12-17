"""The folder of redraws and plates is used first; only a missing picture is painted."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.story_video import video_worker
from sketch2life.infrastructure.story_video.saved_pictures import (
    SavedDrawingDesigner,
    SavedRideScenery,
)


def _folder(root: Path) -> Path:
    for subject in ("bus", "elephant"):
        (root / subject).mkdir()
        (root / subject / "side.png").write_bytes(f"{subject}-side".encode())
    (root / "elephant" / "front.png").write_bytes(b"elephant-front")
    (root / "plates").mkdir()
    (root / "plates" / "pond.png").write_bytes(b"pond")
    return root


def test_the_redraw_the_engine_accepts_is_taken_with_its_own_other_sides(tmp_path: Path) -> None:
    designer = SavedDrawingDesigner(_folder(tmp_path))
    assert designer.views(b"cut") == {}  # no redraw was taken for this cut yet
    found = designer.design(b"cut", accept=lambda data: data.startswith(b"elephant"), living=True)
    assert found == b"elephant-side"
    assert designer.views(b"cut", living=True) == {"front": b"elephant-front"}
    assert designer.design(b"other", accept=lambda data: False) is None


def test_plates_are_read_by_name(tmp_path: Path) -> None:
    scenery = SavedRideScenery(_folder(tmp_path))
    assert scenery.places(("meadow", "pond")) == {"pond": b"pond"}
    (tmp_path / "plates" / "road.png").write_bytes(b"road")
    assert scenery.plates() == {"road": b"road"}  # the ride story's own names only


def test_the_folder_is_off_unless_set_and_refused_outside_local_test(tmp_path: Path) -> None:
    off = Settings(_env_file=None, env="local")
    assert off.story_video_saved_pictures is None
    assert video_worker._designer(off) is None and video_worker._scenery(off) is None

    on = Settings(_env_file=None, env="local", story_video_saved_pictures=tmp_path)
    assert isinstance(video_worker._designer(on), SavedDrawingDesigner)
    assert isinstance(video_worker._scenery(on), SavedRideScenery)

    with pytest.raises(ValueError, match="saved story pictures"):
        Settings.model_construct(
            env="staging", story_video_saved_pictures=tmp_path,
        ).enforce_deployment_provider_policy()


class Painter:
    """Stands for the Gemini designer and scenery: no provider is called."""

    def __init__(self, works: bool = True) -> None:
        self.works, self.asked = works, []

    def design(self, cut_png, *, accept, living=False):
        self.asked.append("side")
        return b"painted-side" if self.works and accept(b"painted-side") else None

    def views(self, cut_png, *, accept, living=False, only=None):
        self.asked.append(tuple(only))
        return {name: f"painted-{name}".encode() for name in only} if self.works else {}

    def plates(self, only=None):
        self.asked.append(tuple(only))
        return {name: b"painted" for name in only} if self.works else {}

    paint_places = plates


def test_a_missing_picture_is_painted_saved_and_then_read_from_the_folder(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    painter = Painter()
    designer, scenery = SavedDrawingDesigner(tmp_path, painter), SavedRideScenery(tmp_path, painter)
    assert designer.design(b"cut", living=True) == b"painted-side"
    assert designer.views(b"cut", living=True)["rear"] == b"painted-rear"
    assert scenery.places(("meadow", "pond")) == {"meadow": b"painted", "pond": b"painted"}
    assert painter.asked == ["side", ("front", "three_quarter_front", "rear"), ("meadow", "pond")]
    assert "source=gemini item=side" in caplog.text and "source=cache" not in caplog.text

    again = Painter()
    designer, scenery = SavedDrawingDesigner(tmp_path, again), SavedRideScenery(tmp_path, again)
    assert designer.design(b"cut") == b"painted-side"
    assert len(designer.views(b"cut")) == 3 and len(scenery.places(("meadow", "pond"))) == 2
    assert again.asked == [] and "source=cache item=pond" in caplog.text


def test_only_what_the_folder_lacks_is_asked_for(tmp_path: Path) -> None:
    painter = Painter()
    root = _folder(tmp_path)
    designer = SavedDrawingDesigner(root, painter)
    designer.design(b"cut", accept=lambda data: data == b"elephant-side")
    assert designer.views(b"cut")["front"] == b"elephant-front"
    SavedRideScenery(root, painter).places(("pond", "meadow"))
    assert painter.asked == [("three_quarter_front", "rear"), ("meadow",)]


@pytest.mark.parametrize("painter", [None, Painter(works=False)], ids=["off", "failing"])
def test_without_a_painter_the_engine_keeps_its_fallback(
    tmp_path: Path, painter: Painter | None,
) -> None:
    assert SavedDrawingDesigner(tmp_path, painter).design(b"cut") is None
    assert SavedRideScenery(tmp_path, painter).places(("meadow",)) == {}
    assert SavedRideScenery(tmp_path, painter).plates() == {}
    assert list(tmp_path.rglob("*.png")) == []
