"""The chicken's skeleton read off its own silhouette and its soft-skinned walk."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from PIL import Image, ImageDraw
from test_layer_two_legged_bird import SIZE, _renderer

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.families.bird import auto_bird, auto_rig
from sketch2life.infrastructure.story_video.layers.scene import posing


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
        rig._turns = travel / cycle  # the steps are counted by the way gone, as frame() does
        poses = rig._poses(0.0, travel, 1.0)
        foot = poses["f0"] @ np.array([*rig._legs[0].ankle, 1.0])
        xs.append(foot[0] - travel)  # the body goes left: a standing foot stays put in the world
    assert max(xs) - min(xs) < 1.0


def test_a_bird_that_goes_over_the_ground_steps_also_where_the_scene_calms_it() -> None:
    def walked(calm: float) -> list[bytes]:
        rig = auto_bird.build(_chicken())
        assert rig is not None
        return [rig.frame(i / 12, 60.0 * i / 12, calm).tobytes() for i in range(24)]

    # The scene's own motion is wholly eased out at a cut: the bird that still goes there steps
    # as it does anywhere, it is not slid along on legs that stand.
    stepping = walked(0.0)
    assert stepping == walked(1.0)
    assert len(set(stepping)) > 12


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


_BROWN = (176, 92, 50, 255)


def _patch_winged() -> Image.Image:
    """The same fowl with its wing drawn as one brown oval instead of crimson strokes."""

    im = _chicken()
    d = ImageDraw.Draw(im)
    d.ellipse((165, 270, 330, 365), fill=(235, 170, 100, 255))
    d.ellipse((195, 285, 305, 350), fill=_BROWN)
    return im


def _brown(frame: Image.Image) -> np.ndarray:
    pixels = np.asarray(frame).astype(int)
    away = np.abs(pixels[..., :3] - np.array(_BROWN[:3])).max(axis=2)
    return (away < 12) & (pixels[..., 3] > 200)


def _beak(rig: auto_bird.AutoBirdRig, told: dict[str, float], walk: float = 0.0) -> np.ndarray:
    rig.told = told
    return rig._poses(0.0, 0.0, walk)["head"] @ np.array([*rig._beak_tip, 1.0])


@pytest.mark.parametrize("draw", [_chicken, _patch_winged])
def test_a_peck_brings_the_beak_to_the_ground_with_both_feet_planted(draw) -> None:
    rig = auto_bird.build(draw())
    assert rig is not None
    beak = _beak(rig, {"peck": 1.0, "strike": 1.0})
    assert rig._floor - 0.12 * rig._span <= beak[1] <= rig._floor + 1
    poses = rig._poses(0.0, 0.0, 0.0)
    for side, leg in enumerate(rig._legs):
        foot = poses[f"f{side}"] @ np.array([*leg.ankle, 1.0])
        assert np.abs(foot[:2] - leg.ankle).max() < 1.0


def test_the_head_stays_low_between_pecks_and_up_while_walking() -> None:
    rig = auto_bird.build(_chicken())
    assert rig is not None
    upright = _beak(rig, {})[1]
    between = _beak(rig, {"peck": 1.0, "strike": 0.0})[1]
    struck = _beak(rig, {"peck": 1.0, "strike": 1.0})[1]
    bowed = _beak(rig, {"look_down": 1.0})[1]
    assert upright < bowed < struck and upright < between < struck
    assert _beak(rig, {"peck": 1.0, "strike": 1.0}, walk=1.0)[1] < bowed


def test_looking_up_raises_the_beak() -> None:
    rig = auto_bird.build(_chicken())
    assert rig is not None
    assert _beak(rig, {"look_up": 1.0})[1] < _beak(rig, {})[1] - 5


def test_a_wing_drawn_as_one_patch_beats_and_leaves_no_second_wing() -> None:
    picture = _patch_winged()
    joints = auto_rig.fit_bird(picture)
    assert joints is not None and joints["wing_shape"] is not None
    rig = auto_bird.build(picture)
    assert rig is not None
    folded = _brown(rig.frame(1.0, 0.0, 1.0))
    rig.told = {"flap": 1.0}
    tops, resting = [], []
    low = np.nonzero(folded.any(axis=1))[0].max() - 8  # rows only the folded wing reaches
    for i in range(12):
        beating = _brown(rig.frame(1.0 + i / 24, 0.0, 1.0))
        tops.append(np.nonzero(beating.any(axis=1))[0].min())
        resting.append(int(beating[low:].sum()))
    assert min(tops) < np.nonzero(folded.any(axis=1))[0].min() - 15  # it rises over the back
    assert min(resting) < 0.2 * int(folded[low:].sum())  # and none stays where it was folded


def test_crimson_strokes_are_not_taken_for_a_patch() -> None:
    joints = auto_rig.fit_bird(_chicken())
    assert joints is not None and joints["wing_shape"] is None


@pytest.mark.parametrize("skeleton", [True, False])
def test_a_bird_posed_by_its_skeleton_is_told_nothing_a_second_time(
    monkeypatch, skeleton: bool,
) -> None:
    renderer = _renderer("toes", "left", family="legs")
    told = ((500, 3_500, "peck"),)
    setting = replace(
        setting_for(Stage("farm", action="stay"), 1, SIZE, key="told", facing="left"),
        gestures=told,
    )
    scene, _frames = renderer._ready(LayerScene(4_000, "travel", "none", ()), setting)
    seen = []

    def bird_posed(_self, layer, setting, *_args, **_kwargs):
        seen.append(setting.gestures)
        return layer

    monkeypatch.setattr(type(renderer), "_bird_posed", bird_posed)
    monkeypatch.setattr(posing.rig_motion, "poses_bird", lambda _renderer: skeleton)
    renderer._pose(scene, 2_000.0, 1)
    assert seen == [() if skeleton else told]


def test_scratching_moves_one_foot_after_the_other_and_keeps_the_other_planted() -> None:
    rig = auto_bird.build(_chicken())
    assert rig is not None
    rig.told = {"scratch": 1.0}
    moved = [0.0, 0.0]
    for step in range(60):
        poses = rig._poses(step * 0.05, 0.0, 0.0)
        away = [float(np.abs((poses[f"f{i}"] @ np.array([*leg.ankle, 1.0]))[:2] - leg.ankle).max())
                for i, leg in enumerate(rig._legs)]
        assert min(away) < 1.0  # it never hangs in the air
        moved = [max(a, b) for a, b in zip(moved, away, strict=True)]
    assert min(moved) > 0.15 * rig._leg_length


@pytest.mark.parametrize("facing", ["left", "right"])
def test_the_place_of_the_beak_goes_down_with_a_peck_and_the_legs_keep_theirs(facing) -> None:
    rig = auto_bird.build(_chicken(facing))
    assert rig is not None
    beak, legs = (0.14, 0.2, 0.26, 0.28), (0.3, 0.8, 0.6, 0.97)
    if facing == "right":
        beak, legs = ((1 - b[2], b[1], 1 - b[0], b[3]) for b in (beak, legs))
    rig.told = {}
    rig.posed(0.0, 0.0, 0.0)
    rest = rig.part_now(beak)
    rig.told = {"peck": 1.0, "strike": 1.0}
    rig.posed(0.0, 0.0, 0.0)
    assert rest == pytest.approx(beak, abs=0.03)
    assert rig.part_now(beak)[3] > rest[3] + 0.3
    assert rig.part_now(legs) == legs
