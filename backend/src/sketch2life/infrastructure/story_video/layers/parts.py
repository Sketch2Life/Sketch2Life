"""Found parts of a drawing as masks, and what the rig is told about them (FEAT-099)."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from PIL import Image, ImageChops

from sketch2life.domain.layer_rig import PART_CONCEPTS
from sketch2life.domain.layer_scene import Box

PART_GROW = 5  # a box this many pixels wider keeps the edge of a stroke with its part
SAME_AT = 0.5  # two masks overlapping this much are of the same piece
REPEAT_AT = 0.8  # a mask this far inside another of its kind says the same thing again


@dataclass(frozen=True, slots=True)
class PartMask:
    concept: str  # one of ``PART_CONCEPTS``
    mask: Image.Image  # "L", 255 on the pixels of this piece, the size of the drawing
    hidden: Image.Image | None = None  # pixels of the piece that another stroke lies over


def binary(mask: Image.Image) -> Image.Image:
    return mask.convert("L").point([0] * 128 + [255] * 128)


def overlap(one: Image.Image, other: Image.Image) -> float:
    """Intersection over union of two binary masks."""

    either = ImageChops.lighter(one, other).histogram()[255]
    return ImageChops.darker(one, other).histogram()[255] / either if either else 0.0


def agreed(by_name: Sequence[PartMask], by_box: Sequence[PartMask]) -> list[PartMask]:
    """The box masks that a mask asked by name confirms."""

    return [
        part for part in by_box
        if any(
            other.concept == part.concept
            and overlap(binary(part.mask), binary(other.mask)) >= SAME_AT
            for other in by_name
        )
    ]


def without_repeats(found: Sequence[PartMask]) -> list[PartMask]:
    """The masks without those that say again what an earlier one of their kind says."""

    kept: list[tuple[PartMask, Image.Image, int]] = []
    for part in found:
        one = binary(part.mask)
        area = one.histogram()[255]
        if not any(
            other.concept == part.concept
            and ImageChops.darker(one, seen).histogram()[255] >= REPEAT_AT * min(area, size)
            for other, seen, size in kept
        ):
            kept.append((part, one, area))
    return [part for part, _mask, _area in kept]


def cropped(found: Sequence[PartMask], frame: tuple[int, int, int, int]) -> list[PartMask]:
    """The masks of a whole drawing cut to ``frame``, the subject's box."""

    return [PartMask(part.concept, part.mask.crop(frame)) for part in found]


def part_boxes_from_masks(
    found: Sequence[PartMask], frame: tuple[int, int, int, int], grow: int = PART_GROW
) -> dict[str, tuple[Box, ...]]:
    """Each mask's box as shares of ``frame`` (the subject's box), under the rig's part names."""

    left, top, right, bottom = frame
    width, height = right - left, bottom - top
    parts: dict[str, list[Box]] = {}
    for part in found:
        box = part.mask.getbbox()
        name = PART_CONCEPTS.get(part.concept)
        if box is None or name is None:
            continue
        parts.setdefault(name, []).append(
            (
                max(0.0, (box[0] - grow - left) / width),
                max(0.0, (box[1] - grow - top) / height),
                min(1.0, (box[2] + grow - left) / width),
                min(1.0, (box[3] + grow - top) / height),
            )
        )
    return {name: tuple(boxes) for name, boxes in parts.items()}


# A plant has no moving parts, so nothing cuts it; what a child is shown on it is read from its
# outline alone: a narrow trunk or stem below, a wide crown or flower head above.
_PLANT_ROWS: Final = 160  # the outline is read at this many rows at most
_NARROW: Final = 0.45  # a trunk row is at most this share of the widest row
_TRUNK_NAMES: Final = ("thân cây", "thân", "vỏ cây", "vỏ")
_CROWN_NAMES: Final = ("tán lá", "tán cây", "tán", "lá", "lá cây")
_STEM_NAMES: Final = ("thân hoa", "thân", "thân cây", "cuống hoa", "cuống")
_HEAD_NAMES: Final = ("cánh hoa", "cánh", "hoa", "bông hoa")


def plant_part_in(phrase: str, parts: Sequence[str]) -> str | None:
    """Resolve a single plant part mentioned by a feature phrase."""

    words = re.findall(r"[^\W_]+", unicodedata.normalize("NFC", phrase).casefold())
    text = " ".join(words)
    groups = [
        names for names in (_TRUNK_NAMES, _CROWN_NAMES, _STEM_NAMES, _HEAD_NAMES)
        if names[0] in parts
    ]
    # A compound name owns its words: "hoa" in "thân hoa" is part of the stem name.
    names = {name: group[0] for group in groups for name in group if name in parts}
    pattern = "|".join(map(re.escape, sorted(names, key=len, reverse=True)))
    if not pattern:
        return None
    matches = [
        name for match in re.finditer(rf"\b(?:{pattern})\b", text)
        if (name := match.group()) not in {"cánh", "hoa", "bông hoa"}
    ]
    if len({names[match] for match in matches}) != 1:
        return None
    return max(matches, key=len)


def _runs(row: Sequence[int]) -> list[tuple[int, int]]:
    runs, start = [], None
    for x, value in enumerate(row):
        if value and start is None:
            start = x
        elif not value and start is not None:
            runs.append((start, x))
            start = None
    if start is not None:
        runs.append((start, len(row)))
    return runs


def plant_part_boxes(art: Image.Image, *, flower: bool) -> dict[str, tuple[Box, ...]]:
    """Where the trunk and the crown of a cut-out tree are (the stem and the head of a flower), as
    shares of the picture, under every name a script may call them. Nothing when the outline is
    not plainly one narrow upright piece under a wide one: a wrong place is worse than none.
    """

    if art.mode != "RGBA":
        return {}
    alpha = art.getchannel("A")
    width, height = alpha.size
    scale = min(1.0, _PLANT_ROWS / height)
    small = binary(alpha.resize(
        (max(1, round(width * scale)), max(1, round(height * scale))), Image.Resampling.BILINEAR
    ))
    box = small.getbbox()
    if box is None:
        return {}
    left, top, right, bottom = box
    tall, wide = bottom - top, right - left
    if tall < 24 or wide < 12:
        return {}
    data, across = small.tobytes(), small.width
    rows = [_runs(data[y * across + left:y * across + right]) for y in range(top, bottom)]
    if flower:
        # Ignore isolated one-pixel flecks alongside a substantive crayon stroke.
        rows = [[(a, b) for a, b in runs if b - a > 1] or runs for runs in rows]
    spans = [(runs[0][0], runs[-1][1]) if runs else (0, 0) for runs in rows]
    widths = [end - start for start, end in spans]
    widest = max(widths)
    narrow = _NARROW * widest
    # The foot may flare (roots, a mound of earth): a few wide rows at the very bottom are passed.
    foot = tall
    while foot > tall - max(1, round(0.08 * tall)) and widths[foot - 1] > narrow:
        foot -= 1
    stem_limit = narrow
    if flower:
        tip = sorted(widths[max(0, foot - max(3, round(0.05 * tall))):foot])
        stem_limit = min(narrow, 1.8 * tip[len(tip) // 2])
    trunk_top = foot
    while trunk_top > 0 and 0 < widths[trunk_top - 1] <= stem_limit:
        trunk_top -= 1
    trunk = range(trunk_top, foot)
    first_wide = next((y for y in range(trunk_top) if widths[y] > narrow), None)
    # A flower's leaves can hide all but a short section of the stem at the foot.
    if first_wide is None or len(trunk) < (0.07 if flower else 0.15) * tall:
        return {}
    crown_end = first_wide
    while crown_end < trunk_top and widths[crown_end] > narrow:
        crown_end += 1
    crown = range(0, crown_end)
    if len(crown) < 0.2 * tall or (not flower and trunk_top - crown_end > 0.15 * tall):
        return {}
    if sum(len(rows[y]) == 1 for y in trunk) < 0.9 * len(trunk):
        return {}  # two trunks, or a fence of stalks
    centres = sorted((spans[y][0] + spans[y][1]) / 2 for y in trunk)
    trunk_width = sorted(widths[y] for y in trunk)[len(trunk) // 2]
    crown_left = min(spans[y][0] for y in crown if widths[y])
    crown_right = max(spans[y][1] for y in crown if widths[y])
    crown_width = crown_right - crown_left
    middle = centres[len(centres) // 2]
    if (
        crown_width < 2 * trunk_width
        or centres[-1] - centres[0] > 0.25 * widest
        or not crown_left + 0.15 * crown_width <= middle <= crown_right - 0.15 * crown_width
    ):
        return {}

    def share(rows_of: range, start: int, end: int) -> Box:
        return (
            max(0.0, (left + start - 1) / small.width),
            max(0.0, (top + rows_of.start - 1) / small.height),
            min(1.0, (left + end + 1) / small.width),
            min(1.0, (top + rows_of.stop + 1) / small.height),
        )

    # The trunk's own rows: a low branch or a stray mark beside it does not widen its box.
    own = [
        y for y in trunk
        if widths[y] <= (1.4 if flower else 1.25) * trunk_width
        and abs((spans[y][0] + spans[y][1]) / 2 - middle) <= trunk_width
    ]
    if len(own) < 0.7 * len(trunk):
        return {}
    lower = share(
        range(own[0], own[-1] + 1), min(spans[y][0] for y in own), max(spans[y][1] for y in own)
    )
    upper = share(crown, crown_left, crown_right)
    lower_names, upper_names = (
        (_STEM_NAMES, _HEAD_NAMES) if flower else (_TRUNK_NAMES, _CROWN_NAMES)
    )
    return {
        **dict.fromkeys(lower_names, (lower,)),
        **dict.fromkeys(upper_names, (upper,)),
    }


__all__ = [
    "PART_GROW", "REPEAT_AT", "SAME_AT", "PartMask", "agreed", "binary", "cropped", "overlap",
    "part_boxes_from_masks", "plant_part_boxes", "plant_part_in", "without_repeats",
]
