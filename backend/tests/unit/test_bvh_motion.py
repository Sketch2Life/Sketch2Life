"""The BVH reader, the loops it cuts from the mocap clips, and the retarget on the person rig."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.person import auto_person, bvh

_TINY = """HIERARCHY
ROOT Hips
{
\tOFFSET 0 0 0
\tCHANNELS 6 Xposition Yposition Zposition Zrotation Yrotation Xrotation
\tJOINT Spine
\t{
\t\tOFFSET 0 2 0
\t\tCHANNELS 3 Zrotation Yrotation Xrotation
\t\tEnd Site
\t\t{
\t\t\tOFFSET 0 1 0
\t\t}
\t}
}
MOTION
Frames: 2
Frame Time: .0083333
0 0 0 0 0 90 0 0 0
0 1 2 0 0 0 0 0 0
"""


def _figure() -> Image.Image:
    image = Image.new("RGBA", (300, 700), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    ink = (200, 60, 60, 255)
    draw.ellipse((80, 10, 220, 190), fill=ink)
    draw.rectangle((140, 190, 160, 215), fill=ink)
    draw.rectangle((105, 215, 195, 400), fill=ink)
    draw.rectangle((40, 225, 105, 250), fill=ink)
    draw.rectangle((118, 400, 145, 690), fill=ink)
    draw.rectangle((155, 400, 182, 690), fill=ink)
    return image


def test_parse_reads_joints_channels_and_frames() -> None:
    joints, frames, frame_time = bvh.parse(_TINY)
    assert [joint.name for joint in joints] == ["Hips", "Spine"]
    assert joints[1].parent == 0 and joints[1].first == 6
    assert frames.shape == (2, 9)
    assert frame_time == pytest.approx(1 / 120, rel=1e-3)


def test_parse_rejects_a_motion_that_does_not_match_its_skeleton() -> None:
    with pytest.raises(bvh.BvhError):
        bvh.parse(_TINY.replace("Frames: 2", "Frames: 3"))


def test_rotation_about_x_turns_the_child_joint() -> None:
    joints, frames, _ = bvh.parse(_TINY)
    place = bvh._positions(joints, frames)
    assert place["Spine"][0] == pytest.approx([0, 0, 2], abs=1e-9)  # the hips turn the spine over
    assert place["Spine"][1] == pytest.approx([0, 3, 2])  # no turn, the hips moved


@pytest.mark.parametrize("kind", ["walk", "walk2", "run"])
def test_a_gait_clip_is_one_closed_loop_with_a_stride(kind: str) -> None:
    clip = bvh.clip(kind)
    assert clip is not None
    assert clip.cycle > 0 and clip.leg > 0
    # played round, its last frame leads straight into its first
    step = np.abs(clip.angle[1:] - clip.angle[:-1]).max()
    assert np.abs(clip.angle[0] - clip.angle[-1]).max() < 4 * step + 0.05
    assert 0.3 < clip.seconds < 2.0
    thigh_a, thigh_b = clip.angle[:, 2], clip.angle[:, 4]
    assert math.degrees(thigh_a.max() - thigh_a.min()) > 30  # the legs really swing
    assert float(np.corrcoef(thigh_a, thigh_b)[0, 1]) < 0.2  # one leg forward, the other back


def test_a_run_leans_and_strides_more_than_a_walk() -> None:
    walk, run = bvh.clip("walk"), bvh.clip("run")
    assert walk is not None and run is not None
    assert run.cycle / run.leg > walk.cycle / walk.leg
    assert run.angle[:, 0].mean() > walk.angle[:, 0].mean() + 0.2


def test_the_greeting_clip_gives_a_raised_forearm_beat() -> None:
    clip = bvh.clip("wave")
    assert clip is not None and clip.arm in ("a", "b")
    forearm = clip.elevation[:, 3 if clip.arm == "b" else 1]
    assert math.degrees(forearm.max()) > 100  # the forearm points up
    assert math.degrees(forearm.max() - forearm.min()) > 15  # and beats


def test_a_clip_that_cannot_be_read_gives_none(tmp_path: Path) -> None:
    assert bvh.clip("no-such-clip") is None
    broken = tmp_path / "broken.bvh"
    broken.write_text("HIERARCHY\nnothing", encoding="utf-8")
    with pytest.raises(bvh.BvhError):
        bvh.read(broken, loops=True)


def test_the_rig_without_a_clip_keeps_its_code_made_gait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bvh, "clip", lambda kind: None)
    rig = auto_person.build(_figure())
    assert rig is not None and rig._gait is None
    rig.frame(0.0, 0.0)
    first = np.asarray(rig.frame(0.3, 60.0))
    later = np.asarray(rig.frame(0.6, 120.0))
    assert not np.array_equal(first, later)


def test_the_mocap_gait_moves_the_legs_by_distance_and_keeps_the_feet_down() -> None:
    rig = auto_person.build(_figure())
    assert rig is not None and rig._gait is not None
    rig._walk = 1.0
    rig._last = (0.0, 0.0)
    soles = []
    for step in range(1, 9):
        frame = rig.frame(step * 0.1, step * rig._cycle / 8)
        solid = np.asarray(frame.getchannel("A")) > 8
        soles.append(int(np.nonzero(solid.any(1))[0].max()))
    assert max(soles) - min(soles) <= 3  # the lowest foot always stands on the ground
    first = np.asarray(rig.frame(1.0, 0.0))
    other = np.asarray(rig.frame(1.0, rig._cycle / 2))
    assert not np.array_equal(first, other)


def test_the_run_gait_is_chosen_for_the_firefighter() -> None:
    rig = auto_person.build(_figure(), "run")
    walker = auto_person.build(_figure(), "walk")
    assert rig is not None and walker is not None
    assert rig._cycle > walker._cycle  # a runner's stride is longer


def test_a_told_wave_follows_the_greeting_clip_over_the_head() -> None:
    rig = auto_person.build(_figure())
    assert rig is not None and rig._greet is not None
    rig.told = {"wave": 1.0}
    rig.frame(0.0, 0.0)
    shoulder = rig.bones[f"upper_{rig._waver}"].a[1]
    for seconds in (0.0, 0.2, 0.4):
        angles, _ = rig._angles(seconds, 0.0, 0.0, 1.0)
        upper, fore = angles[f"upper_{rig._waver}"], angles[f"fore_{rig._waver}"]
        bone_up, bone_fore = rig.bones[f"upper_{rig._waver}"], rig.bones[f"fore_{rig._waver}"]
        # the hand ends above the shoulder, whichever side the drawing faces
        elbow_dir = bone_up.b - bone_up.a
        length = float(np.hypot(*elbow_dir))
        turn = upper
        elbow = bone_up.a + length * np.array([
            math.cos(math.atan2(elbow_dir[1], elbow_dir[0]) + turn),
            math.sin(math.atan2(elbow_dir[1], elbow_dir[0]) + turn)])
        fore_dir = bone_fore.b - bone_fore.a
        reach = float(np.hypot(*fore_dir))
        hand = elbow + reach * np.array([
            math.cos(math.atan2(fore_dir[1], fore_dir[0]) + turn + fore),
            math.sin(math.atan2(fore_dir[1], fore_dir[0]) + turn + fore)])
        assert hand[1] < shoulder
