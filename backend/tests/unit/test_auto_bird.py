"""The chicken's skeleton read off its own silhouette and its soft-skinned walk."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.bird import auto_bird, auto_rig


def _chicken(facing: str = "left") -> Image.Image:
    """A crude fowl facing left: dense torso, neck, head with a yellow beak, sparse red tail
    feathers, crimson wing strokes, two thin legs with toes."""

    im = Image.new("RGBA", (500, 520), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    body = (235, 170, 100, 255)
    d.ellipse((120, 230, 360, 400), fill=body)  # torso
    d.polygon([(130, 250), (170, 250), (190, 140), (140, 140)], fill=body)  # neck
    d.ellipse((120, 90, 200, 160), fill=body)  # head
    d.polygon([(125, 115), (70, 125), (125, 135)], fill=(240, 200, 30, 255))  # beak
    d.ellipse((150, 70, 190, 95), fill=(200, 40, 60, 255))  # comb
    for k in range(6):  # sparse tail feathers
        d.line([(350, 260), (400 + 10 * k, 180 + 25 * k)], fill=(200, 40, 60, 255), width=3)
    for k in range(5):  # wing strokes across the torso
        d.line([(180 + 8 * k, 290), (300 + 4 * k, 330 + 6 * k)], fill=(200, 40, 60, 255), width=4)
    for x in (210, 270):  # legs and toes
        d.line([(x, 395), (x - 5, 480)], fill=(225, 110, 40, 255), width=8)
        d.line([(x - 5, 480), (x - 40, 500)], fill=(225, 110, 40, 255), width=6)
        d.line([(x - 5, 480), (x + 10, 500)], fill=(225, 110, 40, 255), width=6)
    return im if facing == "left" else im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)


def test_beak_gives_the_facing() -> None:
    assert auto_rig.facing_of(_chicken("left")) == "left"
    assert auto_rig.facing_of(_chicken("right")) == "right"


def test_fit_finds_two_legs_neck_tail_and_wing() -> None:
    joints = auto_rig.fit_bird(_chicken())
    assert joints is not None
    assert len(joints["legs"]) == 2
    for hip, _knee, _ankle, toe in joints["legs"]:
        assert hip[1] < toe[1]
    assert joints["neck"][2][1] < joints["neck"][0][1]  # the nape is above the neck's base
    assert joints["tail"][2][0] > joints["torso"][0][0]  # the tail goes behind the torso
    assert joints["wing"][1][0] > joints["wing"][0][0]


def test_no_skeleton_on_blank_or_beakless_picture() -> None:
    assert auto_rig.fit_bird(Image.new("RGBA", (200, 200), (0, 0, 0, 0))) is None
    ball = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    ImageDraw.Draw(ball).ellipse((50, 50, 250, 250), fill=(200, 100, 50, 255))
    assert auto_bird.build(ball) is None


def _lowest(frame: Image.Image) -> int:
    bbox = frame.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    assert bbox is not None
    return bbox[3]


def test_feet_stay_on_the_ground_while_walking() -> None:
    picture = _chicken()
    rig = auto_bird.build(picture)
    assert rig is not None
    sole = (picture.getchannel("A").getbbox() or (0, 0, 0, 0))[3] + rig.skin.margin
    low = []
    for i in range(40):
        t = i / 10
        frame = rig.frame(t, 60.0 * t, 1.0)
        assert frame.size == (picture.width + 2 * rig.skin.margin,
                              picture.height + 2 * rig.skin.margin)
        low.append(_lowest(frame))
    assert max(low) - sole <= 3  # never below the ground
    assert sole - max(low) <= 3  # one foot always stands on it (never flying)


def test_standing_foot_does_not_slide() -> None:
    rig = auto_bird.build(_chicken())
    assert rig is not None
    rig.frame(0.0, 0.0, 1.0)
    # walk to a stance moment of leg 0, then compare its foot's place against the ground
    cycle = rig._cycle
    xs = []
    for k in range(5):
        travel = 0.05 * cycle + k * 0.1 * cycle  # leg 0's phase: 0.05 .. 0.45, all in stance
        poses = rig._poses(0.0, travel, 1.0)
        foot = poses["f0"] @ np.array([*rig._legs[0].ankle, 1.0])
        xs.append(foot[0] - travel)  # the body goes left: a standing foot stays put in the world
    assert max(xs) - min(xs) < 1.0


def test_gestures_change_the_picture() -> None:
    rig = auto_bird.build(_chicken())
    assert rig is not None
    still = np.asarray(rig.frame(1.1, 0.0, 1.0))
    for gesture in ("peck", "call", "flap"):
        rig.told = {gesture: 1.0}
        moved = np.asarray(rig.frame(1.1, 0.0, 1.0))
        assert np.abs(moved.astype(int) - still.astype(int)).sum() > 0, gesture


def test_mirrored_bird_is_posed_mirrored() -> None:
    rig = auto_bird.build(_chicken("right"))
    assert rig is not None and rig.mirrored
    frame = rig.frame(0.5, 0.0, 1.0)
    assert frame.size[0] > 500
