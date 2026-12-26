"""A thing the words hide under another comes out of it where it is found, and a thing the
subject carries home goes along with it: read from the words, for any approved prop."""

from __future__ import annotations

from types import SimpleNamespace

from PIL import Image, ImageDraw

from sketch2life.domain.layer_stage import SceneWords
from sketch2life.infrastructure.story_video.layers.core.setting import Placed
from sketch2life.infrastructure.story_video.layers.scene.carrying import (
    carried,
    goes_home_with,
    hidden_under,
    revealed_in,
)
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer


def _renderer(mirrored: bool) -> LayerRenderer:
    """A renderer with only what picking up needs: a four-legged carrier (it carries at its
    mouth) and a setting that faces one way."""

    renderer = object.__new__(LayerRenderer)
    renderer._family = "legs"
    renderer._held = {}
    renderer._taken = set()
    renderer._setting = SimpleNamespace(mirrored=mirrored)  # type: ignore[assignment]
    return renderer


def _walker() -> Image.Image:
    """A pose layer 200 px wide and 100 px tall, its body solid."""

    layer = Image.new("RGBA", (220, 120))
    ImageDraw.Draw(layer).rectangle((10, 10, 209, 109), fill=(200, 120, 60, 255))
    return layer


def _ball(size: int = 80) -> Placed:
    picture = Image.new("RGBA", (size, size))
    ImageDraw.Draw(picture).ellipse((0, 0, size - 1, size - 1), fill=(220, 30, 30, 255))
    return Placed("ball", picture, (500, 300), picked=True)


def test_a_thing_to_be_picked_up_lies_at_the_size_it_is_carried_at() -> None:
    renderer = _renderer(mirrored=False)
    ball = _ball()
    lying = renderer._lying_as_held(ball, _walker())
    held = renderer._held_of(ball, _walker())
    assert lying.picture.size == held.size
    assert held.height == 25  # a quarter of the subject's height
    # Its foot and middle stay where they were.
    assert lying.corner[1] + lying.picture.height == ball.corner[1] + ball.picture.height
    assert abs((lying.corner[0] + held.width / 2) - (ball.corner[0] + 40)) <= 1


def test_it_is_taken_once_the_mouth_reaches_its_middle_and_not_before() -> None:
    renderer = _renderer(mirrored=False)
    ball, layer = _ball(), _walker()
    # The mouth is the right edge of the body: x 209 of the layer.
    assert not renderer._picked_up(ball, 540.0, layer, (300, 200))
    assert "ball" not in renderer._taken
    assert renderer._picked_up(ball, 540.0, layer, (340, 200))
    assert "ball" in renderer._taken
    facing_left = _renderer(mirrored=True)
    assert facing_left._picked_up(ball, 540.0, layer, (530, 200))  # its front is the left edge
    assert not facing_left._picked_up(ball, 540.0, layer, (540, 200))


def _words(*lines: str) -> list[SceneWords]:
    return [SceneWords(index, line) for index, line in enumerate(lines, start=1)]


def test_what_is_said_before_the_covering_verb_covers_what_is_said_after_it() -> None:
    told = _words("Lá rụng che mất bóng.")
    assert hidden_under(told, "ball") == (1, "fallen_leaves")
    assert hidden_under(told, "fallen_leaves") is None


def test_a_passive_sentence_turns_them_round() -> None:
    assert hidden_under(_words("Cuộn len bị bụi hoa che mất."), "yarn_ball") == (1, "flower_bush")


def test_it_is_found_in_the_first_later_scene_that_names_it() -> None:
    told = _words(
        "Mướp đi tìm quả bóng đỏ.", "Lá rụng che mất bóng.", "Mướp đi tới đống lá.",
        "Bóng đỏ đây rồi!", "Mướp đưa bóng về nhà.",
    )
    assert revealed_in(told, "ball") == (4, "fallen_leaves")
    assert revealed_in(told, "fallen_leaves") is None


def test_a_story_that_hides_nothing_reveals_nothing() -> None:
    told = _words("Bóng lăn đâu mất rồi. Vàng nhìn quanh bụi hoa.", "Thấy bóng rồi! Vàng vẫy đuôi.")
    assert revealed_in(told, "ball") is None


def test_a_thing_taken_home_is_carried_and_one_only_seen_is_not() -> None:
    assert carried("Mướp đưa bóng về nhà.", ["ball"]) == "ball"
    assert goes_home_with("Mướp đưa bóng về nhà.")
    assert carried("Mướp mang cuộn len về.", ["yarn_ball"]) == "yarn_ball"
    assert carried("Thấy bóng rồi! Vàng vẫy đuôi.", ["ball"]) is None
    assert carried("Mướp về nhà với bóng.", ["ball"]) is None  # no carrying verb before "về"
