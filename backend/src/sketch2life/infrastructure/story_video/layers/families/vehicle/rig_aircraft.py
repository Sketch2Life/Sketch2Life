"""Animate an aeroplane's wings, propeller and any wheels present in its drawing."""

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
)
from sketch2life.infrastructure.story_video.layers.core.rig_skin import Bone, Skin
from sketch2life.infrastructure.story_video.layers.core.rig_wheels import wheel_bones, with_wheels

KIND: Final = "aircraft"
REQUIRED: Final = ("nose", "tail_end", "wing_root", "wing_tip")
_FLEX: Final = math.radians(1.5)
_SPIN: Final = 2 * math.pi * 6  # propeller turns a second (a blur on screen would be faster)


def usable(kept: Mapping[str, Any] | None) -> bool:
    return has(kept, REQUIRED, KIND)


def _gear(kept: Mapping[str, Any]) -> list[Any]:
    gear = kept.get("landing_gear")
    if not isinstance(gear, list):
        return []
    return [leg.get("wheel") for leg in gear if isinstance(leg, Mapping)]


class AircraftRig:
    def __init__(
        self, at: Placed, skin: Skin, radii: dict[str, float],
    ) -> None:
        self.at = at
        self.skin = skin
        self.radii = radii
        self.sign = -1.0 if at.mirrored else 1.0
        self.pace = Pace(full_speed=0.5 * at.size[0])

    def frame(
        self, seconds: float, distance: float, calm: float = 1.0, ground: float | None = None,
    ) -> Image.Image:
        """The plane posed now; generated gear is handled separately by the scene."""

        self.pace.step(seconds, distance)
        turns = {"wing": self.sign * _FLEX * math.sin(2 * math.pi * seconds / 1.7)}
        if "propeller" in self.skin.bones:
            turns["propeller"] = _SPIN * seconds
        for name, radius in self.radii.items():
            turns[name] = -self.sign * abs(distance) / radius
        return self.skin.posed(self.skin.worlds(turns))


def build(kept: Mapping[str, Any] | None, picture: Image.Image) -> AircraftRig | None:
    if not usable(kept):
        return None
    assert kept is not None
    at = laid(with_wheels(kept, _gear(kept), "gear"), picture)
    if at is None:
        return None
    height = picture.size[1]
    bones = [
        Bone("body", None, at["tail_end"], at["nose"], 50, weight=0.6),
        Bone("wing", "body", at["wing_root"], at["wing_tip"], 55),
    ]
    hub = at.get("propeller_hub")
    if hub is not None:
        bones.append(Bone("propeller", "body", hub, hub, 60, reach=0.12 * height))
    alpha = picture.convert("RGBA").getchannel("A")
    wheels = []
    for bone, radius in wheel_bones(at, "gear", "body", 40, picture):
        centre = at[bone.name]
        x, y = round(centre[0]), round(centre[1])
        if 0 <= x < alpha.width and 0 <= y < alpha.height and alpha.getpixel((x, y)):
            wheels.append((bone, radius))
    bones.extend(bone for bone, _ in wheels)
    skin = Skin(picture, bones, feather=0.02 * height, margin=0.04 * height)
    if skin.claimed.get("wing", 0) == 0:
        return None
    radii = {bone.name: radius for bone, radius in wheels if skin.claimed.get(bone.name, 0)}
    return AircraftRig(at, skin, radii)
