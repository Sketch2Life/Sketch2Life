"""An aeroplane from its fixed joints (RIG_SPEC class ``aircraft``): the propeller spins when
there is one, the wings flex a little in flight and drawn landing-gear wheels roll on the ground.
A plane drawn without gear gets gear drawn in its own crayon at the rig's legs: down and rolling
on the ground, drawn up in the air. A rig without landing gear, or a jet without a propeller, still
moves what it has.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any, Final

import numpy as np
from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.rig_drive import (
    Pace,
    Placed,
    has,
    ink_of,
    laid,
)
from sketch2life.infrastructure.story_video.layers.core.rig_skin import Bone, Skin
from sketch2life.infrastructure.story_video.layers.core.rig_wheels import wheel_bones, with_wheels
from sketch2life.infrastructure.story_video.layers.families.vehicle import landing_gear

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


def _struts(kept: Mapping[str, Any]) -> dict[str, Any]:
    """``kept`` with each landing-gear leg's strut top as a joint, laid with the others."""

    joints = dict(kept.get("joints") or {})
    for index, leg in enumerate(kept.get("landing_gear") or []):
        top = leg.get("strut_top") if isinstance(leg, Mapping) else None
        if isinstance(top, list) and len(top) == 2:
            joints[f"strut{index}"] = list(top)
    return {**kept, "joints": joints}


def _undrawn(at: Placed, picture: Image.Image) -> bool:
    """Whether the drawing has no gear of its own: a wheel of the rig sits on bare paper."""

    solid = ink_of(picture)
    index = 0
    while (centre := at.get(f"gear{index}")) is not None:
        x, y = round(centre[0]), round(centre[1])
        if 0 <= y < solid.shape[0] and 0 <= x < solid.shape[1] and not solid[y, x]:
            return True
        index += 1
    return False


class AircraftRig:
    def __init__(
        self, at: Placed, skin: Skin, radii: dict[str, float],
        gear: landing_gear.GearStyle | None = None,
        legs: list[landing_gear.Leg] | None = None,
    ) -> None:
        self.at = at
        self.skin = skin
        self.radii = radii
        self.gear = gear
        self.legs = legs or []  # strut top, wheel centre (canvas pixels) and wheel radius
        self.sign = -1.0 if at.mirrored else 1.0
        self.pace = Pace(full_speed=0.5 * at.size[0])

    def frame(
        self, seconds: float, distance: float, calm: float = 1.0, ground: float | None = None,
    ) -> Image.Image:
        """The plane posed now. ``ground`` is 1 on the runway (the gear down, its wheels rolling),
        0 in the air (drawn up), between while it goes up or comes down; ``None`` (not told)
        draws no gear."""

        self.pace.step(seconds, distance)
        turns = {"wing": self.sign * _FLEX * math.sin(2 * math.pi * seconds / 1.7)}
        if "propeller" in self.skin.bones:
            turns["propeller"] = _SPIN * seconds
        for name, radius in self.radii.items():
            turns[name] = -self.sign * abs(distance) / radius
        posed = self.skin.posed(self.skin.worlds(turns))
        if self.gear is None or ground is None or not self.legs:
            return posed
        radius = min(r for _top, _centre, r in self.legs)
        down = max(0.0, min(1.0, ground))
        return landing_gear.drawn(posed, self.gear, self.legs,
                                  -self.sign * abs(distance) / radius, down)


def build(kept: Mapping[str, Any] | None, picture: Image.Image) -> AircraftRig | None:
    if not usable(kept):
        return None
    assert kept is not None
    at = laid(_struts(with_wheels(kept, _gear(kept), "gear")), picture)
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
    subject = kept.get("subject")
    gear = (landing_gear.style_of(picture, subject if isinstance(subject, str) else "")
            if _undrawn(at, picture) else None)
    # A plane drawn without gear gets it drawn in its crayon, and no wheel bone claims the
    # drawing's ink (a wing behind a leg would turn with the wheel).
    wheels = [] if gear is not None else wheel_bones(at, "gear", "body", 40, picture)
    bones.extend(bone for bone, _ in wheels)
    legs: list[tuple[tuple[float, float], tuple[float, float], float]] = []
    rows = np.nonzero(ink_of(picture).any(axis=1))[0]
    floor = float(rows.max()) if rows.size else float(picture.size[1])
    index = 0
    while gear is not None and at.get(f"gear{index}") is not None:
        top, centre, rim = (at.get(f"strut{index}"), at[f"gear{index}"],
                            at.get(f"gear{index}_rim"))
        if top is not None and rim is not None:
            radius = landing_gear.GROW * max(math.dist(centre, rim), 1.0)
            # The wheels are what the plane stands on: a leg reaches below the lowest drawn ink
            # (a wing drawn hanging low), so on the runway the wheels touch the ground.
            legs.append((top, (centre[0], max(centre[1], floor - 0.7 * radius)), radius))
        index += 1
    below = max((c[1] + r - picture.size[1] for _t, c, r in legs), default=0.0)
    skin = Skin(picture, bones, feather=0.02 * height,
                margin=max(0.04 * height, below + 0.03 * height))
    if skin.claimed.get("wing", 0) == 0:
        return None
    radii = {bone.name: radius for bone, radius in wheels if skin.claimed.get(bone.name, 0)}
    shift = skin.margin  # the posed canvas is larger by the margin
    legs = [((t[0] + shift, t[1] + shift), (c[0] + shift, c[1] + shift), r) for t, c, r in legs]
    return AircraftRig(at, skin, radii, gear, legs)
