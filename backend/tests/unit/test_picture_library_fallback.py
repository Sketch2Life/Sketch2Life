"""An approved library picture is used first; the painter is asked only for what it lacks."""

from __future__ import annotations

import io
from collections.abc import Sequence
from pathlib import Path

import pytest
from PIL import Image

from sketch2life.application.video_pipeline.ports import PictureRequest, VideoPipelineError
from sketch2life.domain.story_video.approved_catalogue import nearest_prop
from sketch2life.infrastructure.gemini.client import _job
from sketch2life.infrastructure.story_video.layers.core.painted import TRIES, PictureStudio
from sketch2life.infrastructure.story_video.layers.core.picture_library import (
    LIBRARY,
    PictureLibrary,
)

_SHARED_PLACES = (
    "airport", "beach", "classroom", "fire_station", "garden", "garden_pond", "garden_path",
    "hospital_room",
    "kitchen", "lake_bottom", "lake_surface", "living_room", "meadow", "mountain_meadow",
    "parking_lot", "police_station", "sky_clouds", "snowy_field", "stream", "tree_branch",
    "village_market", "village_road", "yard",
)
_SHARED_PROPS = (
    "dry_branch", "fallen_leaves", "lost_child", "market_stall", "puddle", "rainbow", "seaweed",
)
PAINTED = (10, 200, 10)
KEPT = (200, 10, 10)


def _png(colour: tuple[int, int, int], size: tuple[int, int] = (64, 36)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, colour).save(out, "PNG")
    return out.getvalue()


def _prop_png() -> bytes:
    """A small red thing on white paper: a prop the studio can cut out."""

    picture = Image.new("RGB", (64, 64), "white")
    picture.paste(Image.new("RGB", (24, 24), (200, 20, 20)), (20, 20))
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


class _Painter:
    def __init__(self, *, fails: bool = False) -> None:
        self.fails = fails
        self.rounds: list[list[str]] = []

    def paint(self, requests: Sequence[PictureRequest]) -> list[bytes]:
        self.rounds.append([request.text for request in requests])
        if self.fails:
            raise VideoPipelineError("PAINTER_DOWN")
        return [_prop_png() if request.kind == "prop" else _png(PAINTED) for request in requests]

    def paint_ahead(self, requests: Sequence[PictureRequest]) -> None:
        raise AssertionError("not asked")


class _Checker:
    def __init__(self, rejects: tuple[str, ...] = ()) -> None:
        self.rejects = rejects

    def check_picture(self, png: bytes, kind: str, asked: str) -> tuple[str, ...]:
        return ("bad",) if asked in self.rejects else ()


@pytest.fixture
def library(tmp_path: Path) -> PictureLibrary:
    folder = tmp_path / "chicken"
    folder.mkdir()
    Image.new("RGB", (64, 36), KEPT).save(folder / "background.yard.day.png")
    for code in ("rice_pile", "flower"):
        Image.new("RGBA", (20, 10), (*KEPT, 255)).save(folder / f"prop.{code}.png")
    return PictureLibrary(tmp_path)


def _studio(painter: _Painter, checker: _Checker, library: PictureLibrary) -> PictureStudio:
    return PictureStudio(painter, checker, run_painter=lambda: painter, library=library)


def _direction(place: str, *props: str) -> dict[str, object]:
    return {
        "background_en": place,
        "props": [{"name_en": name, "side": "left", "size": "small"} for name in props],
    }


def test_library_hit_makes_no_painter_call(library: PictureLibrary) -> None:
    painter = _Painter()
    scene = _studio(painter, _Checker(), library).scene(
        "d", _direction("yard", "a pile of rice", "flower"), "day"
    )
    assert scene.background is not None and scene.background.getpixel((0, 0)) == KEPT
    assert [prop.picture.getpixel((0, 0)) for prop in scene.props] == [(*KEPT, 255)] * 2
    assert painter.rounds == []
    assert scene.sources == (
        ("background", "yard", "library"),
        ("prop", "rice_pile", "library"),
        ("prop", "flower", "library"),
    )


def test_library_hit_skips_ahead_painting(library: PictureLibrary) -> None:
    painter = _Painter()  # paint_ahead raises if it is ever called
    _studio(painter, _Checker(), library).ahead("d", _direction("yard"), "day")


def test_library_miss_asks_the_painter_once_and_reports_gemini(library: PictureLibrary) -> None:
    painter = _Painter()
    scene = _studio(painter, _Checker(), library).scene(
        "d", _direction("meadow", "a flower", "a ball"), "day"
    )
    assert scene.background is not None and scene.background.getpixel((0, 0)) == PAINTED
    assert painter.rounds == [["meadow", "ball"]]  # flower is in the library: not asked
    by_code = {prop.name: prop for prop in scene.props}
    assert by_code["ball"].source == "gemini" and by_code["ball"].painted
    assert by_code["flower"].source == "library" and not by_code["flower"].painted
    assert scene.sources[0] == ("background", "meadow", "gemini")


def test_mixed_scene_asks_only_for_what_the_library_lacks(library: PictureLibrary) -> None:
    painter = _Painter()
    scene = _studio(painter, _Checker(), library).scene(
        "d", _direction("yard", "a ball"), "day"
    )
    assert scene.background is not None and scene.background.getpixel((0, 0)) == KEPT
    assert painter.rounds == [["ball"]]
    assert scene.background_source == "library"


def test_library_picture_is_kept_when_the_painter_would_be_rejected(
    library: PictureLibrary,
) -> None:
    painter = _Painter()
    studio = _studio(painter, _Checker(("yard",)), library)
    scene = studio.scene("d", _direction("yard"), "day")
    assert scene.background is not None and scene.background.getpixel((0, 0)) == KEPT
    assert painter.rounds == []


def test_painter_rejected_every_try_for_a_missing_code_leaves_no_background(
    library: PictureLibrary,
) -> None:
    painter = _Painter()
    scene = _studio(painter, _Checker(("meadow",)), library).scene("d", _direction("meadow"), "day")
    assert scene.background is None and scene.sources == ()
    assert painter.rounds == [["meadow"]] * TRIES


def test_prop_without_library_or_painting_is_reported_drawn(tmp_path: Path) -> None:
    studio = PictureStudio(None, _Checker(), library=PictureLibrary(tmp_path))
    scene = studio.scene("d", _direction("yard", "flower"), "day")
    assert scene.sources == (("prop", "flower", "drawn"),)


def test_unavailable_painter_gives_library_pictures_without_another_call(
    library: PictureLibrary,
) -> None:
    painter = _Painter(fails=True)
    scene = _studio(painter, _Checker(), library).scene(
        "d", _direction("yard", "a pile of rice"), "day"
    )
    assert scene.background is not None and scene.background.getpixel((0, 0)) == KEPT
    assert [(prop.name, prop.picture.size) for prop in scene.props] == [("rice_pile", (20, 10))]
    assert painter.rounds == []


def test_studio_without_painter_uses_the_library(library: PictureLibrary) -> None:
    studio = PictureStudio(None, _Checker(), library=library)
    scene = studio.scene("d", _direction("yard", "flower"), "day")
    assert scene.background is not None and scene.background.getpixel((0, 0)) == KEPT
    assert [prop.picture.size for prop in scene.props] == [(20, 10)]


def test_missing_light_has_no_library_background(library: PictureLibrary) -> None:
    studio = PictureStudio(None, _Checker(), library=library)
    assert studio.scene("d", _direction("yard"), "night").background is None


def test_library_background_comes_before_a_nearby_scene(tmp_path: Path) -> None:
    (tmp_path / "chicken").mkdir()
    Image.new("RGB", (64, 36), KEPT).save(tmp_path / "chicken" / "background.yard.night.png")

    class NightRejected(_Painter):
        def paint(self, requests: Sequence[PictureRequest]) -> list[bytes]:
            self.rounds.append([request.light for request in requests])
            return [b"" if r.light == "night" else _png(PAINTED) for r in requests]

    studio = _studio(NightRejected(), _Checker(), PictureLibrary(tmp_path))
    day, night = studio.scenes(
        [("d", _direction("yard"), "day"), ("d", _direction("yard"), "night")]
    )
    assert day.background is not None and day.background.getpixel((0, 0)) == PAINTED
    assert night.background is not None and night.background.getpixel((0, 0)) == KEPT


def test_prop_without_painting_or_library_is_drawn_or_left_out(tmp_path: Path) -> None:
    studio = PictureStudio(None, _Checker(), library=PictureLibrary(tmp_path))
    scene = studio.scene("d", _direction("yard", "flower", "chicken coop"), "day")
    assert [prop.name for prop in scene.props] == ["flower"]


@pytest.mark.parametrize(
    ("name", "code"),
    [
        ("chicken_coop", "chicken_coop"),
        ("a small wooden hen house", "chicken_coop"),
        ("the coop", "chicken_coop"),
        ("rice_pile", "rice_pile"),
        ("a heap of rice", "rice_pile"),
        ("golden rice grains", "rice_pile"),
        ("lost_child", "lost_child"),
        ("a lost boy", "lost_child"),
    ],
)
def test_coop_and_rice_names_reach_their_codes(name: str, code: str) -> None:
    assert nearest_prop(name) == code


@pytest.mark.parametrize("code", ["chicken_coop", "rice_pile"])
def test_the_painter_accepts_the_new_codes(code: str) -> None:
    prompt, _seed, aspect = _job(PictureRequest("prop", code, "day", 1))
    assert code.replace("_", " ") in prompt and aspect == "1:1"


def test_shipped_library_holds_the_approved_pictures_with_props_cut_out() -> None:
    found = sorted(path.relative_to(LIBRARY).as_posix() for path in LIBRARY.rglob("*.png"))
    assert found == sorted([
        "chicken/prop.chicken_coop.png",
        "chicken/prop.rice_pile.png",
        "dog/prop.flower_bush.png",
        *(f"backgrounds/background.{code}.{light}.png"
          for code in _SHARED_PLACES for light in ("day", "night")),
        *(f"props/prop.{code}.png" for code in _SHARED_PROPS),
    ])
    shipped = PictureLibrary()
    for code in _SHARED_PLACES:
        for light in ("day", "night"):
            picture = shipped.background(code, light)
            assert picture is not None and picture.size == (1344, 756)
    for code in _SHARED_PROPS:
        cut = shipped.prop(code)
        assert cut is not None and cut.mode == "RGBA" and cut.getpixel((0, 0))[3] == 0
    assert shipped.background("yard", "day") is not None
    assert shipped.background("garden", "day") is not None
    for code in ("police_station", "fire_station", "parking_lot"):
        picture = shipped.background(code, "day")
        assert picture is not None and picture.size == (1344, 756)
    for code in ("chicken_coop", "rice_pile", "flower_bush"):
        picture = shipped.prop(code)
        assert picture is not None
        counts = picture.getchannel("A").histogram()
        assert counts[0] > 0 and counts[255] > 0
