"""A person drawn from the side: the arm that hangs on the body is found by its hand, the neck
is found under long hair, and the way it looks is read from the figure's own head."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.person import auto_person
from sketch2life.infrastructure.story_video.layers.families.person.auto_rig import (
    drawn_hand,
    fit_person,
)
from sketch2life.infrastructure.story_video.layers.families.person.profile import own_profile

_SKIN = (236, 190, 160, 255)
_COAT = (60, 100, 200, 255)
_HAND = (100, 330, 122, 360)  # the hand of the arm that hangs on the body, at the hip


def _side_figure(
    *, hand: bool = True, pale_tail: bool = False, dots: bool = False, long_hair: bool = False,
    front: bool = False,
) -> Image.Image:
    """A person seen from the side, looking left: a face before brown hair, a coat, two legs
    with their shoes pointing left. ``front``: the same body with a face seen from the front."""

    image = Image.new("RGBA", (240, 600), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((70, 10, 170, 130), fill=_SKIN)  # head
    if front:
        draw.pieslice((70, 10, 170, 130), 180, 360, fill=(110, 60, 30, 255))  # a cap of hair
        draw.ellipse((96, 76, 104, 84), fill=(20, 20, 20, 255))
        draw.ellipse((136, 76, 144, 84), fill=(20, 20, 20, 255))
    else:
        draw.ellipse((140, 14, 186, 120), fill=(110, 60, 30, 255))  # hair, behind the face
        draw.ellipse((90, 60, 98, 68), fill=(20, 20, 20, 255))  # its one eye
    draw.rectangle((110, 130, 130, 160), fill=_SKIN)  # neck
    draw.rectangle((85, 160, 155, 370), fill=_COAT)
    if long_hair:  # black, down the back to the waist and round the neck
        draw.rectangle((125, 60, 185, 300), fill=(20, 20, 20, 255))
        draw.rectangle((110, 130, 124, 160), fill=_SKIN)
    dark = (70, 70, 80, 255)
    draw.rectangle((95, 370, 115, 580), fill=dark)  # legs
    draw.rectangle((128, 370, 148, 580), fill=dark)
    draw.rectangle((80, 580, 115, 595), fill=dark)  # shoes, pointing left
    draw.rectangle((121, 580, 148, 595), fill=dark)
    if hand:
        draw.ellipse(_HAND, fill=_SKIN)
    if pale_tail:  # the light tail of a coat, where a hand would be
        draw.ellipse(_HAND, fill=(240, 238, 232, 255))
    if dots:  # thin crayon: stray dots of the skin's colour on the clothes
        for y in range(300, 345, 3):
            for x in range(95, 140, 3):
                image.putpixel((x, y), _SKIN)
    return image


def _skin_count(frame: np.ndarray, rows: slice) -> int:
    part = frame[rows].astype(int)
    near = np.abs(part[..., :3] - np.array(_SKIN[:3])).sum(-1) < 60
    return int((near & (part[..., 3] > 128)).sum())


def test_an_arm_drawn_on_the_body_is_found_by_its_hand() -> None:
    figure = _side_figure()
    joints = fit_person(figure)
    assert joints is not None
    hand = joints["hand"]
    assert _HAND[0] <= hand[0] <= _HAND[2] and _HAND[1] <= hand[1] <= _HAND[3]
    assert joints["wrist_a"] == hand and joints["wrist_b"] == hand
    assert joints["facing"][0] < 0
    assert joints["shoulder_a"][0] > hand[0]  # the shoulder is behind a hand that hangs
    dots = drawn_hand(figure)
    assert dots is not None and dots[345, 111]
    assert 300 < int(dots.sum()) < 1200  # the hand and its outline, not the coat round it


def test_a_pale_coat_is_not_taken_for_a_hand() -> None:
    figure = _side_figure(hand=False, pale_tail=True)
    joints = fit_person(figure)
    assert joints is not None and "hand" not in joints
    assert drawn_hand(figure) is None


def test_stray_skin_dots_on_the_clothes_are_no_hand() -> None:
    figure = _side_figure(hand=False, dots=True)
    joints = fit_person(figure)
    assert joints is not None and "hand" not in joints
    assert drawn_hand(figure) is None


def test_the_lifted_arm_takes_its_hand_and_leaves_none_at_the_hip() -> None:
    rig = auto_person.build(_side_figure())
    assert rig is not None
    margin = rig.skin.margin
    hip = slice(margin + 300, margin + 400)
    up = slice(0, margin + 200)
    rest = np.asarray(rig.frame(0.4, 0.0))
    rig.told = {"wave": 1.0}
    waving = np.asarray(rig.frame(0.4, 0.0))
    assert _skin_count(rest, hip) > 300  # the hand hangs at the hip
    assert _skin_count(waving, hip) < 0.1 * _skin_count(rest, hip)  # none is left there
    assert _skin_count(waving, up) > _skin_count(rest, up) + 150  # it is up with the arm


def test_a_hand_lifted_by_an_arm_drawn_on_the_body_stays_clear_of_the_face() -> None:
    rig = auto_person.build(_side_figure())
    assert rig is not None
    margin = rig.skin.margin
    face_front, chin = 70, 130  # the head of the figure, which looks left
    lowest = 0.0
    for told in ({"wave": 1.0}, {"hold": 1.0}, {"call": 1.0}):
        rig.told = told
        for step in range(8):  # through the beat of a wave
            rig.frame(0.4 + 0.08 * step, 0.0)
            x, y = rig.hand[0] - margin, rig.hand[1] - margin
            assert x < face_front - 20, (told, step, x, y)  # out before the face, not on it
            assert y < 200  # and lifted: over the chest
            lowest = max(lowest, y)
    rig.told = {"has_flower": 1.0}
    rig.frame(0.4, 0.0)
    x, y = rig.hand[0] - margin, rig.hand[1] - margin
    assert x < face_front and chin + 20 < y < 330  # what it holds is out before the chest
    rig.told = {"examine": 1.0}
    rig.frame(0.4, 0.0)
    x, y = rig.hand[0] - margin, rig.hand[1] - margin
    # Out to a child, who is little more than half as tall: well under where a hand waves.
    assert x < face_front and y > lowest + 90


def test_a_hand_that_stirs_holds_a_ladle_under_it() -> None:
    def steel(frame: np.ndarray) -> np.ndarray:
        part = frame.astype(int)
        grey = (np.abs(part[..., 0] - part[..., 2]) < 30) & (part[..., 0] > 130)
        return grey & (part[..., 0] < 215) & (part[..., 3] > 128)

    rig = auto_person.build(_side_figure())
    assert rig is not None
    margin = rig.skin.margin
    rig.told = {}
    rest = steel(np.asarray(rig.frame(0.4, 0.0)))
    rig.told = {"stir": 1.0}
    stirring = steel(np.asarray(rig.frame(0.4, 0.0)))
    x, y = rig.hand
    added = stirring & ~rest
    assert added.sum() > 150  # the handle and the bowl
    rows, columns = np.nonzero(added)
    assert rows.mean() > y  # it hangs from the fist ...
    assert columns.mean() < x  # ... its bowl ahead of the hand of one that looks left
    assert margin >= 0


def test_an_arm_drawn_on_the_body_does_not_swing_through_it_on_a_walk() -> None:
    rig = auto_person.build(_side_figure())
    assert rig is not None
    margin = rig.skin.margin
    hip = slice(margin + 280, margin + 420)
    whole = _skin_count(np.asarray(rig.frame(0.0, 0.0)), hip)
    for step in range(1, 9):  # a swinging sleeve would slide over the hand drawn on the coat
        walking = np.asarray(rig.frame(0.1 * step, 40.0 * step))
        assert _skin_count(walking, hip) > 0.97 * whole


def test_long_black_hair_does_not_drop_the_neck_to_the_waist() -> None:
    joints = fit_person(_side_figure(long_hair=True))
    assert joints is not None
    assert joints["neck"][1] < 200
    assert joints["shoulder_a"][1] < 240


def test_the_way_a_person_looks_is_read_from_its_own_head() -> None:
    figure = _side_figure()
    assert own_profile(figure) == "left"
    assert own_profile(figure.transpose(Image.Transpose.FLIP_LEFT_RIGHT)) == "right"


def test_a_person_seen_from_the_front_looks_neither_way_by_its_own_head() -> None:
    assert own_profile(_side_figure(front=True)) is None
    assert own_profile(Image.new("RGBA", (200, 200), (0, 0, 0, 0))) is None
