"""The elephant's skeleton read off its own silhouette (``auto_rig``) and the soft whole-picture
bend that poses it (``auto_quadruped``), on a synthetic side-view elephant."""

from __future__ import annotations

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.quadruped import auto_quadruped
from sketch2life.infrastructure.story_video.layers.families.quadruped.auto_rig import fit_quadruped

_GREY = (150, 150, 150, 255)
_INK = (40, 40, 40, 255)


def _elephant() -> Image.Image:
    """A side-view elephant facing left: body, head, four legs, a hanging trunk, a dark ear and
    a thin tail, drawn on a transparent picture 520 px wide."""

    picture = Image.new("RGBA", (560, 400), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((130, 70, 500, 270), fill=_GREY, outline=_INK, width=4)  # body
    draw.ellipse((40, 60, 200, 220), fill=_GREY, outline=_INK, width=4)  # head
    for left in (160, 230, 380, 440):  # legs
        draw.rectangle((left, 220, left + 46, 380), fill=_GREY, outline=_INK, width=3)
    draw.polygon([(50, 160), (90, 170), (70, 330), (42, 336)], fill=_GREY, outline=_INK)  # trunk
    draw.ellipse((150, 70, 250, 200), fill=(60, 60, 60, 255))  # the ear, dark
    draw.line([(498, 150), (520, 240), (528, 290)], fill=_INK, width=5)  # tail
    return picture


def test_fit_finds_four_legs_trunk_tail_ear_and_spine() -> None:
    joints = fit_quadruped(_elephant())

    assert joints is not None
    for name in ("leg0", "leg1", "leg2", "leg3", "trunk", "tail", "ear", "spine"):
        assert name in joints
    feet = [joints[f"leg{index}"][-1][0] for index in range(4)]
    assert feet == sorted(feet)
    drawn_at = (160, 230, 380, 440)
    assert all(abs(foot - (left + 23)) < 20 for foot, left in zip(feet, drawn_at, strict=True))
    trunk_tip = joints["trunk"][-1]
    assert trunk_tip[0] < 100 and trunk_tip[1] > 300  # the hanging trunk's end, low at the front
    assert joints["tail"][-1][0] > 500  # the tail's end, at the back


def test_fit_gives_none_for_a_blob_without_legs() -> None:
    picture = Image.new("RGBA", (300, 200), (0, 0, 0, 0))
    ImageDraw.Draw(picture).ellipse((20, 20, 280, 180), fill=_GREY)

    assert fit_quadruped(picture) is None


def _alpha(frame: Image.Image) -> np.ndarray:
    return np.asarray(frame.getchannel("A")) > 40


def test_walking_frames_differ_in_the_legs_and_keep_the_margin() -> None:
    picture = _elephant()
    rig = auto_quadruped.build(picture)
    assert rig is not None
    width, height = picture.size
    frames = [rig.frame(index / 10, index * 12.0) for index in range(12)]

    margin = rig.skin.margin
    assert margin >= 0.4 * height
    assert all(frame.size == (width + 2 * margin, height + 2 * margin) for frame in frames)
    legs = [_alpha(frame)[margin + 300:margin + 385, margin + 150:margin + 500]
            for frame in frames[6:]]
    assert any(np.mean(one != two) > 0.02 for one, two in zip(legs, legs[1:], strict=False))
    # The drawing is not cut: it stays about as large as it was.
    drawn = _alpha(picture).sum()
    assert all(abs(_alpha(frame).sum() - drawn) < 0.12 * drawn for frame in frames)


def test_a_lifted_trunk_rises_above_the_hanging_one() -> None:
    rig = auto_quadruped.build(_elephant())
    assert rig is not None
    rig.told = {}
    hanging = _alpha(rig.frame(1.0, 0.0))
    rig.told = {"trunk": 1.0}
    rig.frame(1.2, 0.0)
    eased_in = rig.frame(1.4, 0.0)  # the trunk is on its way up, never there in one frame
    lifted = _alpha(rig.frame(2.5, 0.0))
    margin = rig.skin.margin
    front = slice(0, margin + 120)  # the columns in front of the head

    def lowest(mask: np.ndarray) -> int:
        return int(np.nonzero(mask[:, front].any(1))[0].max())

    assert lowest(lifted) < lowest(hanging) - 40
    assert lowest(lifted) < lowest(_alpha(eased_in)) < lowest(hanging)


@pytest.mark.parametrize("seconds", [0.0, 0.7, 1.9])
def test_a_standing_rig_keeps_its_feet_on_the_floor(seconds: float) -> None:
    picture = _elephant()
    rig = auto_quadruped.build(picture)
    assert rig is not None
    frame = _alpha(rig.frame(seconds, 0.0))
    bottom = int(np.nonzero(frame.any(1))[0].max())

    assert abs(bottom - (rig.skin.margin + 380)) <= 3


def test_a_square_only_partly_inked_is_drawn_before_the_fuller_ones_of_its_pass() -> None:
    # Drawn last it would be seen: empty where it has no ink, it would cut a hole in a limb
    # that has stepped onto its place.
    rig = auto_quadruped.build(_elephant())
    assert rig is not None
    mesh = rig._mesh
    owned = np.bincount(mesh.pixel_quad[mesh.pixel_quad >= 0], minlength=len(mesh.centres))
    assert any(len(chosen) > 1 for chosen in rig._passes)
    for chosen in rig._passes:
        assert (np.diff(owned[mesh.quad[chosen]]) >= 0).all()
