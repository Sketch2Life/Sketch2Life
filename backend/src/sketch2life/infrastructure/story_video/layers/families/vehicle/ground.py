"""A vehicle's cut, clear of the ground the child drew under it.

A child draws a car on a road line with grass below it, and a boat on waves that touch its hull.
The subject's cut keeps those strokes and the paper between them, so the vehicle would carry its
own strip of road, grass or waves through every place. What lies below the bottom edge of the
vehicle's body belongs to the drawn ground, except the wheels, which reach down to it: there only
the wheels are kept. The body and the wheels come from the part cut; nothing is told by which
vehicle it is. Pure code and Pillow.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from PIL import Image, ImageChops, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.art import (
    SubjectArt,
    without_paper_fringe,
)
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask, binary

_EDGE: Final = 0.012  # of the subject's height: a body's stroke edge reaches this far below it
_LEAST_BODY: Final = 0.08  # of the subject's area: a smaller "body" is not the vehicle's body
_KEEP_LEAST: Final = 0.6  # a trim that would leave less of the subject than this is not made


def _body_floor(body: Image.Image, edge: int) -> list[int | None]:
    """Per column, the lowest row of the body (plus its stroke edge); None where it has none."""

    solid = body.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    width, height = solid.size
    pixels = solid.load()
    assert pixels is not None
    floor: list[int | None] = []
    for x in range(width):
        lowest = None
        for y in range(height - 1, -1, -1):
            if pixels[x, y]:
                lowest = y
                break
        floor.append(None if lowest is None else min(height, lowest + 1 + edge))
    return floor


def _filled(floor: list[int | None]) -> list[int] | None:
    """Columns past the body's ends take the floor of its nearest end."""

    previous = next((value for value in floor if value is not None), None)
    if previous is None:
        return None
    filled = []
    for value in floor:
        previous = previous if value is None else value
        filled.append(previous)
    return filled


def clear_of_ground(
    art: SubjectArt, masks: list[PartMask],
) -> tuple[SubjectArt, list[PartMask]]:
    """The vehicle without the drawn ground under it, nor the paper rim its cut took around
    the drawn lines (beside the wheels, under the hull).
    """

    if not any(part.concept == "body" for part in masks):
        return art, masks
    art, masks = _without_ground(art, masks)
    return without_paper_fringe(art, masks)


def _without_ground(
    art: SubjectArt, masks: list[PartMask],
) -> tuple[SubjectArt, list[PartMask]]:
    """The vehicle without the drawn ground under its body, cropped to what is left.

    Below the body's bottom edge only the wheels stay; the masks are cropped with the picture.
    With no body in the cut, or one too small to be the vehicle's, nothing changes.
    """

    if art.whole_card or art.image.mode != "RGBA":
        return art, masks
    alpha = binary(art.image.getchannel("A"))
    area = alpha.histogram()[255]
    body = Image.new("L", art.image.size)
    wheels = Image.new("L", art.image.size)
    for part in masks:
        if part.mask.size != art.image.size:
            return art, masks
        if part.concept == "body":
            body = ImageChops.lighter(body, binary(part.mask))
        elif part.concept == "wheel":
            wheels = ImageChops.lighter(wheels, binary(part.mask))
    if not area or ImageChops.darker(body, alpha).histogram()[255] < _LEAST_BODY * area:
        return art, masks
    floor = _filled(_body_floor(body, max(2, round(_EDGE * art.image.height))))
    if floor is None:
        return art, masks
    below = Image.new("L", art.image.size)
    width, height = art.image.size
    pen = below.load()
    assert pen is not None
    for x, top in enumerate(floor):
        for y in range(top, height):
            pen[x, y] = 255
    dropped = ImageChops.subtract(below, wheels)
    kept = ImageChops.subtract(alpha, dropped)
    if kept.histogram()[255] < _KEEP_LEAST * area:
        return art, masks
    box = kept.getbbox()
    if box is None:
        return art, masks
    image = art.image.copy()
    image.putalpha(ImageChops.darker(image.getchannel("A"), ImageChops.invert(dropped)))
    image = image.crop(box)
    cropped = [
        PartMask(
            part.concept, part.mask.crop(box),
            None if part.hidden is None else part.hidden.crop(box),
        )
        for part in masks
    ]
    return replace(art, image=image), cropped


__all__ = ["clear_of_ground"]
