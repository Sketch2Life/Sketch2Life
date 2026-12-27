"""A story that stays at one thing keeps its picture; what a word names is what its line ends on."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.person import auto_person, held
from sketch2life.infrastructure.story_video.layers.families.vehicle import vessel
from sketch2life.infrastructure.story_video.layers.families.walker import journey
from sketch2life.infrastructure.story_video.layers.scene import labels, route

_SAID = {
    1: "Đây là con mèo tên Mướp. Hôm nay, Mướp đi tìm quả bóng đỏ của mình.",
    2: "Ôi, lá rụng che mất bóng rồi. May quá, mèo có tai nhọn nên nghe rất rõ.",
    3: "Bỗng Mướp nghe tiếng sột soạt. Thế là Mướp đi thật khẽ tới đống lá.",
    4: "A, bóng đỏ đây rồi! Mèo vui vẻ kêu meo meo.",
    5: "Mèo sống trong nhà để được chăm sóc. Vì vậy, Mướp đưa bóng về nhà.",
}
_KNOWN = ("yard", "meadow", "garden_pond", "stream", "mountain_meadow", "living_room")


def test_scenes_at_one_pile_of_leaves_keep_one_picture() -> None:
    names = journey._varied(["yard", "yard", "yard", "yard", "living_room"], _KNOWN, "cat", _SAID)

    assert names[0] == "yard"
    assert names[1] != "yard"  # a repeat of the open place is still given a plate of its own
    assert names[1] == names[2] == names[3]  # the pile, the walk to it and the ball found in it
    assert names[4] == "living_room"


def test_scenes_that_share_no_thing_are_still_varied() -> None:
    said = {1: "Mèo ra sân.", 2: "Mèo ngắm bầu trời.", 3: "Mèo đi dạo."}

    names = journey._varied(["yard", "yard", "yard"], _KNOWN, "cat", said)

    assert len(set(names)) == 3


def test_the_words_alone_decide_what_is_the_same_spot() -> None:
    assert journey._same_spot(_SAID[2], _SAID[3])
    assert journey._same_spot(_SAID[3], _SAID[4])
    assert not journey._same_spot(_SAID[1], _SAID[2])
    assert not journey._same_spot(_SAID[4], _SAID[5])


def test_a_held_book_is_named_beside_the_body_not_on_the_head() -> None:
    across, down = labels.LESSON_WORD_SPOTS["sách"]

    assert across < 0.0  # ahead of the body, where the hand holds it out
    assert 0.3 < down < 0.6  # at hand height, never at the hair
    assert "sách" in labels._HELD_OUT


def test_the_doctor_listens_while_the_child_breathes_in() -> None:
    assert journey._ACTS["examine"].search("bạn hít vào thật sâu nhé")
    assert journey._ACTS["examine"].search("bác sĩ nghe tim bạn đập")


def test_the_tube_end_is_a_small_thing_gripped_at_its_piece() -> None:
    picture, grip = held.picture(held.TUBE_END, 400.0)

    assert picture.mode == "RGBA"
    assert picture.height == round(0.1 * 400)
    box = picture.getchannel("A").getbbox()
    assert box is not None
    assert 0 <= grip[0] < picture.width / 2  # the round piece, at the end that meets the chest
    assert 0 <= grip[1] < picture.height


def _boat() -> Image.Image:
    boat = Image.new("RGBA", (200, 160), (0, 0, 0, 0))
    draw = ImageDraw.Draw(boat)
    draw.rectangle((96, 10, 100, 110), fill=(90, 60, 30, 255))  # the mast
    draw.polygon([(100, 14), (100, 96), (150, 96)], fill=(240, 200, 60, 255))  # the sail
    draw.polygon([(10, 110), (190, 110), (160, 150), (40, 150)], fill=(120, 70, 40, 255))
    return boat


def test_the_rim_of_a_hull_is_below_its_sail() -> None:
    rim = vessel.hull_rim(_boat())

    assert rim is not None
    assert 108 <= rim <= 114  # the hull's own upper edge, not the sail's foot at 96


def test_an_empty_picture_has_no_rim() -> None:
    assert vessel.hull_rim(Image.new("RGBA", (40, 40), (0, 0, 0, 0))) is None


def test_the_rim_of_a_bare_hull_is_on_the_hull() -> None:
    bare = Image.new("RGBA", (200, 160), (0, 0, 0, 0))
    ImageDraw.Draw(bare).polygon(
        [(10, 110), (190, 110), (160, 150), (40, 150)], fill=(120, 70, 40, 255))

    rim = vessel.hull_rim(bare)

    assert rim is not None
    assert 110 <= rim <= 126  # in the upper part of the hull: people never stand in the air


def test_words_that_say_in_class_show_the_classroom_on_a_walk() -> None:
    said = {1: "Cô đi hái một bông hoa mang tới lớp.",
            2: "Khi lên lớp, cô cầm quyển sách để kể chuyện cho cả lớp."}
    where = {1: "The place garden_path.", 2: "The place garden_path."}

    places = journey.told_places(said, where, 2, known=("garden_path", "classroom"))

    assert places == ["garden_path", "classroom"]


def _rig() -> SimpleNamespace:
    """A leg whose upper pixels are shared with the body above it, as a coat's hem leaves them."""

    ys = np.array([100.0, 120.0, 140.0, 160.0, 180.0, 200.0], np.float32)
    share = np.array([0.0, 0.25, 0.4, 0.8, 1.0, 1.0], np.float32)
    bone = SimpleNamespace
    return SimpleNamespace(
        names=["torso", "thigh_a", "shin_a"],
        bones={"thigh_a": bone(a=(50.0, 100.0), b=(50.0, 150.0)),
               "shin_a": bone(a=(50.0, 150.0), b=(40.0, 200.0))},
        _weights=np.stack([1.0 - share, share * 0.5, share * 0.5]), _ys=ys,
    )


def test_a_standing_leg_moves_as_one_piece_from_its_top() -> None:
    rig = _rig()

    soft = auto_person.AutoPersonRig._leaning(rig, "a")
    firm = auto_person.AutoPersonRig._leaning(rig, "a", firm=True)

    along = (rig._ys - 100.0) / 100.0
    assert np.allclose(firm[2:], along[2:])  # from where it is mostly leg: a straight line
    assert soft[2] < 0.5 * along[2]  # by its share alone the trouser top stays behind: a bow
    assert firm[0] == 0.0 and firm[-1] == 1.0
    assert np.all(np.diff(firm) >= 0)


def _swimmer(water: float) -> SimpleNamespace:
    return SimpleNamespace(size=(1280, 720), _water_y=water, _subject=Image.new("RGBA", (300, 200)))


def test_a_swimmer_comes_down_beside_a_stone_on_the_bottom() -> None:
    stone = SimpleNamespace(corner=(40, 460), picture=Image.new("RGBA", (180, 120)))
    ink = (0, 0, 180, 120)

    level = route._beside_level(_swimmer(0.4), stone, ink)

    assert level > 0.4  # lower than the open water it swam in
    assert level * 720 + 100 <= 460 + 120  # its belly is never under the stone's foot


def test_a_swimmer_stays_level_beside_a_thing_in_the_open_water() -> None:
    weed = SimpleNamespace(corner=(40, 150), picture=Image.new("RGBA", (120, 200)))

    assert route._beside_level(_swimmer(0.5), weed, (0, 0, 120, 200)) == 0.5
