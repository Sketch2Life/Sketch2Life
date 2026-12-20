"""The folder of redraws and plates is used first; only a missing picture is painted."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.story_video import video_worker
from sketch2life.infrastructure.story_video.layers.core.picture_library import reading_as
from sketch2life.infrastructure.story_video.saved_pictures import (
    LibraryScenery,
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
    assert isinstance(video_worker._scenery(on), LibraryScenery)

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


def test_places_kept_with_the_product_are_read_before_any_is_painted(tmp_path: Path) -> None:
    (tmp_path / "elephant").mkdir()
    (tmp_path / "elephant" / "background.pond.day.png").write_bytes(b"kept-pond")
    painter = Painter()
    painter.places = painter.paint_places
    scenery = LibraryScenery(painter, tmp_path)
    with reading_as("elephant"):
        assert scenery.places(("pond", "meadow")) == {
            "pond": b"kept-pond", "meadow": b"painted",
        }
    assert painter.asked == [("meadow",)]
    with reading_as("elephant"):
        assert LibraryScenery(None, tmp_path).places(("forest",)) == {}
    with reading_as("elephant"):  # the real library: the elephant's own places, nothing borrowed
        assert "pond" in LibraryScenery().places(("pond",))


def test_only_the_car_has_the_car_road_plates() -> None:
    with reading_as("car"):
        assert {"road", "bridge", "sunset"} <= set(LibraryScenery().plates())
    for subject in ("elephant", "police_officer", "bicycle", "boat", "airplane", "cat", None):
        with reading_as(subject):
            assert LibraryScenery().plates() == {}, subject
            assert LibraryScenery().places(("road",)) == {}, subject


def _still_png() -> bytes:
    import io

    from PIL import Image, ImageDraw

    page = Image.new("RGB", (100, 100), (255, 255, 255))
    ImageDraw.Draw(page).rectangle((20, 20, 80, 80), fill=(90, 60, 30))
    out = io.BytesIO()
    page.save(out, "PNG")
    return out.getvalue()




def test_no_joints_are_ever_asked_for_or_read_from_skeleton_files(tmp_path: Path) -> None:
    """The fixed joints live in rig.json only: no skeleton*.json is kept, and no painter is
    asked for joints (no paid call)."""

    class Painter:
        def skeleton(self, picture: bytes) -> dict[str, object]:
            raise AssertionError("asked for joints")

    designer = SavedDrawingDesigner(tmp_path / "runs", Painter())
    assert not hasattr(designer, "skeleton")


def test_joints_that_land_off_the_drawing_do_not_fit() -> None:
    import io

    from PIL import Image

    from sketch2life.infrastructure.story_video.layers.core.skeleton_fit import joints_fit

    still = Image.open(io.BytesIO(_still_png())).convert("RGBA")
    on = {"legs": [{"hip": [500, 400], "foot": [500, 700], "width": 50}]}
    off = {"legs": [{"hip": [50, 50], "foot": [50, 100], "width": 50}]}
    assert joints_fit(on, still.copy()) is True  # a full-alpha page: ink is everywhere
    assert joints_fit({"legs": []}, still) is False
    still.putalpha(Image.new("L", still.size, 0))
    assert joints_fit(on, still) is False and joints_fit(off, still) is False


def test_a_folder_named_for_the_lesson_subject_is_tried_before_any_other(tmp_path: Path) -> None:
    for subject in ("chef", "teacher"):
        (tmp_path / subject).mkdir()
        (tmp_path / subject / "model.png").write_bytes(f"{subject}-model".encode())
    designer = SavedDrawingDesigner(tmp_path)
    with reading_as("teacher"):
        found = designer.sheets(b"cut", kind="person")
    # "chef" sorts first, but a model drawn for another subject is not this teacher's.
    assert found == {"model": b"teacher-model"}
    with reading_as("teacher"):
        taken = designer.sheets(b"cut", kind="person", accept=lambda name, data: b"chef" in data)
    assert taken == {"model": b"chef-model"}  # still only the ones that are accepted
