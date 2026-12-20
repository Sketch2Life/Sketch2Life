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

import numpy as np
from PIL import Image, ImageFilter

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
_FAN: Final = 0.9  # more ear swing while the words tell them to be fanned
_FAN_HZ: Final = 2.0
_TRUNK_UP: Final = math.radians(100)
_TRUNK_UP_END: Final = math.radians(45)
_HEAD_DOWN: Final = math.radians(5)
_TRUNK_DOWN: Final = math.radians(-24)  # forward, to the grass before its feet
_TRUNK_DOWN_END: Final = math.radians(-10)
_LEGS: Final = (
    ("front", "near", ("front_shoulder", "front_knee", "front_foot"), 0.0, 60),
    ("hind", "near", ("hind_hip", "hind_hock", "hind_foot"), math.pi, 60),
    ("front", "far", ("front_shoulder", "front_knee", "front_foot"), math.pi, 10),
    ("hind", "far", ("hind_hip", "hind_hock", "hind_foot"), 0.0, 10),
)


def usable(kept: Mapping[str, Any] | None) -> bool:
    return has(kept, REQUIRED, KIND)


def _ear_ellipse(
    picture: Image.Image, hint: tuple[float, float],
) -> tuple[float, float, float, float, float] | None:
    """The big ear of an elephant on its drawing: the ellipse (centre x and y, half-width,
    half-height, tilt) whose outline lies most on dark strokes, searched about ``hint`` (where
    the joints kept for another drawing put the ear). ``None`` when no outline agrees."""

    width, height = picture.size
    page = Image.new("RGBA", picture.size, (255, 255, 255, 255))
    page.alpha_composite(picture.convert("RGBA"))
    dark = (np.asarray(page.convert("L")) < 120) & (np.asarray(picture.getchannel("A")) > 40)
    grown = np.asarray(
        Image.fromarray(dark.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))) > 0
    around = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    best: tuple[float, tuple[float, float, float, float, float]] | None = None
    step = max(2, round(0.01 * width))
    for cx in np.arange(max(hint[0] - 0.2 * width, 0.2 * width),
                        min(hint[0] + 0.2 * width, 0.7 * width), step):
        for cy in np.arange(max(hint[1] - 0.25 * height, 0.04 * height),
                            min(hint[1] + 0.25 * height, 0.55 * height), step):
            for rx in np.arange(0.05 * width, 0.15 * width, 0.02 * width):
                for ry in np.arange(0.12 * height, 0.36 * height, 0.03 * height):
                    for tilt in (-0.25, 0.0, 0.25):
                        c, n = math.cos(tilt), math.sin(tilt)
                        px = cx + rx * np.cos(around) * c - ry * np.sin(around) * n
                        py = cy + rx * np.cos(around) * n + ry * np.sin(around) * c
                        xi, yi = np.rint(px).astype(int), np.rint(py).astype(int)
                        if xi.min() < 0 or yi.min() < 0 or xi.max() >= width or yi.max() >= height:
                            continue
                        score = float(grown[yi, xi].mean()) + 0.4 * rx * ry / (width * height)
                        if best is None or score > best[0]:
                            best = (score, (float(cx), float(cy), float(rx), float(ry), tilt))
    if best is None or best[0] < 0.55:
        return None
    return best[1]


def trunk_fitted(at: Placed, picture: Image.Image) -> Placed:
    """An elephant's trunk chain laid on this drawing's own trunk: its end is the lowest ink
    before the front legs, its middle the middle of the ink across the trunk half way down. The
    kept joints (set on another drawing) only say where to look."""

    root = at.get("trunk_root")
    shoulder = at.get("front_shoulder_near")
    if root is None or shoulder is None or at.mirrored:
        return at
    solid = np.asarray(picture.getchannel("A")) > 40
    height, width = solid.shape
    # The trunk is what hangs before the first foot that stands on the ground.
    bottom = int(np.nonzero(solid.any(axis=1))[0].max())
    feet = np.nonzero(solid[max(bottom - round(0.04 * height), 0):bottom + 1].any(axis=0))[0]
    cut = int(feet.min() - 0.01 * width) if feet.size else int(shoulder[0] - 0.04 * width)
    top = int(root[1] + 0.05 * height)
    zone = solid[top:, :max(cut, 1)]
    rows = np.nonzero(zone.any(axis=1))[0]
    if rows.size == 0 or rows.max() < 0.12 * height:
        return at
    low = int(rows.max())
    base = np.nonzero(zone[max(low - 2, 0):low + 1].any(axis=0))[0]
    if base.size == 0:
        return at
    tip = (float(base.mean()), float(top + low))
    middle_row = int(low * 0.5)
    near = zone[middle_row]
    guess = (root[0] + tip[0]) / 2
    across = np.nonzero(near)[0]
    across = across[np.abs(across - guess) < 0.12 * width]
    if across.size == 0:
        return at
    points = dict(at.points)
    points["trunk_tip"] = tip
    points["trunk_mid"] = (float(across.mean()), float(top + middle_row))
    return Placed(points, at.mirrored, at.size)


def _ear_fitted(at: Placed, picture: Image.Image) -> tuple[Placed, np.ndarray | None]:
    """An elephant's ear is its drawing's own: the ear joints kept for another drawing are put
    on the ellipse found for this one (root at its top front, tip at its lower end) and the ink
    inside the ellipse is the ear's. ``(at, None)`` for any animal without such an ear."""

    root, tip = at.get("ear_root"), at.get("ear_tip")
    if root is None or tip is None or at.get("trunk_root") is None or at.mirrored:
        return at, None
    found = _ear_ellipse(picture, ((root[0] + tip[0]) / 2 + 0.06 * picture.width,
                                   (root[1] + tip[1]) / 2 + 0.1 * picture.height))
    if found is None:
        return at, None
    cx, cy, rx, ry, tilt = found
    along = (-math.sin(tilt), math.cos(tilt))  # the ellipse's long axis, downward
    across = (math.cos(tilt), math.sin(tilt))
    top = (cx - ry * along[0], cy - ry * along[1])
    base = (cx + ry * along[0], cy + ry * along[1])
    points = dict(at.points)
    # Above the top of the ear, so the whole of it is past the joint and none of it fades out.
    points["ear_root"] = (top[0] - 0.4 * rx * across[0] - 0.12 * ry * along[0],
                          top[1] - 0.4 * rx * across[1] - 0.12 * ry * along[1])
    points["ear_tip"] = base
    width, height = picture.size
    ys, xs = np.mgrid[0:height, 0:width].astype(np.float32)
    u = (xs - cx) * across[0] + (ys - cy) * across[1]
    v = (xs - cx) * along[0] + (ys - cy) * along[1]
    inside = (u / (0.97 * rx)) ** 2 + (v / (0.97 * ry)) ** 2 <= 1.0
    return Placed(points, at.mirrored, at.size), inside


def _bones(at: Placed, ear: np.ndarray | None = None) -> list[Bone]:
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
        bones.append(Bone("ear", "head", at["ear_root"], at["ear_tip"], 56,
                          region=ear, patch=ear is not None))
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
        told_ears = self.told.get("ears", 0.0)
        flap = math.sin(2 * math.pi * seconds / (1.4 if walk > 0.3 else 2.2))
        if told_ears > 0.05:  # told to fan them: wide and quick, seen from across the room
            flap = (1 - told_ears) * flap + told_ears * math.sin(2 * math.pi * seconds * _FAN_HZ)
        # An elephant's big ears fan all the time; a listening animal pricks its ears.
        ears = (0.9 + 0.5 * walk) if self.heavy else (0.4 + 0.8 * self.told.get("listen", 0.0))
        ears += _FAN * told_ears if self.heavy else 0.0
        turns["ear"] = -s * _EAR * ears * flap
        turns["ear_far"] = turns["ear"] * 0.6
        trunk = walk * math.sin(phase + 1.2) + 0.6 * idle * math.sin(clock * 0.8)
        turns["trunk"] = s * _TRUNK * trunk
        turns["trunk_end"] = s * _TRUNK * 1.4 * trunk
        if self.heavy:
            self._trunk_acts(turns, seconds)
        return turns

    def _trunk_acts(self, turns: dict[str, float], seconds: float) -> None:
        """What the words tell the trunk and head of a heavy animal: the trunk up (it holds
        something, trumpets, sprays) or the head down to the grass (it feeds)."""

        s = self.sign
        up = max(self.told.get("trunk", 0.0), self.told.get("call", 0.0))
        down = max(self.told.get("drink", 0.0), self.told.get("nod", 0.0))
        if up > 0.02:
            sway = math.sin(2 * math.pi * seconds * 0.9)
            turns["trunk"] += s * _TRUNK_UP * up * (1 + 0.08 * sway)
            turns["trunk_end"] += s * _TRUNK_UP_END * up * (1 + 0.1 * sway)
        if down > 0.02:
            turns["head"] += -s * _HEAD_DOWN * down
            turns["trunk"] += -s * _TRUNK_DOWN * down
            turns["trunk_end"] += -s * _TRUNK_DOWN_END * down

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
    at, ear = _ear_fitted(trunk_fitted(at, picture), picture)
    legs = tuple(tuple(f"{name}_{side}" for name in names) for _end, side, names, _s, _d in _LEGS)
    if not sane(at, picture, legs, (("withers", "front_knee_near"), ("croup", "hind_hock_near"))):
        return None
    height = picture.size[1]
    # A trunk lifted high needs room above and before the picture.
    room = 0.4 if "trunk_root" in at.points else 0.12
    skin = Skin(picture, _bones(at, ear), feather=_FEATHER * height, margin=room * height)
    if any(skin.claimed.get(name, 0) == 0
           for name in ("body", "head", "front_lower_near", "hind_lower_near")):
        return None
    return QuadrupedRig(at, skin)
