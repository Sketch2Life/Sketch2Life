"""A four-legged animal walking from its fixed joints (RIG_SPEC class ``quadruped``): a diagonal
gait (the near front leg with the far hind leg), the body riding over the planted feet, the
head nodding, the tail swaying; an elephant's ears flap and its trunk swings. At rest it breathes,
its tail sways and its ears move a little, so it never stands frozen. The step is read from the
distance walked: the feet do not slide.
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
from sketch2life.infrastructure.story_video.layers.core.rig_skin import Bone, Skin, lowest

KIND: Final = "quadruped"
REQUIRED: Final = (
    "nose", "head_back", "neck_base", "withers", "croup", "tail_base",
    "front_shoulder_near", "front_knee_near", "front_foot_near",
    "hind_hip_near", "hind_hock_near", "hind_foot_near",
)
_SWING: Final = math.radians(20)
_HEAVY_SWING: Final = math.radians(12)  # an animal with a trunk walks with shorter swings
_BEND: Final = math.radians(28)
_NOD: Final = math.radians(3)
_TAIL: Final = math.radians(8)
_EAR: Final = math.radians(10)
_TRUNK: Final = math.radians(7)
_IDLE_SECONDS: Final = 2.6
_TOLD_WAG: Final = 2.6  # of the tail's usual sway, while the words tell a wag
_WAG_HZ: Final = 3.0
_FEATHER: Final = 0.02  # of the picture's height
_LEGS: Final = (
    ("front", "near", ("front_shoulder", "front_knee", "front_foot"), 0.0, 60),
    ("hind", "near", ("hind_hip", "hind_hock", "hind_foot"), math.pi, 60),
    ("front", "far", ("front_shoulder", "front_knee", "front_foot"), math.pi, 10),
    ("hind", "far", ("hind_hip", "hind_hock", "hind_foot"), 0.0, 10),
)


def usable(kept: Mapping[str, Any] | None) -> bool:
    return has(kept, REQUIRED, KIND)


def _bones(at: Placed) -> list[Bone]:
    bones = [
        Bone("body", None, at["croup"], at["withers"], 50, weight=0.5),
        Bone("head", "body", at["neck_base"], at["nose"], 55, weight=0.75),
    ]
    if at.get("tail_mid"):
        bones.append(Bone("tail", "body", at["tail_base"], at["tail_mid"], 45))
        if at.get("tail_tip"):
            bones.append(Bone("tail_end", "tail", at["tail_mid"], at["tail_tip"], 46))
    if at.get("trunk_root") and at.get("trunk_mid") and at.get("trunk_tip"):
        bones.append(Bone("trunk", "head", at["trunk_root"], at["trunk_mid"], 57))
        bones.append(Bone("trunk_end", "trunk", at["trunk_mid"], at["trunk_tip"], 58))
    if at.get("ear_root") and at.get("ear_tip"):
        bones.append(Bone("ear", "head", at["ear_root"], at["ear_tip"], 56))
    if at.get("ear_far_root") and at.get("ear_far_tip"):
        bones.append(Bone("ear_far", "head", at["ear_far_root"], at["ear_far_tip"], 54))
    for end, side, (top, middle, foot), _shift, depth in _LEGS:
        found = [at.get(f"{name}_{side}") for name in (top, middle, foot)]
        joints = [point for point in found if point is not None]
        if len(joints) == 3:
            bones.append(Bone(f"{end}_upper_{side}", "body", joints[0], joints[1], depth,
                              weight=1.2))
            bones.append(Bone(f"{end}_lower_{side}", f"{end}_upper_{side}", joints[1],
                              joints[2], depth + 1))
    return bones


class QuadrupedRig:
    def __init__(self, at: Placed, skin: Skin) -> None:
        self.at = at
        self.skin = skin
        self.sign = -1.0 if at.mirrored else 1.0
        self.heavy = "trunk" in skin.bones
        self.swing = _HEAVY_SWING if self.heavy else _SWING
        leg = math.dist(at["front_shoulder_near"], at["front_knee_near"]) + math.dist(
            at["front_knee_near"], at["front_foot_near"])
        self.cycle_length = 4 * leg * math.sin(self.swing)
        self.pace = Pace(full_speed=self.cycle_length)
        self.feet = [name for name in self.skin.bones if "_lower_" in name]
        self.rest_floor = lowest(skin, skin.worlds({}), self.feet)
        self.told: dict[str, float] = {}  # gestures the words tell now, 0-1 (rig_motion)

    def turns(self, seconds: float, phase: float, walk: float, calm: float) -> dict[str, float]:
        s = self.sign
        idle = (1 - walk) * calm
        clock = 2 * math.pi * seconds / _IDLE_SECONDS
        turns: dict[str, float] = {"body": s * 0.004 * idle * math.sin(clock)}
        for end, side, _names, shift, _depth in _LEGS:
            leg = phase + shift
            turns[f"{end}_upper_{side}"] = s * self.swing * walk * math.sin(leg)
            bend = _BEND * walk * max(0.0, math.cos(leg)) ** 1.5
            turns[f"{end}_lower_{side}"] = -s * bend if end == "front" else s * 0.6 * bend
        turns["head"] = s * (_NOD * walk * math.sin(2 * phase) + 0.01 * idle * math.sin(clock))
        sway = walk * math.sin(phase + 0.6) + 1.2 * idle * math.sin(clock * 1.3)
        # A wag the words tell is quick and wide, seen from across the room.
        wag = self.told.get("wag", 0.0)
        sway = (1 - wag) * sway + wag * _TOLD_WAG * math.sin(2 * math.pi * seconds * _WAG_HZ)
        turns["tail"] = s * _TAIL * sway
        turns["tail_end"] = s * _TAIL * (0.8 - 0.6 * wag) * sway  # a wide wag keeps the tip on
        flap = math.sin(2 * math.pi * seconds / (1.4 if walk > 0.3 else 2.2))
        # An elephant's big ears fan all the time; a listening animal pricks its ears.
        ears = (0.9 + 0.5 * walk) if self.heavy else (0.4 + 0.8 * self.told.get("listen", 0.0))
        turns["ear"] = -s * _EAR * ears * flap
        turns["ear_far"] = turns["ear"] * 0.6
        trunk = walk * math.sin(phase + 1.2) + 0.6 * idle * math.sin(clock * 0.8)
        turns["trunk"] = s * _TRUNK * trunk
        turns["trunk_end"] = s * _TRUNK * 1.4 * trunk
        return turns

    def frame(self, seconds: float, distance: float, calm: float = 1.0) -> Image.Image:
        walk = self.pace.step(seconds, distance) * min(max(calm, 0.0), 1.0)
        turns = self.turns(seconds, phase_of(distance, self.cycle_length), walk, calm)
        worlds = self.skin.worlds(turns)
        drop = self.rest_floor - lowest(self.skin, worlds, self.feet)
        bob = 0.01 * self.at.size[1] * walk * abs(math.sin(phase_of(distance, self.cycle_length)))
        worlds = self.skin.worlds(turns, shift=(0.0, drop - bob * 0.5))
        lifted = self.skin.worlds(turns, shift=(0.0, drop - bob))
        for name, world in lifted.items():
            # The body rides; the feet stay down.
            if name not in self.feet and "_upper_" not in name:
                worlds[name] = world
        return self.skin.posed(worlds)


def build(kept: Mapping[str, Any] | None, picture: Image.Image) -> QuadrupedRig | None:
    if not usable(kept):
        return None
    assert kept is not None
    at = laid(kept, picture)
    if at is None or any(at.get(name) is None for name in REQUIRED):
        return None
    legs = tuple(tuple(f"{name}_{side}" for name in names) for _end, side, names, _s, _d in _LEGS)
    if not sane(at, picture, legs, (("withers", "front_knee_near"), ("croup", "hind_hock_near"))):
        return None
    height = picture.size[1]
    skin = Skin(picture, _bones(at), feather=_FEATHER * height, margin=0.12 * height)
    if any(skin.claimed.get(name, 0) == 0
           for name in ("body", "head", "front_lower_near", "hind_lower_near")):
        return None
    return QuadrupedRig(at, skin)
