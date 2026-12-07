"""Where the subject is at each moment of a staged scene, and how large (FEAT-099 Rev 9).

Farther away is smaller and, on the ground, higher up the picture. Positions are shares of the
frame for a subject that looks to the right; the caller mirrors them for one that looks left. A
subject can first wait where it rests and set off later. Pure code.
"""

from __future__ import annotations

import math
from typing import Final

HOME_X: Final = 0.45
_AIR: Final = 0.07  # a flyer or swimmer rests this far over the ground line
_DEEP: Final = 0.12  # how far up the ground the farthest walker stands
SETS_OFF: Final = ("go_to", "land_on", "leave")  # movements away from where it rests
_JOINING: Final = 0.35  # share of a delayed movement spent joining its way

Place = tuple[float, float, float]  # x of the middle, y of the lowest pixel, size (1 = the view's)


def _ease(value: float) -> float:
    value = min(max(value, 0.0), 1.0)
    return value * value * (3 - 2 * value)


def _between(a: Place, b: Place, share: float) -> Place:
    return tuple(start + (end - start) * share for start, end in zip(a, b, strict=True))  # type: ignore[return-value]


def move_at(
    action: str,
    progress: float,
    *,
    grounded: bool,
    ground: float,
    goal: tuple[float, float] | None,
    after: float = 0.0,
    near: bool = False,
) -> Place:
    """The place of the subject ``progress`` (0 to 1) of the way through a scene. It waits at home
    for the share ``after`` of the scene before a movement that takes it away. A ``near`` goal
    stands in front (a painted prop), so the subject arriving there stays large.
    """

    level = ground if grounded else ground - _AIR
    home: Place = (HOME_X, level, 1.0)
    if after > 0 and action in SETS_OFF:
        if progress <= after:
            return home
        share = (progress - after) / (1 - after)
        way = move_at(action, share, grounded=grounded, ground=ground, goal=goal, near=near)
        return _between(home, way, _ease(share / _JOINING))
    high = ground - _DEEP if grounded else level - 0.24
    if action == "enter":
        start = (0.18, ground - _DEEP * 0.6 if grounded else level - 0.2, 0.55)
        return _between(start, home, _ease(progress / 0.45))
    if action == "leave":
        end = (0.82, high, 0.35)
        return _between(home, end, _ease((progress - 0.35) / 0.65))
    if action == "go_to" and goal is not None:
        start = (0.24, level, 0.9)
        low = max(goal[1] + 0.04, ground - _DEEP) if grounded else goal[1] + 0.05
        end = (goal[0], min(low, ground), 0.65 if near else 0.3)
        share = _ease((progress - 0.12) / 0.78)
        x, base, size = _between(start, end, share)
        lift = 0.0 if grounded else 0.08 * math.sin(math.pi * share)
        return x, max(base - lift, 0.2), size
    if action == "land_on" and goal is not None:
        start = (0.2, level if grounded else level - 0.22, 0.75)
        end = (
            (max(goal[0] - 0.22, 0.2), ground, 0.8)
            if grounded
            else (goal[0] - 0.02, min(goal[1] + 0.06, level), 0.65)
        )
        return _between(start, end, _ease(progress / 0.45))
    if action == "cross":
        share = _ease((progress - 0.05) / 0.9)
        x, base, size = _between((0.22, level, 0.9), (0.76, level, 0.9), share)
        if not grounded:
            base -= 0.065 * math.sin(math.pi * share) ** 2
        return x, base, size
    if action == "rise" and not grounded:
        end = (0.55, level - 0.22, 0.82)
        return _between(home, end, _ease((progress - 0.2) / 0.6))
    if action == "descend" and not grounded:
        start = (0.35, level - 0.22, 0.82)
        return _between(start, home, _ease(progress / 0.55))
    return home


__all__ = ["HOME_X", "SETS_OFF", "move_at"]
