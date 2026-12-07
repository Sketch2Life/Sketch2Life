"""Closed catalogue for generated scenery and props."""

from __future__ import annotations

import re
import unicodedata
from typing import Final

PLACES: Final = (
    "garden", "garden_pond", "garden_path", "meadow", "yard", "tree_branch",
    "sky_clouds", "lake_bottom", "lake_surface", "village_road", "village_market", "classroom",
    "beach", "snowy_field", "mountain_meadow",
)
PROPS: Final = (
    "flower", "flower_bush", "puddle", "dry_branch", "white_pebble", "perch_branch",
    "seaweed", "fallen_leaves", "rainbow", "cloud", "raindrops", "market_stall", "ball",
)
NEVER_PROP_CLASSES: Final = (
    "people", "animals", "vehicles", "text", "brands", "fire", "knives or scissors", "medicine",
)
DEFAULT_PLACE: Final = "meadow"
DEFAULT_PROP: Final = "flower"
# A model-written English direction is read for the first approved place or prop it names. Only the
# code leaves these functions, so no word of the direction can reach a prompt. The first table
# mirrors the story writer's own patterns (``story_writer.kinds``; a test keeps them in step).
_PLACE_PATTERNS: Final = (
    ("lake_bottom", r"lake bottom|bottom of the lake|lakebed|underwater|sandy bottom|lake floor"),
    ("garden_path", r"garden path|path through the garden|path in the garden"),
    ("garden_pond", r"pond"),
    ("garden", r"garden"),
    ("meadow", r"meadow|grassy field|field of grass"),
    ("yard", r"yard|courtyard"),
    ("tree_branch", r"tree branch|branch of a tree|high branch"),
    ("sky_clouds", r"sky|clouds"),
    ("lake_surface", r"lake|water surface|surface of the water"),
    ("village_road", r"village road|road|street|lane"),
    ("village_market", r"market|stalls?"),
    ("classroom", r"classroom|school"),
    ("beach", r"beach|seashore|sandy shore|seaside"),
    ("snowy_field", r"snow|snowy|winter"),
    ("mountain_meadow", r"mountain|mountains|hill|hills"),
)
# Older template and script wording, read only when the writer's patterns name nothing.
_OLDER_PLACE_PATTERNS: Final = (
    ("lake_surface", r"water|sea|ocean|river|stream"),
    ("classroom", r"room|bedroom|kitchen"),
    ("yard", r"farm"),
    ("garden", r"forest|woods|park"),
    ("meadow", r"landscape|field|grass|grassland"),
    ("sky_clouds", r"night|moon|stars"),
)
_PROP_PATTERNS: Final = (
    ("dry_branch", r"dry branch|fallen branch|dry twig|twigs?|sticks?|logs?"),
    ("perch_branch", r"tree branch|branch|perch|bough"),
    ("flower_bush", r"flower bush|bush|shrub|hedge"),
    ("flower", r"flowers?|blossoms?|roses?|sunflowers?|tulips?|daisy|daisies|lily|lilies|orchids?|"
               r"lotus|poppy|poppies|dandelions?"),
    ("puddle", r"puddles?|pool of water"),
    ("white_pebble", r"pebbles?|stones?|rocks?"),
    ("seaweed", r"seaweed|weeds?|reeds?"),
    ("fallen_leaves", r"leaves|leaf"),
    ("rainbow", r"rainbow"),
    ("cloud", r"clouds?"),
    ("raindrops", r"raindrops?|rain|drops"),
    ("market_stall", r"market stalls?|stalls?"),
    ("ball", r"ball|football"),
)


def _normal(value: object) -> str:
    """Lower-case ASCII words with single spaces; anything that is not a string reads as empty."""

    if not isinstance(value, str):
        return ""
    text = unicodedata.normalize("NFKD", value.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(re.findall(r"[a-z0-9]+", text))


def _first_named(words: str, patterns: tuple[tuple[str, str], ...]) -> str | None:
    """The code named first in ``words``; at the same place, the earlier pattern of the table."""

    found = [
        (match.start(), index, code)
        for index, (code, pattern) in enumerate(patterns)
        if (match := re.search(rf"\b(?:{pattern})\b", words))
    ]
    return min(found)[2] if found else None


def nearest_place(value: object) -> str:
    words = _normal(value)
    exact = words.replace(" ", "_")
    if exact in PLACES:
        return exact
    code = _first_named(words, _PLACE_PATTERNS)
    if code == "lake_surface" and _first_named(words, _PLACE_PATTERNS[:1]) is not None:
        return "lake_bottom"
    return code or _first_named(words, _OLDER_PLACE_PATTERNS) or DEFAULT_PLACE


def nearest_prop(value: object) -> str:
    words = _normal(value)
    exact = words.replace(" ", "_")
    if exact in PROPS:
        return exact
    # A colour may stand before a code ("yellow dry_branch").
    for code in sorted(PROPS, key=len, reverse=True):
        if re.search(rf"\b{code.replace('_', ' ')}\b", words):
            return code
    return _first_named(words, _PROP_PATTERNS) or DEFAULT_PROP


def place_description(code: str) -> str:
    if code not in PLACES:
        raise ValueError("UNKNOWN_PLACE_CODE")
    return code.replace("_", " ")


def prop_description(code: str) -> str:
    if code not in PROPS:
        raise ValueError("UNKNOWN_PROP_CODE")
    return code.replace("_", " ")
