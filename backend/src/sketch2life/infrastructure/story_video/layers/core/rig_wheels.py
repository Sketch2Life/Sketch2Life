"""Wheels of a stored rig as joints: each wheel's centre and a point on its rim, so they are laid
on the picture shown like every other joint."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

from sketch2life.infrastructure.story_video.layers.core.rig_drive import Placed, is_point
from sketch2life.infrastructure.story_video.layers.core.rig_skin import Bone, centred


def with_wheels(kept: Mapping[str, Any], wheels: Sequence[Any], prefix: str) -> dict[str, Any]:
    """``kept`` with each well-formed wheel added to its joints."""

    joints = dict(kept.get("joints") or {})
    for index, wheel in enumerate(wheels):
        if not isinstance(wheel, Mapping):
            continue
        centre, radius = wheel.get("centre"), wheel.get("radius")
        if (centre is not None and is_point(centre) and isinstance(radius, int | float)
                and radius > 0):
            joints[f"{prefix}{index}"] = list(centre)
            joints[f"{prefix}{index}_rim"] = [centre[0] + radius, centre[1]]
    return {**kept, "joints": joints}


def wheel_bones(
    at: Placed, prefix: str, parent: str, depth: int, picture: Any = None,
) -> list[tuple[Bone, float]]:
    """A bone for each wheel (turning about its centre) and its radius in pixels."""

    found = []
    index = 0
    while at.get(f"{prefix}{index}") is not None:
        centre, rim = at[f"{prefix}{index}"], at.get(f"{prefix}{index}_rim")
        if rim is not None:
            radius = max(math.dist(centre, rim), 1.0)
            if picture is not None:
                centre = centred(picture, centre, radius)
            # The rim is a circle and is left where it is drawn: a frame drawn across it hides
            # part of it, and turned, that part would show as a gap. The spokes and the hub turn.
            bone = Bone(f"{prefix}{index}", parent, centre, centre, depth + index,
                        weight=0.5, reach=0.8 * radius, like_rim=True)
            found.append((bone, radius))
        index += 1
    return found


def wheels_of(kept: Mapping[str, Any], key: str) -> list[Any]:
    value = kept.get(key)
    return list(value) if isinstance(value, list) else []
