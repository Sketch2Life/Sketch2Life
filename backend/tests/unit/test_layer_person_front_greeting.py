"""A person whose sheet draws it greeting from the front turns to us to greet: the figure is
found by its form, takes over from the front view at the same size, and its hand beats. A sheet
with no such figure leaves the person greeting on its side."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.picture_library import reading_as
from sketch2life.infrastructure.story_video.layers.families.person import greeting, poses
from sketch2life.infrastructure.story_video.layers.families.walker.journey import (
    WalkStory,
    _draw_turning,
)

_SKIN, _CLOTH, _SHOE = (240, 190, 160, 255), (40, 140, 60, 255), (20, 20, 20, 255)


def _person(*, raised: bool = False, side: bool = False, scale: float = 1.0) -> Image.Image:
    """A drawn person from the front (or its side), one hand up when ``raised``."""

    picture = Image.new("RGBA", (420, 620))
    pen = ImageDraw.Draw(picture)
    if side:
        pen.ellipse((150, 30, 250, 170), fill=_SKIN)
        pen.rectangle((90, 40, 250, 70), fill=_CLOTH)  # the peak of a cap, out ahead
        pen.rectangle((170, 170, 230, 420), fill=_CLOTH)
        pen.rectangle((180, 420, 220, 580), fill=_CLOTH)
        pen.rectangle((160, 580, 225, 600), fill=_SHOE)
        if raised:
            pen.polygon([(170, 190), (170, 230), (80, 120), (105, 100)], fill=_CLOTH)
    else:
        pen.ellipse((140, 30, 280, 170), fill=_SKIN)
        pen.rectangle((160, 170, 260, 420), fill=_CLOTH)
        pen.rectangle((165, 420, 200, 580), fill=_CLOTH)
        pen.rectangle((220, 420, 255, 580), fill=_CLOTH)
        pen.rectangle((155, 580, 205, 600), fill=_SHOE)
        pen.rectangle((215, 580, 265, 600), fill=_SHOE)
        pen.rectangle((130, 175, 158, 390), fill=_CLOTH)  # an arm hanging at each side
        if raised:
            pen.polygon([(262, 180), (262, 225), (385, 95), (360, 70)], fill=_CLOTH)
            pen.ellipse((355, 55, 395, 95), fill=_SKIN)
        else:
            pen.rectangle((262, 175, 290, 390), fill=_CLOTH)
    drawn = picture.crop(picture.getbbox())
    return drawn.resize((round(drawn.width * scale), round(drawn.height * scale)))


def _feet(picture: Image.Image) -> float:
    solid = np.asarray(picture.getchannel("A")) > 96
    columns = np.flatnonzero(solid[-8:].any(axis=0))
    return (float(columns[0]) + float(columns[-1])) / 2


def test_the_front_figure_with_a_hand_up_takes_over_at_the_size_of_the_front_view() -> None:
    front = _person()

    waving = greeting.fitted(_person(raised=True, scale=1.3), front, _person(side=True))

    assert waving is not None
    assert abs(waving.height - front.height) <= 2  # its body, not its picture, sets the size
    assert abs(_feet(waving) - waving.width / 2) <= 1.5  # it stands where the view stands
    assert waving.width > front.width  # with the arm held out beside it


def test_a_figure_waving_on_its_side_or_with_no_hand_up_is_not_taken() -> None:
    front, side = _person(), _person(side=True)

    assert greeting.fitted(_person(side=True, raised=True), front, side) is None
    assert greeting.fitted(_person(), front, side) is None


def test_the_hand_beats_and_the_body_stays() -> None:
    waving = greeting.fitted(_person(raised=True), _person(), _person(side=True))
    assert waving is not None
    pose = greeting.pose(waving)
    assert pose is not None and pose.arm is not None
    assert pose.hand[1] < 0.3 * waving.height  # the hand is the end of the arm, up by the head

    beat = 1 / poses._BEATS  # the hand is furthest to each side a quarter into and out of it
    one = poses.waving({"wave": pose}, 0.25 * beat, 1.0)
    other = poses.waving({"wave": pose}, 0.75 * beat, 1.0)

    assert abs(one.hand[0] - other.hand[0]) > 4
    low = slice(round(0.5 * waving.height), None)  # below the arm nothing moves
    assert np.array_equal(np.asarray(one.picture)[low], np.asarray(other.picture)[low])


class _Views:
    """Says which view it is asked to draw."""

    def __init__(self, *views: str) -> None:
        self.views, self.drawn = views, [""]

    def has_view(self, name: str) -> bool:
        return name == "side" or name in self.views

    def draw(self, layer: Image.Image, x: float, ground: float, *, view: str = "side",
             **_drawn: Any) -> None:
        self.drawn.append(view)
        shade = {"side": 50, "three_quarter_front": 100, "front": 150, "front_wave": 250}[view]
        layer.paste((shade, 0, 0, 255), (round(x) - 20, 40, round(x) + 20, 160))


def _shown(walker: _Views, turn: float, greets: float) -> int:
    layer = Image.new("RGBA", (200, 200))
    _draw_turning(walker, layer, 100, 160, turn, greeting=greets)
    pixel = layer.getpixel((100, 100))
    assert isinstance(pixel, tuple)
    assert pixel[3] == 255  # never seen through
    return int(pixel[0])


def test_turned_to_us_the_greeting_figure_takes_over_from_the_front_view() -> None:
    walker = _Views("three_quarter_front", "front", "front_wave")

    assert _shown(walker, 0.0, 0.0) == 50
    assert _shown(walker, 1.0, 0.0) == 150
    # One figure or the other, never both seen through each other.
    assert _shown(walker, 1.0, 0.4) == 150
    assert _shown(walker, 1.0, 0.6) == 250
    assert _shown(walker, 1.0, 1.0) == 250


def test_without_a_greeting_figure_the_front_view_stays() -> None:
    walker = _Views("three_quarter_front", "front")

    assert _shown(walker, 1.0, 1.0) == 150
    assert "front_wave" not in walker.drawn


def _scene(said: str, **given: Any) -> Any:
    scene = SimpleNamespace(
        said=said, ducking=False, name="street", setting=None, _carried_in=lambda: None,
        _closing=lambda: False, _acts_from=lambda heard: None,
    )
    scene.__dict__.update(given)
    return scene


def _greets(scene: Any, walker: _Views, share: float, **acts: float) -> Any:
    with reading_as("doctor"):
        return WalkStory._greets_in_front(scene, walker, acts, 0.0, share, 6000.0, None)


def test_a_profession_turns_first_greets_and_turns_back_after_the_words() -> None:
    walker = _Views("three_quarter_front", "front", "front_wave")
    scene = _scene("Bác sĩ đi tới. Bác sĩ vẫy tay chào. Rồi bác sĩ đi tiếp.")

    assert _greets(scene, walker, 0.2) == (0.0, 0.0)
    turned, raised = _greets(scene, walker, 1 / 3 + 0.05)
    assert turned > 0.5 and raised == 0.0  # the hand waits until it faces us
    assert _greets(scene, walker, 0.6) == (1.0, 1.0)
    turned, raised = _greets(scene, walker, 2 / 3 + 0.04 + 0.07)
    assert raised == 0.0 and turned > 0.5  # the hand is down before it turns back
    assert _greets(scene, walker, 0.95) == (0.0, 0.0)


def test_the_last_scene_waves_goodbye_from_the_front_to_its_end() -> None:
    walker = _Views("front", "front_wave")
    scene = _scene("Bác sĩ về nhà. Trời đã tối.", _closing=lambda: True,
                   _acts_from=lambda heard: 0.5)

    assert _greets(scene, walker, 0.4) == (0.0, 0.0)
    assert _greets(scene, walker, 1.0) == (1.0, 1.0)


def test_it_greets_on_its_side_as_before_when_it_cannot_from_the_front() -> None:
    waves = "Bác sĩ vẫy tay chào."
    whole = _Views("three_quarter_front", "front", "front_wave")

    assert _greets(_scene(waves), _Views("three_quarter_front", "front"), 0.5) is None
    assert _greets(_scene(waves, ducking=True), whole, 0.5) is None  # a hand up to the traffic
    assert _greets(_scene(waves, _carried_in=lambda: "has_book"), whole, 0.5) is None
    assert _greets(_scene(waves), whole, 0.5, examine=1.0) == (0.0, 0.0)  # its hands are busy
