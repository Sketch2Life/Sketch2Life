"""A standing side view moved by its joints, and the straight walk used without them."""

import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.bones import Rig


def _animal() -> Image.Image:
    picture = Image.new("RGBA", (200, 160))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((30, 30, 170, 90), fill="brown")
    draw.ellipse((56, 52, 64, 60), fill="black")  # the eye
    for left in (50, 140):
        draw.rectangle((left, 80, left + 12, 155), fill="black")
    return picture


def _joints(hem: list[int] | None = None) -> dict:
    return {
        "legs": [
            {"hip": [at, 530], "hem": hem, "foot": [at, 960], "width": 60} for at in (280, 730)
        ],
        "tail": None,
        "eyes": [{"centre": [300, 350], "radius": 20}],
    }


def test_the_legs_step_and_the_eyes_shut_once_on_the_spot():
    rig = Rig(_animal(), _joints())

    walk, idle = rig.walk(), rig.idle()

    assert len(walk) == 8 and len({frame.tobytes() for frame in walk}) > 1
    assert len(idle) == 32 and idle[22].tobytes() != idle[0].tobytes()


def test_legs_under_clothing_are_left_to_the_straight_walk():
    assert Rig(_animal(), _joints(hem=[500, 600])).walk() == []


def test_joints_that_miss_the_drawing_are_refused():
    joints = _joints()
    joints["legs"][0]["hip"] = joints["legs"][0]["foot"] = [10, 10]
    with pytest.raises(ValueError):
        Rig(_animal(), joints)
