"""Which place a subject is shown in, and whether it stands on the ground there (FEAT-099 P4).

Pure data.
"""

from __future__ import annotations

from typing import Final

PLACES: Final = (
    "meadow", "road", "garden", "water", "sky", "night", "room", "forest", "farm", "pond",
    "beach", "snow", "mountain",
)
_NO_GROUND: Final = ("water", "sky")


def place_for(effect: str, motion: str, family: str | None) -> str:
    """The place that suits how a subject moves and what happens around it."""

    if family in ("swim", "boat") or effect == "bubbles":
        return "water"
    if effect == "stars":
        return "night"
    if family == "wings" or effect == "leaves":
        return "garden"
    if family == "wheels":
        return "road"
    if effect == "clouds" and motion == "float":
        return "sky"
    if effect == "sparkles" and motion in ("hop", "rest"):
        return "room"
    return "meadow"


def grounded(motion: str, family: str | None, place: str) -> bool:
    """Does the subject stand or roll on the ground, so that it casts a shadow on it?"""

    return (
        place not in _NO_GROUND
        and family not in ("swim", "wings", "boat")
        and motion in ("travel", "rest", "hop", "sway")
    )


__all__ = ["PLACES", "grounded", "place_for"]
