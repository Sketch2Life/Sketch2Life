"""A person walking from its fixed joints (RIG_SPEC class ``humanoid``): the hips swing in
opposite phase, the swinging leg bends at the knee, the arms swing against the legs, the body
rides up and down over the planted foot. At rest it breathes and its arms sway a little, so it
never stands frozen. One cycle per stride length, read from the distance walked: no sliding feet.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any, Final

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.rig_drive import (
    Pace,
    Placed,
    has,
    ink_of,
    laid,
    phase_of,
    sane,
)
from sketch2life.infrastructure.story_video.layers.core.rig_skin import Bone, Skin, apply

KIND: Final = "humanoid"
REQUIRED: Final = (
    "head_top", "neck", "chest", "pelvis", "shoulder_near", "elbow_near", "wrist_near",
    "hip_near", "knee_near", "ankle_near", "toe_near",
)
_HIP: Final = math.radians(22)
_KNEE: Final = math.radians(40)
_ARM: Final = math.radians(18)
_ELBOW: Final = math.radians(10)
_LEAN: Final = math.radians(3)
_IDLE_ARM: Final = math.radians(2)
_IDLE_SECONDS: Final = 3.2
_FULL_PACE_CYCLES: Final = 1.0  # cycles a second at full pace (a period of 1.0 s)
_FEATHER: Final = 0.018  # of the picture's height: how far a bone fades over its parent


def usable(rig: Mapping[str, Any] | None) -> bool:
    return has(rig, REQUIRED, KIND)


def _bones(at: Placed) -> list[Bone]:
    bones = [
        Bone("torso", None, at["pelvis"], at["neck"], 50, weight=0.55),
        Bone("head", "torso", at["neck"], at["head_top"], 51, weight=0.8),
    ]
    for side, base in (("far", 10), ("near", 60)):
        hip, knee, ankle, toe = (at.get(f"{j}_{side}") for j in ("hip", "knee", "ankle", "toe"))
        if hip and knee and ankle:
            bones.append(Bone(f"thigh_{side}", "torso", hip, knee, base, weight=1.25))
            bones.append(Bone(f"shin_{side}", f"thigh_{side}", knee, ankle, base + 1))
            if toe:
                bones.append(Bone(f"foot_{side}", f"shin_{side}", ankle, toe, base + 2))
    for side, base in (("far", 5), ("near", 70)):
        shoulder, elbow, wrist = (at.get(f"{j}_{side}") for j in ("shoulder", "elbow", "wrist"))
        if shoulder and elbow and wrist:
            bones.append(Bone(f"upper_arm_{side}", "torso", shoulder, elbow, base))
            bones.append(Bone(f"forearm_{side}", f"upper_arm_{side}", elbow, wrist, base + 1))
    return bones


class HumanoidRig:
    """The rig of one picture, posed again for every frame."""

    def __init__(self, at: Placed, skin: Skin) -> None:
        self.at = at
        self.skin = skin
        self.sign = -1.0 if at.mirrored else 1.0  # forward is a positive turn looking left
        leg = math.dist(at["hip_near"], at["knee_near"]) + math.dist(
            at["knee_near"], at["ankle_near"])
        self.cycle_length = 4 * leg * math.sin(_HIP)  # two steps
        self.pace = Pace(full_speed=self.cycle_length * _FULL_PACE_CYCLES)
        self.feet = [name for name in ("foot_near", "foot_far", "shin_near", "shin_far")
                     if name in skin.bones]
        self.rest_floor = self._floor(skin.worlds({}))

    def _floor(self, worlds: Mapping[str, Any]) -> float:
        lowest = -math.inf
        for name in self.feet:
            bone = self.skin.bones[name]
            for point in (bone.a, bone.b):
                lowest = max(lowest, apply(worlds[name], point)[1])
        return lowest

    def turns(self, seconds: float, phase: float, walk: float, calm: float) -> dict[str, float]:
        s = self.sign
        idle = (1 - walk) * calm
        breath = math.sin(2 * math.pi * seconds / _IDLE_SECONDS)
        turns: dict[str, float] = {"torso": s * (_LEAN * walk + 0.006 * idle * breath)}
        turns["head"] = -turns["torso"] * 0.6
        for side, shift in (("near", 0.0), ("far", math.pi)):
            leg = phase + shift
            turns[f"thigh_{side}"] = s * _HIP * walk * math.sin(leg)
            turns[f"shin_{side}"] = -s * _KNEE * walk * max(0.0, math.cos(leg)) ** 1.5
            turns[f"foot_{side}"] = -0.8 * (turns[f"thigh_{side}"] + turns[f"shin_{side}"])
            arm = -s * _ARM * walk * math.sin(leg)
            sway = s * _IDLE_ARM * idle * math.sin(2 * math.pi * seconds / _IDLE_SECONDS + shift)
            turns[f"upper_arm_{side}"] = arm + sway
            turns[f"forearm_{side}"] = s * _ELBOW * walk * (0.5 + 0.5 * math.sin(leg + math.pi))
        return turns

    def frame(self, seconds: float, distance: float, calm: float = 1.0) -> Image.Image:
        """The person at ``seconds`` after walking ``distance`` pixels; ``calm`` (0-1) scales the
        rest motion."""

        walk = self.pace.step(seconds, distance) * min(max(calm, 0.0), 1.0)
        turns = self.turns(seconds, phase_of(distance, self.cycle_length), walk, calm)
        worlds = self.skin.worlds(turns)
        # The lowest foot stays on the ground: the body rides over the planted leg.
        drop = self.rest_floor - self._floor(worlds)
        breath = 0.005 * self.at.size[1] * (1 - walk) * calm * max(
            0.0, math.sin(2 * math.pi * seconds / _IDLE_SECONDS))
        worlds = self.skin.worlds(turns, shift=(0.0, drop))
        if breath:
            # Breathing lifts the chest and the head, not the feet.
            lifted = dict(turns)
            worlds_up = self.skin.worlds(lifted, shift=(0.0, drop - breath))
            for name in ("torso", "head", "upper_arm_near", "forearm_near",
                         "upper_arm_far", "forearm_far"):
                if name in worlds_up and name in worlds:
                    worlds[name] = worlds_up[name]
        return self.skin.posed(worlds)


def _filled(solid: np.ndarray) -> np.ndarray:
    """The drawing's whole shape: its ink with the paper it encloses (a white coat is solid)."""

    closed = Image.fromarray(solid.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5))
    page = Image.new("L", (closed.width + 2, closed.height + 2), 0)
    page.paste(closed, (1, 1))
    ImageDraw.floodfill(page, (0, 0), 128)
    outside: np.ndarray = np.asarray(page)[1:-1, 1:-1] == 128
    return np.logical_not(outside)


def _run_width(solid: np.ndarray, y: float, x: float) -> float:
    """How wide the drawing is across row ``y`` in the stretch of ink about ``x`` (small gaps
    between strokes closed)."""

    height, width = solid.shape
    row = solid[min(max(round(y), 0), height - 1)]
    gap = max(2, round(0.02 * width))
    filled = row.copy()
    for shift in range(1, gap + 1):
        filled[:-shift] |= row[shift:]
        filled[shift:] |= row[:-shift]
    centre = min(max(round(x), 0), width - 1)
    if not filled[centre]:
        return 0.0
    left = centre
    while left > 0 and filled[left - 1]:
        left -= 1
    right = centre
    while right < width - 1 and filled[right + 1]:
        right += 1
    return float(right - left + 1)


def legs_begin_at_hips(at: Placed, picture: Image.Image) -> bool:
    """Whether the hips sit where the legs come out: just below them the drawing is about as
    wide as the legs lower down, not as wide as a coat, an apron or a dress."""

    solid = _filled(ink_of(picture))
    hips = [at.get(name) for name in ("hip_near", "hip_far")]
    knees = [at.get(name) for name in ("knee_near", "knee_far")]
    ankles = [at.get(name) for name in ("ankle_near", "ankle_far")]
    found = [p for p in (*hips, *knees, *ankles) if p is not None]
    if len(found) < 6:
        return False
    hip_y = sum(p[1] for p in hips if p) / 2
    knee_y = sum(p[1] for p in knees if p) / 2
    ankle_y = sum(p[1] for p in ankles if p) / 2
    x = sum(p[0] for p in (*hips, *knees) if p) / 4
    thigh = _run_width(solid, hip_y + 0.4 * (knee_y - hip_y), x)
    shin = _run_width(solid, knee_y + 0.5 * (ankle_y - knee_y), x)
    return shin > 0 and thigh <= 1.35 * shin


def build(kept: Mapping[str, Any] | None, picture: Image.Image) -> HumanoidRig | None:
    """The walking rig of ``picture`` from a stored rig (``class``, ``joints``, ``still``), or
    ``None`` when its joints do not fit the picture."""

    if not usable(kept):
        return None
    assert kept is not None
    at = laid(kept, picture)
    if at is None or any(at.get(name) is None for name in REQUIRED):
        return None
    legs = (("hip_near", "knee_near", "ankle_near"), ("hip_far", "knee_far", "ankle_far"))
    order = (("head_top", "neck"), ("neck", "chest"), ("chest", "pelvis"),
             ("chest", "hip_near"), ("chest", "hip_far"), ("shoulder_near", "hip_near"))
    if not sane(at, picture, legs, order) or not legs_begin_at_hips(at, picture):
        return None  # hips in the body's middle, or feet off the ground: the old motion
    height = picture.size[1]
    skin = Skin(picture, _bones(at), feather=_FEATHER * height, margin=0.12 * height)
    needed = ("torso", "head", "thigh_near", "shin_near")
    if any(skin.claimed.get(name, 0) == 0 for name in needed):
        return None
    return HumanoidRig(at, skin)
