"""Found parts of a drawing as masks, and what the rig is told about them (FEAT-099)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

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


__all__ = [
    "PART_GROW", "REPEAT_AT", "SAME_AT", "PartMask", "agreed", "binary", "cropped", "overlap",
    "part_boxes_from_masks", "without_repeats",
]
