"""A ground bird walking from its fixed joints (RIG_SPEC class ``bird``): the legs swing in
opposite phase with the feet kept on the ground, the head bobs forward in step, the tail sways and
the wings flap in place, never lifting it. At rest it breathes and its tail and wings stir.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any, Final

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.rig_drive import (
    Pace,
    Placed,
    has,
    laid,
    phase_of,
    sane,
)
from sketch2life.infrastructure.story_video.layers.core.rig_skin import Bone, Skin, lowest, moved

KIND: Final = "bird"
REQUIRED: Final = (
    "beak_tip", "head", "neck", "body_center", "tail_base", "tail_tip", "wing_root", "wing_tip",
    "leg_near_hip", "leg_near_knee", "leg_near_foot",
)
_SWING: Final = math.radians(20)
_BEND: Final = math.radians(25)
_HEAD_BOB: Final = 0.02  # of the picture's width, forward and back in step
_TAIL: Final = math.radians(6)
_WING: Final = math.radians(6)
_IDLE_SECONDS: Final = 2.2
_FEATHER: Final = 0.02
_TOLD_FLAP: Final = 4.5  # extra flap, in _WING units, while the words tell a flap
_CALL_HEAD: Final = math.radians(18)


def usable(kept: Mapping[str, Any] | None) -> bool:
    return has(kept, REQUIRED, KIND)


def _bones(at: Placed) -> list[Bone]:
    bones = [
        Bone("body", None, at["body_center"], at["tail_base"], 50, weight=0.45),
        Bone("head", "body", at["neck"], at["beak_tip"], 55, weight=0.8),
        Bone("tail", "body", at["tail_base"], at["tail_tip"], 45),
        Bone("wing", "body", at["wing_root"], at["wing_tip"], 70, weight=0.9,
             reach=0.18 * at.size[1]),
    ]
    for side, depth in (("far", 10), ("near", 60)):
        hip, knee, foot = (at.get(f"leg_{side}_{j}") for j in ("hip", "knee", "foot"))
        if hip and knee and foot:
            bones.append(Bone(f"thigh_{side}", "body", hip, knee, depth, weight=1.1))
            bones.append(Bone(f"shank_{side}", f"thigh_{side}", knee, foot, depth + 1))
    return bones


class BirdRig:
    def __init__(self, at: Placed, skin: Skin) -> None:
        self.at = at
        self.skin = skin
        self.sign = -1.0 if at.mirrored else 1.0
        leg = math.dist(at["leg_near_hip"], at["leg_near_knee"]) + math.dist(
            at["leg_near_knee"], at["leg_near_foot"])
        self.cycle_length = 4 * leg * math.sin(_SWING)
        self.pace = Pace(full_speed=self.cycle_length * 1.4)
        self.feet = [name for name in skin.bones if name.startswith("shank_")]
        self.rest_floor = lowest(skin, skin.worlds({}), self.feet)
        self.told: dict[str, float] = {}  # gestures the words tell now, 0-1 (rig_motion)

    def turns(self, seconds: float, phase: float, walk: float, calm: float) -> dict[str, float]:
        s = self.sign
        idle = (1 - walk) * calm
        clock = 2 * math.pi * seconds / _IDLE_SECONDS
        turns: dict[str, float] = {"body": s * 0.005 * idle * math.sin(clock)}
        for side, shift in (("near", 0.0), ("far", math.pi)):
            leg = phase + shift
            turns[f"thigh_{side}"] = s * _SWING * walk * math.sin(leg)
            turns[f"shank_{side}"] = -s * _BEND * walk * max(0.0, math.cos(leg)) ** 1.5
        turns["tail"] = s * _TAIL * (walk * math.sin(2 * phase) + 0.6 * idle * math.sin(clock))
        # Wings flap in place: a quick flutter now and then, never enough to fly.
        flutter = max(0.0, math.sin(2 * math.pi * seconds / 3.1)) ** 6
        # A flap the words tell is wide and quick, still in place (a chicken never flies).
        told = self.told.get("flap", 0.0)
        reach = 0.4 * walk + idle * 0.3 + 1.5 * flutter + _TOLD_FLAP * told
        turns["wing"] = -s * _WING * reach * abs(
            math.sin(2 * math.pi * seconds * (3.0 + 1.5 * told)))
        # A call lifts the head and opens the beak upward.
        lift = max(self.told.get("call", 0.0), self.told.get("look_up", 0.0))
        turns["head"] = -s * _CALL_HEAD * lift
        return turns

    def frame(self, seconds: float, distance: float, calm: float = 1.0) -> Image.Image:
        walk = self.pace.step(seconds, distance) * min(max(calm, 0.0), 1.0)
        phase = phase_of(distance, self.cycle_length)
        turns = self.turns(seconds, phase, walk, calm)
        worlds = self.skin.worlds(turns)
        drop = self.rest_floor - lowest(self.skin, worlds, self.feet)
        # The head goes forward and back once a step (a pigeon's bob, gentler).
        forward = -self.sign * _HEAD_BOB * self.at.size[0] * walk * math.sin(2 * phase)
        worlds = self.skin.worlds(turns, shift=(0.0, drop),
                                  extra={"head": moved(forward, 0.0)})
        return self.skin.posed(worlds)


def build(kept: Mapping[str, Any] | None, picture: Image.Image) -> BirdRig | None:
    if not usable(kept):
        return None
    assert kept is not None
    at = laid(kept, picture)
    if at is None or any(at.get(name) is None for name in REQUIRED):
        return None
    legs = (("leg_near_hip", "leg_near_knee", "leg_near_foot"),
            ("leg_far_hip", "leg_far_knee", "leg_far_foot"))
    if not sane(at, picture, legs, (("head", "leg_near_hip"), ("body_center", "leg_near_knee"))):
        return None
    height = picture.size[1]
    skin = Skin(picture, _bones(at), feather=_FEATHER * height, margin=0.12 * height)
    if any(skin.claimed.get(name, 0) == 0 for name in ("body", "head", "shank_near")):
        return None
    return BirdRig(at, skin)
