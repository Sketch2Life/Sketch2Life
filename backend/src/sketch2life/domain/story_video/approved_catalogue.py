"""Closed catalogue for generated scenery and props."""

from __future__ import annotations

import re
import unicodedata
from typing import Final

PLACES: Final = (
    "garden", "garden_pond", "garden_path", "meadow", "yard", "tree_branch",
    "sky_clouds", "lake_bottom", "lake_surface", "village_road", "village_market", "classroom",
    "beach", "snowy_field", "mountain_meadow",
    "living_room", "kitchen", "stream", "airport", "hospital_room",
    "police_station", "fire_station", "parking_lot",
)
PROPS: Final = (
    "flower", "flower_bush", "puddle", "dry_branch", "white_pebble", "perch_branch",
    "seaweed", "fallen_leaves", "rainbow", "cloud", "raindrops", "market_stall", "ball",
    "yarn_ball", "chair", "fence", "vegetables",
)
# Props that only a picture shows (painted, or taken from the picture library): the engine has no
# code drawing of them and the story writer is not offered them.
PICTURE_PROPS: Final = ("chicken_coop", "rice_pile", "lost_child")
NEVER_PROP_CLASSES: Final = (
    "people", "animals", "vehicles", "text", "brands", "fire", "knives or scissors", "medicine",
)
# Codes of pictures that exist in ``picture_library/<subject>/`` or ``shared/`` for the story being
# rendered, registered by the READY-script loader after it has checked the files are there. An exact
# code of the library is never read as another place or prop (``pond`` is not ``garden_pond``).
_LIBRARY_PLACES: Final[set[str]] = set()
_LIBRARY_PROPS: Final[set[str]] = set()


def register_library_tags(places: tuple[str, ...] = (), props: tuple[str, ...] = ()) -> None:
    """Make these library codes exact place and prop codes (see ``nearest_place``)."""

    _LIBRARY_PLACES.update(places)
    _LIBRARY_PROPS.update(props)


def is_library_place(code: object) -> bool:
    """A place code the READY-script loader registered: a library picture exists for it."""

    return isinstance(code, str) and code.strip() in _LIBRARY_PLACES


def is_library_prop(code: object) -> bool:
    """A prop code the READY-script loader registered: a library picture exists for it."""

    return isinstance(code, str) and code.strip() in _LIBRARY_PROPS


def clear_library_tags() -> None:
    _LIBRARY_PLACES.clear()
    _LIBRARY_PROPS.clear()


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
    ("police_station", r"police station|police|police post"),
    ("fire_station", r"fire station|firehouse|fire house"),
    ("parking_lot", r"parking lot|car park|parking"),
    ("village_road", r"village road|road|street|lane"),
    ("village_market", r"market|stalls?"),
    ("classroom", r"classroom|school"),
    ("beach", r"beach|seashore|sandy shore|seaside"),
    ("snowy_field", r"snow|snowy|winter"),
    ("mountain_meadow", r"mountain|mountains|hill|hills"),
    ("living_room", r"living room|sitting room|indoors"),
    ("kitchen", r"kitchen"),
    ("hospital_room", r"hospital|clinic"),
    ("airport", r"airport|runway"),
    ("stream", r"stream|brook|creek"),
)
# Older template and script wording, read only when the writer's patterns name nothing.
_OLDER_PLACE_PATTERNS: Final = (
    ("lake_surface", r"water|sea|ocean|river"),
    ("classroom", r"room|bedroom"),
    ("yard", r"farm"),
    ("garden", r"forest|woods|park"),
    ("meadow", r"landscape|field|grass|grassland"),
    ("sky_clouds", r"night|moon|stars"),
)
_PROP_PATTERNS: Final = (
    ("chicken_coop", r"chicken coops?|hen coops?|coops?|hen houses?|chicken houses?"),
    ("rice_pile", r"rice piles?|(?:pile|heap) of rice|rice grains?|grains of rice"),
    ("lost_child", r"lost (?:child|boy|girl|kid)"),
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
    ("yarn_ball", r"yarn ball|yarn"),
    ("chair", r"chairs?|stool"),
    ("fence", r"fences?"),
    ("vegetables", r"vegetables?|veggies"),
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
    if exact in PLACES or exact in _LIBRARY_PLACES:
        return exact
    code = _first_named(words, _PLACE_PATTERNS)
    if code == "lake_surface" and _first_named(words, _PLACE_PATTERNS[:1]) is not None:
        return "lake_bottom"
    return code or _first_named(words, _OLDER_PLACE_PATTERNS) or DEFAULT_PLACE


def nearest_prop(value: object) -> str:
    words = _normal(value)
    exact = words.replace(" ", "_")
    codes = PROPS + PICTURE_PROPS
    if exact in codes or exact in _LIBRARY_PROPS:
        return exact
    # A colour may stand before a code ("yellow dry_branch").
    for code in sorted(codes, key=len, reverse=True):
        if re.search(rf"\b{code.replace('_', ' ')}\b", words):
            return code
    return _first_named(words, _PROP_PATTERNS) or DEFAULT_PROP


def place_description(code: str) -> str:
    if code not in PLACES and code not in _LIBRARY_PLACES:
        raise ValueError("UNKNOWN_PLACE_CODE")
    return code.replace("_", " ")


def prop_description(code: str) -> str:
    if code not in PROPS + PICTURE_PROPS and code not in _LIBRARY_PROPS:
        raise ValueError("UNKNOWN_PROP_CODE")
    return code.replace("_", " ")
