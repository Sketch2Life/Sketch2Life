"""The things a story names: pictures from the picture library, never drawn here.

A thing is looked up by tag in the library (the subject's own folder, then ``shared``; see
``picture_library``) and fitted to the height the scene wants. A tag the library lacks is reported
missing (``picture_library.missing()``) and the thing is left out: nothing is drawn in code and
nothing is taken from another subject's folder. The painter path that fills such a gap lives in
``painted.PictureStudio``, which saves what it makes into the library.

Painted ones a person approved (``load_reviewed_things``) are pictures on plain paper, cut from it
when loaded; only entries marked ``APPROVED`` whose file is unchanged are used.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

from PIL import Image

from sketch2life.domain.layer_stage import THINGS
from sketch2life.domain.story_video.approved_catalogue import PROPS
from sketch2life.infrastructure.story_video.layers.core.art import cut_subject, paper_mask
from sketch2life.infrastructure.story_video.layers.core.backdrop import (
    approved_entries,
    keep_draft,
)
from sketch2life.infrastructure.story_video.layers.core.picture_library import (
    PictureLibrary,
    current_subject,
)

# Hung in the air; the others stand on the ground.
HANGING: Final = ("hive", "branch")
# The approved prop codes (owner decision G3), and the library tags a code may also be kept under.
_CODES: Final = frozenset({
    "flower", "flower_bush", "puddle", "dry_branch", "white_pebble", "perch_branch", "seaweed",
    "fallen_leaves", "rainbow", "cloud", "raindrops", "market_stall", "ball", "yarn_ball", "chair",
    "fence", "vegetables", "gate", "pupils",
})
_ALSO: Final = {"ball": ("play_ball", "red_ball"), "perch_branch": ("branch",)}
PROP_CODES: Final = PROPS

# code -> (height as a share of the frame's in a medium view, where it belongs): standing on the
# ground, lying on it, on the ground line (a ball), hung over the way, or in the sky.
PROP_PLACE: Final = {
    "flower": (0.2, "stand"), "flower_bush": (0.22, "stand"), "puddle": (0.13, "lie"),
    "dry_branch": (0.14, "lie"), "white_pebble": (0.22, "stand"), "perch_branch": (0.26, "hang"),
    "seaweed": (0.38, "stand"), "fallen_leaves": (0.13, "lie"), "rainbow": (0.34, "sky"),
    "cloud": (0.22, "sky"), "raindrops": (0.32, "sky"), "market_stall": (0.56, "stand"),
    "ball": (0.10, "line"), "yarn_ball": (0.12, "line"), "chair": (0.40, "stand"),
    "fence": (0.26, "stand"), "vegetables": (0.16, "stand"),
    "gate": (0.32, "stand"), "pupils": (0.29, "stand"),
}


# Words of the things that stir by themselves: what grows leans from its foot, what hangs swings
# from its top. A thing built (a stall, a chair, a fence) stands still.
_GROWS: Final = frozenset({"flower", "bush", "seaweed", "grass", "tree", "vegetables", "plant"})
_HANGS: Final = frozenset({"hive", "branch", "balloon", "lantern", "flag", "swing"})
_STIRS: Final = 0.035  # how far the free end goes, of the thing's height
_STIR_SECONDS: Final = 2.8


def stirred(
    picture: Image.Image, at: tuple[int, int], name: str, seconds: float,
) -> tuple[Image.Image, tuple[int, int]]:
    """A supporting thing at this moment and where its picture then goes: a plant leans in the
    air, a hung thing swings; anything else is returned as it is."""

    words = set(name.casefold().replace("_", " ").split())
    hung = bool(words & _HANGS)
    if not hung and not words & _GROWS:
        return picture, at
    high = picture.height
    side = math.ceil(_STIRS * high) + 2
    room = Image.new("RGBA", (picture.width + 2 * side, high))
    room.paste(picture.convert("RGBA"), (side, 0))
    lean = _STIRS * math.sin(2 * math.pi * seconds / _STIR_SECONDS + 0.013 * at[0])
    still = 0 if hung else high  # the row that stays where it is
    moved = room.transform(
        room.size, Image.Transform.AFFINE, (1.0, lean, -lean * still, 0.0, 1.0, 0.0),
        resample=Image.Resampling.BICUBIC,
    )
    return moved, (at[0] - side, at[1])


def prop_code(name: str) -> str | None:
    """The approved code a prop name is, written with spaces or underscores; else nothing. A
    free name ("yellow flower") is no code: only the painter can make that picture.
    """

    code = "_".join(name.casefold().replace("_", " ").split())
    return code if code in _CODES else None


def _tags(name: str) -> tuple[str, ...]:
    code = "_".join(name.casefold().replace("_", " ").split())
    return (code, *_ALSO.get(code, ()))


_art: dict[tuple[str | None, str], Image.Image] = {}


def _library_art(subject: str | None, tag: str) -> Image.Image | None:
    """The tag's picture cropped to its drawing; a miss is not kept, the painter may fill it."""

    kept = _art.get((subject, tag))
    if kept is not None:
        return kept
    found = PictureLibrary(subject=subject).prop(tag)
    box = None if found is None else found.getchannel("A").getbbox()
    if found is None or box is None:
        return None
    if len(_art) >= 96:
        _art.pop(next(iter(_art)))
    kept = _art[(subject, tag)] = found.crop(box)
    return kept


def library_picture(name: str, height: int, width: int | None = None) -> Image.Image | None:
    """The library's picture of the thing, ``height`` pixels tall (RGBA) with its own width, or
    exactly ``width`` wide when that is given; ``None``, reported missing, when the subject's
    folder and ``shared`` have none."""

    subject = current_subject()
    for tag in _tags(name):
        art = _library_art(subject, tag)
        if art is not None:
            wide = width or max(1, round(art.width * height / art.height))
            return art.resize((wide, max(1, height)), Image.Resampling.LANCZOS)
    PictureLibrary(subject=subject).note_missing(f"prop.{_tags(name)[0]}")
    return None


def prop_picture(code: str, height: int) -> Image.Image | None:
    """The library picture of the approved prop ``code``, ``height`` pixels tall (RGBA)."""

    return library_picture(code, height)


def thing_picture(name: str, height: int) -> Image.Image | None:
    """The library picture of a thing a story names, ``height`` pixels tall (RGBA)."""

    return library_picture(name, height)


def perch_picture(width: int, height: int) -> Image.Image | None:
    """The library picture of the branch a bird lands on, in the box given."""

    return library_picture("perch_branch", height, width)


def leaf_sprig(height: int) -> Image.Image | None:
    """The library picture of a stalk of green leaves, for a story that names them."""

    return library_picture("leaf_sprig", height)


def job_prop(name: str, height: int) -> Image.Image | None:
    """The library picture of a thing of a job's story (a fire to put out, a pot on the stove,
    a fire truck), ``height`` pixels tall."""

    return library_picture(name, height)


def add_thing_draft(
    directory: Path, picture_id: str, thing: str, png: bytes, *, provenance: Mapping[str, object]
) -> None:
    """Keep a newly painted thing as a draft, which the engine does not use."""

    keep_draft(directory, picture_id, png, provenance, thing=thing)


def load_reviewed_things(directory: Path) -> dict[str, list[Image.Image]]:
    """The approved painted things of a set, cut from their paper; anything doubtful is left out."""

    found: dict[str, list[Image.Image]] = {}
    for entry, path in approved_entries(directory):
        thing = entry.get("thing")
        if thing not in THINGS:
            continue
        try:
            with Image.open(path) as opened:
                picture = opened.convert("RGB")
        except (OSError, ValueError):
            continue
        art = cut_subject(picture, paper_mask(picture))
        if not art.whole_card:  # nothing to cut out would cover the scene with paper
            found.setdefault(thing, []).append(art.image.convert("RGBA"))
    return found


def things_for(
    found: Mapping[str, Sequence[Image.Image]], key: str
) -> dict[str, Image.Image]:
    """One picture of each thing, the same one for the same ``key``."""

    chosen = {}
    for thing, pictures in found.items():
        if pictures:
            digest = hashlib.sha256(f"{key}/{thing}".encode()).digest()
            chosen[thing] = pictures[int.from_bytes(digest[:4], "big") % len(pictures)]
    return chosen


__all__ = [
    "HANGING", "PROP_CODES", "PROP_PLACE", "add_thing_draft", "job_prop", "leaf_sprig",
    "library_picture", "load_reviewed_things", "perch_picture", "prop_code", "prop_picture",
    "thing_picture", "things_for",
]
