"""How each suggested subject moves as a whole, and what happens around it (FEAT-099 Rev 4).

Only the whole drawing is moved here, so a subject whose movement belongs to one of its parts (the
sails of a windmill, the hands of a clock) stands still until those parts can be moved on their own.
Pure data.
"""

from __future__ import annotations

from typing import Final

_BY_KIND: Final[dict[tuple[str, str], str]] = {
    ("travel", "dust"): (
        "ambulance ant beetle bicycle bus car carriage cat chicken cow crab deer dog dove duck "
        "elephant goat grasshopper horse ladybug owl parrot peacock pig rabbit scooter sparrow "
        "tractor train truck turtle unicorn"
    ),
    ("travel", "leaves"): "caterpillar snail",
    ("float", "sparkles"): "bee butterfly dragon dragonfly fairy firefly",
    ("float", "bubbles"): "dolphin fish octopus seahorse swan whale",
    ("float", "clouds"): "airplane cloud kite rocket",
    ("float", "stars"): "astronaut comet satellite",
    ("sway", "leaves"): "corn flower leaf tree",
    ("sway", "clouds"): "boat",
    ("sway", "none"): "mushroom",
    ("hop", "sparkles"): "bell drum flute guitar maracas piano tambourine trumpet xylophone",
    ("hop", "none"): "ball",
    ("spin", "stars"): "planet",
    ("spin", "none"): "spinning_top",
    (
        "rest",
        "sparkles",
    ): "blocks crown lamp magic_book puzzle rainbow star streetlight sun traffic_light wand",
    ("rest", "stars"): "moon",
    ("rest", "rain"): "lightning puddle raindrop",
    ("rest", "bubbles"): "starfish",
    ("rest", "clouds"): "windmill",
}
PROFILES: Final[dict[str, tuple[str, str]]] = {
    subject: profile for profile, subjects in _BY_KIND.items() for subject in subjects.split()
}
STILL: Final = ("rest", "none")


_FAMILIES: Final[dict[str, str]] = {
    "legs": "cat chicken cow deer dog duck elephant goat horse owl peacock pig rabbit sparrow "
    "turtle unicorn",
    "wheels": "ambulance bicycle bus car carriage scooter tractor train truck",
    "swim": "dolphin fish seahorse whale",
    "wings": "bee butterfly dragon dragonfly fairy firefly",
}
RIG_FAMILIES: Final[dict[str, str]] = {
    subject: family for family, subjects in _FAMILIES.items() for subject in subjects.split()
}


def rig_family_for_subject(subject_id: str | None) -> str | None:
    """Which parts of this subject may move on their own: legs, wheels, swim, wings or none.

    Sails, fan blades and clock hands are not listed: what holds them runs through the circle they
    sweep, so they stay still until a mask can separate them.
    """

    return RIG_FAMILIES.get(subject_id or "")


def profile_for_subject(subject_id: str | None) -> tuple[str, str]:
    """``(movement, effect)`` of a subject named like its drawing guide; anything else stands still.
    """

    return PROFILES.get(subject_id or "", STILL)


__all__ = ["PROFILES", "RIG_FAMILIES", "STILL", "profile_for_subject", "rig_family_for_subject"]
