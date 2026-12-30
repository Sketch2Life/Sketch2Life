"""The doctor's listening tube is found by its form, whoever drew the coat it hangs on."""

from __future__ import annotations

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.person import listening, poses

_COAT = (245, 245, 240, 255)


def _figure(tube: bool, *, hand: str = "", at: int = 100) -> poses.Pose:
    picture = Image.new("RGBA", (200, 400), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((70, 10, 130, 90), fill=(240, 200, 170, 255))
    draw.rectangle((60, 90, 140, 320), fill=_COAT)
    draw.rectangle((70, 320, 130, 398), fill=(60, 80, 140, 255))
    if tube:
        draw.line((at - 25, 130, at, 160, at, 240), fill=(30, 30, 35, 255), width=4)
        draw.line((at + 25, 130, at, 160), fill=(30, 30, 35, 255), width=4)
    arm = np.zeros((400, 200), bool)
    arm[170:190, 10:60] = True
    draw.rectangle((10, 170, 60, 190), fill=(240, 200, 170, 255))
    if hand:
        draw.ellipse((10, 170, 30, 190), fill=hand)
    return poses.Pose(picture, 70.0, (18.0, 180.0), arm)


@pytest.mark.parametrize("at", [90, 112])
def test_a_tube_that_hangs_is_taken_up_and_the_coat_closes(at: int) -> None:
    found = listening.taken_up(_figure(True, at=at))
    assert found is not None
    pose, (x, y) = found
    assert abs(x - at) < 6 and 130 < y < 200
    gone = np.asarray(pose.picture)[205:240, at - 6:at + 7]
    assert (gone[..., :3] > 200).all() and (gone[..., 3] == 255).all()


def test_a_coat_with_no_tube_is_left_as_drawn() -> None:
    assert listening.taken_up(_figure(False)) is None


def test_dark_trousers_are_no_tube() -> None:
    pose = _figure(False)
    ImageDraw.Draw(pose.picture).rectangle((62, 180, 138, 300), fill=(25, 25, 30, 255))
    assert listening.taken_up(pose) is None


def test_a_dark_thing_in_the_hand_is_seen_and_an_empty_hand_is_not() -> None:
    assert listening.in_hand(_figure(True, hand="#202024"))
    assert not listening.in_hand(_figure(True))


def test_only_an_arm_held_out_before_the_body_has_a_place_to_come_down_to() -> None:
    ahead = np.zeros((400, 200), bool)
    ahead[170:190, 10:60] = True
    hanging = np.zeros((400, 200), bool)
    hanging[150:260, 60:75] = True
    assert poses._held_out(ahead, 70.0, 400)
    assert not poses._held_out(hanging, 70.0, 400)
    assert not poses._held_out(np.zeros((400, 200), bool), 70.0, 400)
