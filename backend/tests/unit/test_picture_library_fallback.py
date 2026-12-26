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
    clear_missing,
    missing,
    needs_report,
    subject_folder,
)

pytestmark = pytest.mark.real_library

# What each folder of the shipped library holds (owner rule 2026-12-18: a subject reads only its
# own folder and ``shared``).
_BACKGROUNDS = {
    "airplane": ("airport", "sky_clouds"),
    "boat": ("lake_surface",),
    "car": ("bridge", "cloud", "obstacle", "parking_lot", "road", "road_to_sun", "sunset", "tree"),
    "cat": ("yard",),
    "chef": ("kitchen", "village_market", "village_road"),
    "dog": ("garden",),
    "doctor": ("hospital_room",),
    "elephant": ("forest", "garden_path", "meadow", "meadow_sunset", "pond"),
    "firefighter": ("fire_station",),
    "fish": ("lake_bottom",),
    "police_officer": ("crossing", "park", "station", "street", "street_sunset"),
    "shared": (
        "beach", "garden_pond", "living_room", "meadow", "mountain_meadow", "police_station",
        "snowy_field", "stream", "tree_branch",
    ),
    "teacher": ("classroom", "garden_path", "yellow_flower"),
}
_NO_NIGHT = {"car": ("bridge", "cloud", "obstacle", "road", "road_to_sun", "sunset", "tree"),
             "elephant": ("forest", "garden_path", "meadow", "meadow_sunset", "pond"),
             "police_officer": ("crossing", "park", "station", "street", "street_sunset"),
             "teacher": ("yellow_flower",)}
_PROPS = {
    "cat": ("fallen_leaves",),
    "chicken": ("chicken_coop", "rice_pile"),
    "fish": ("seaweed",),
    "shared": ("dry_branch", "flower_bush", "market_stall", "puddle", "rainbow"),
    "train": ("high_speed_train_wagon", "train_wagon"),
}
_SHARED_FILES = (
    "company.ducks",
    *(f"people/prop.{n}" for n in ("father", "grandfather", "grandmother", "hug", "lost_child",
                                   "mother")),
    *(f"people/walk.{n}" for n in ("father", "grandfather", "grandmother", "lost_child", "mother")),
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
    folder = tmp_path / "shared"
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


def test_prop_without_library_or_painting_is_reported_missing_not_drawn(tmp_path: Path) -> None:
    clear_missing()
    studio = PictureStudio(None, _Checker(), library=PictureLibrary(tmp_path))
    scene = studio.scene("d", _direction("yard", "flower"), "day", subject="cat")
    assert scene.sources == () and scene.props == ()
    assert missing() == ("cat/background.yard", "cat/prop.flower")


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


def test_missing_light_takes_the_day_plate_to_be_lit_later(library: PictureLibrary) -> None:
    # ``painted._plate``: a place kept only by day stands in for its night, and the engine
    # grades it; a place the library does not hold at all has no background.
    studio = PictureStudio(None, _Checker(), library=library)
    night = studio.scene("d", _direction("yard"), "night")
    assert night.background is not None and night.background.getpixel((0, 0)) == KEPT
    assert night.background_source == "library"
    assert studio.scene("d", _direction("kitchen"), "night").background is None


def test_library_background_comes_before_a_nearby_scene(tmp_path: Path) -> None:
    (tmp_path / "shared").mkdir()
    Image.new("RGB", (64, 36), KEPT).save(tmp_path / "shared" / "background.yard.night.png")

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


def test_prop_without_painting_or_library_is_left_out(tmp_path: Path) -> None:
    studio = PictureStudio(None, _Checker(), library=PictureLibrary(tmp_path))
    scene = studio.scene("d", _direction("yard", "flower", "chicken coop"), "day")
    assert scene.props == ()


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


def _shipped() -> set[str]:
    return {path.relative_to(LIBRARY).as_posix() for path in LIBRARY.rglob("*.png")}


def test_shipped_library_holds_every_approved_picture_in_its_subject_folder() -> None:
    found = _shipped()
    wanted = {
        *(f"{folder}/background.{code}.day.png"
          for folder, codes in _BACKGROUNDS.items() for code in codes),
        *(f"{folder}/background.{code}.night.png"
          for folder, codes in _BACKGROUNDS.items() for code in codes
          if code not in _NO_NIGHT.get(folder, ())),
        *(f"{folder}/prop.{code}.png" for folder, codes in _PROPS.items() for code in codes),
        *(f"shared/{name}.png" for name in _SHARED_FILES),
    }
    assert wanted <= found, sorted(wanted - found)


def test_shipped_library_has_only_subject_folders_and_shared() -> None:
    top = {path.name for path in LIBRARY.iterdir() if path.is_dir()}
    assert not {"backgrounds", "props", "people", "places"} & top
    assert "shared" in top
    for path in sorted(_shipped()):
        folder, name = path.split("/", 1)
        assert folder in top and not name.startswith("places/"), path
        # a car plate is the car's: nothing but the car folder holds one
        assert folder == "car" or "road_to_sun" not in name, path


def test_shipped_pictures_are_read_with_the_right_size_and_cut() -> None:
    cat = PictureLibrary(subject="cat")
    assert cat.background("yard", "day").size == (1344, 756)  # type: ignore[union-attr]
    assert PictureLibrary(subject="car").background("road", "day") is not None
    for code in ("puddle", "rainbow", "dry_branch", "market_stall", "lost_child", "mother"):
        cut = PictureLibrary().prop(code)
        assert cut is not None and cut.mode == "RGBA" and cut.getpixel((0, 0))[3] == 0, code
    for code in ("chicken_coop", "rice_pile"):
        picture = PictureLibrary(subject="chicken").prop(code)
        assert picture is not None
        counts = picture.getchannel("A").histogram()
        assert counts[0] > 0 and counts[255] > 0


def test_a_subject_reads_only_its_own_folder_and_shared(tmp_path: Path) -> None:
    for folder, colour in (("cat", (1, 1, 1)), ("dog", (2, 2, 2)), ("shared", (3, 3, 3))):
        (tmp_path / folder).mkdir()
        Image.new("RGB", (8, 8), colour).save(tmp_path / folder / f"background.{folder}.day.png")
    Image.new("RGB", (8, 8), (9, 9, 9)).save(tmp_path / "cat" / "background.dup.day.png")
    Image.new("RGB", (8, 8), (8, 8, 8)).save(tmp_path / "shared" / "background.dup.day.png")
    cat = PictureLibrary(tmp_path, "cat")
    assert cat.background("cat", "day") is not None
    assert cat.background("shared", "day") is not None
    assert cat.background("dog", "day") is None  # another subject's folder is not read
    assert cat.background("dup", "day").getpixel((0, 0)) == (9, 9, 9)  # type: ignore[union-attr]
    nobody = PictureLibrary(tmp_path)
    assert nobody.background("cat", "day") is None and nobody.background("shared", "day")
    assert nobody.background("dup", "day").getpixel((0, 0)) == (8, 8, 8)  # type: ignore[union-attr]
    assert PictureLibrary(tmp_path, "dog").background("cat", "day") is None


def test_a_subject_name_cannot_point_out_of_the_library(tmp_path: Path) -> None:
    for bad in ("..", "../x", "a/b", "shared"):
        with pytest.raises(ValueError):
            PictureLibrary(tmp_path, bad)


@pytest.mark.parametrize(
    ("label", "folder"),
    [("con mèo", "cat"), ("tàu hỏa", "train"), ("con voi", "elephant"),
     ("chú công an", "police_officer"),
     ("xe hơi", "car"), ("máy bay", "airplane"), ("xe đạp", "bicycle"), ("thuyền", "boat"),
     ("con cá", "fish"), ("cô giáo", "teacher"), ("zzz unknown", None), ("", None)],
)
def test_the_label_of_a_drawing_names_its_library_folder(label: str, folder: str | None) -> None:
    assert subject_folder(label) == folder


def test_the_painter_is_asked_once_and_its_picture_is_saved_in_the_subject_folder(
    tmp_path: Path,
) -> None:
    clear_missing()
    painter = _Painter()
    studio = PictureStudio(painter, _Checker(), run_painter=lambda: painter,
                           library=PictureLibrary(tmp_path))
    first = studio.scene("d", _direction("yard", "a ball"), "day", subject="cat")
    assert first.background_source == "gemini" and painter.rounds == [["yard", "ball"]]
    assert (tmp_path / "cat" / "background.yard.day.png").is_file()
    assert (tmp_path / "cat" / "prop.ball.png").is_file()
    assert not (tmp_path / "dog").exists() and not (tmp_path / "shared").exists()
    again = PictureStudio(None, _Checker(), library=PictureLibrary(tmp_path)).scene(
        "d2", _direction("yard", "a ball"), "day", subject="cat")
    assert again.sources == (("background", "yard", "library"), ("prop", "ball", "library"))
    other = PictureStudio(None, _Checker(), library=PictureLibrary(tmp_path)).scene(
        "d3", _direction("yard", "a ball"), "day", subject="dog")
    assert other.background is None and other.props == ()  # the cat's pictures are not the dog's
    assert missing() == ("dog/background.yard", "dog/prop.ball")


def test_a_painter_that_fails_leaves_the_picture_reported_missing(tmp_path: Path) -> None:
    clear_missing()
    painter = _Painter(fails=True)
    studio = PictureStudio(painter, _Checker(), run_painter=lambda: painter,
                           library=PictureLibrary(tmp_path))
    scene = studio.scene("d", _direction("garden"), "day", subject="dog")
    assert scene.background is None
    assert missing() == ("dog/background.garden",)
    assert not any(tmp_path.rglob("*.png"))


def test_a_missing_picture_surfaces_in_the_needs_report_not_as_a_stand_in(
    tmp_path: Path,
) -> None:
    clear_missing()
    studio = PictureStudio(None, _Checker(), library=PictureLibrary(tmp_path))
    scene = studio.scene("d", _direction("yard", "flower"), "day", subject="cat")
    assert scene.background is None and scene.props == ()
    out = tmp_path / "NEEDS.txt"
    text = needs_report(out)
    assert "cat/background.yard" in text and "cat/prop.flower" in text
    assert out.read_text(encoding="utf-8") == text
    clear_missing()
    assert needs_report() == ""
