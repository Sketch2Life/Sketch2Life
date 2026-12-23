"""Things the words of a scene put into it though its script lists none (a cook's basket), and
the words that start a ride."""

from __future__ import annotations

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.painted import (
    PaintedProp,
    ScenePictures,
    told_things,
)
from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary
from sketch2life.infrastructure.story_video.layers.scene.verbs import TRAVEL_VERBS

_PICKS = "Nhìn kìa, đầu bếp đang chọn rau tươi bỏ vào giỏ."


class _Library:
    """A library that has (or lacks) a picture of a basket."""

    def __init__(self, has: bool) -> None:
        self.has, self.missing = has, []

    def prop(self, code: str) -> Image.Image | None:
        return Image.new("RGBA", (40, 30), (150, 100, 60, 255)) if self.has else None

    def note_missing(self, tag: str) -> None:
        self.missing.append(tag)


def _names(scenes: list[ScenePictures]) -> list[tuple[str, ...]]:
    return [tuple(prop.name for prop in scene.props) for scene in scenes]


def test_a_basket_told_at_the_market_is_put_into_that_scene_only() -> None:
    scenes = [ScenePictures(place="kitchen"), ScenePictures(place="village_market")]
    told = told_things(scenes, ["Đây là đầu bếp.", _PICKS], _Library(True))  # type: ignore[arg-type]
    assert _names(told) == [(), ("basket",)]


def test_a_basket_is_not_put_where_the_words_tell_of_none_or_the_place_is_another() -> None:
    scenes = [ScenePictures(place="village_market"), ScenePictures(place="street")]
    told = told_things(scenes, ["Đầu bếp đi chợ.", _PICKS], _Library(True))  # type: ignore[arg-type]
    assert _names(told) == [(), ()]


def test_a_basket_the_script_lists_is_not_shown_twice() -> None:
    own = PaintedProp("basket", "right", "small", Image.new("RGBA", (8, 8)))
    scenes = [ScenePictures(place="village_market", props=(own,))]
    told = told_things(scenes, [_PICKS], _Library(True))  # type: ignore[arg-type]
    assert told[0].props == (own,)


def test_a_basket_the_library_lacks_is_reported_and_never_drawn() -> None:
    library = _Library(False)
    told = told_things([ScenePictures(place="village_market")], [_PICKS], library)  # type: ignore[arg-type]
    assert _names(told) == [()] and library.missing == ["prop.basket"]


def test_the_cook_library_holds_a_basket_cut_from_its_paper() -> None:
    picture = PictureLibrary().for_subject("chef").prop("basket")
    assert picture is not None and picture.mode == "RGBA"
    alpha = picture.getchannel("A")
    assert alpha.getpixel((0, 0)) == 0 and alpha.getbbox() is not None


def test_pedalling_words_start_a_ride() -> None:
    assert TRAVEL_VERBS["đạp xe"] == "walk" and TRAVEL_VERBS["đạp bàn đạp"] == "walk"


def test_a_pot_stands_in_the_kitchen_scene_whose_words_stir() -> None:
    scenes = [ScenePictures(place="kitchen"), ScenePictures(place="kitchen"),
              ScenePictures(place="village_market")]
    said = ["Đầu bếp muốn nấu một nồi canh.", "Nào, mình cùng khuấy canh nhé.", "Mình khuấy nhé."]
    told = told_things(scenes, said, _Library(True))  # type: ignore[arg-type]
    assert _names(told) == [(), ("cooking_pot",), ()]


def test_the_library_has_the_cooks_pot_and_basket() -> None:
    library = PictureLibrary(subject="chef")
    for code in ("cooking_pot", "basket"):
        picture = library.prop(code)
        assert picture is not None and picture.getchannel("A").getextrema() == (0, 255)
