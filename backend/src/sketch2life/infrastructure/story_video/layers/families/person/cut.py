"""A person's cut: shut where the cut left small holes, and clear of the ground the child drew.

A cut can leave a small see-through hole inside the person, where pale crayon (a cheek, a white
coat) lies far from any outline: the place behind would show through the face. A hole that the
person's own drawing closes all round and that is small against the person is shut again with
the drawing's own colours (a gap between an arm and the body is far larger and stays open).

A child draws a person standing on a grass line, a tuft of grass or a road stroke beside each
shoe. The subject's cut keeps those strokes and the paper between the legs, so the person would
carry a strip of grass through every place, also across a wooden floor. Below the lowest edge of
the person's upper body (body, arms, head) only the legs reach down to the ground: there only
the legs are kept, a little widened so the shoes and the leg's stroke edge stay (to the sides and
up, not down into the grass under a shoe). The parts come
from the part cut; nothing is told by which person it is. Pure code and Pillow.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt, drawn_strokes
from sketch2life.infrastructure.story_video.layers.core.cutout import _labelled, _painted
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask, binary

_EDGE: Final = 0.012  # of the subject's height: the upper body's stroke edge reaches this far below
_SHOE: Final = 0.025  # of the subject's height: a leg is widened by this, for its shoe and stroke
_LEAST_UPPER: Final = 0.15  # of the subject's area: a smaller upper body is not a person's
_KEEP_LEAST: Final = 0.7  # a trim that would leave less of the subject than this is not made
_UPPER: Final = ("body", "arm", "head")
_HOLE_MOST: Final = 0.01  # of the subject's area: a hole this small inside it is the cut's, shut
_SOLE: Final = 0.002  # of the subject's height: the widened legs reach this far below a leg's foot
_LEG_SIDE: Final = 0.5  # of a leg's width: how far to each side a leg takes the strokes it lies on
_LEG_INSIDE: Final = 0.6  # of a leg's width: paper this narrow between its own lines is the leg's
_LEG_ROWS: Final = 0.6  # a leg found well covers this much of the rows from the hem to its foot
_LEG_DRAWN: Final = 0.3  # and this much of what it covers there is drawn lines, not paper
_RIM: Final = 0.012  # of the cut's smaller side: bare paper this deep at its edge is peeled off
_PAPER: Final = 205  # a dot at least this light in every channel ...
_PAPER_GREY: Final = 30  # ... and this near to grey is bare paper, not crayon
_RIM_MOST: Final = 0.2  # of the subject: more pale edge than this is drawn so, and is kept
_HEAD_ROWS: Final = 0.22  # of the subject's height: the head, where hair strands leave paper wedges
_HAIR_NEAR: Final = 9  # a wedge lies this near (pixels) the dark hair strands that frame it
_WEDGES_MOST: Final = 0.05  # of the subject: more paper than this is the person's own (a pale face)


def _above_soles(legs: Image.Image, reach: int, margin: int) -> Image.Image:
    """Everything above the legs' feet: per column, down to the lowest leg row within ``reach``
    columns either side (plus ``margin``). Grass drawn under a shoe is not part of the shoe.
    """

    width, height = legs.size
    lowest = []
    for x in range(width):
        box = legs.crop((x, 0, x + 1, height)).getbbox()
        lowest.append(-1 if box is None else box[3] - 1)
    half = reach // 2
    above = Image.new("L", legs.size)
    pen = ImageDraw.Draw(above)
    for x in range(width):
        bottom = max(lowest[max(0, x - half):x + half + 1])
        if bottom >= 0:
            pen.line((x, 0, x, min(height - 1, bottom + margin)), fill=255)
    return above


def _reaching_strokes(
    art: SubjectArt, legs: list[PartMask], floor: list[int], reach: int, margin: int,
) -> list[PartMask]:
    """Each leg grown to the drawn lines it lies on below the upper body.

    A part cut often finds a leg only roughly: a shoe, or the paper between a leg's two lines,
    while the leg's own crayon lines lie beside it. Below the upper body each leg takes the drawn
    strokes that touch it (crayon, ink, a line darker than the paper), to its sides by half its
    width, never past the middle to the other leg nor below the feet, and the narrow paper
    between its own lines. A leg found well keeps what it had.
    """

    import numpy as np

    from sketch2life.infrastructure.story_video.layers.core.cutout import _labelled, _painted

    width, height = art.image.size
    alpha = np.asarray(binary(art.image.getchannel("A"))) > 0
    below = np.zeros_like(alpha)
    for x, top in enumerate(floor):
        below[top:, x] = True
    lines = alpha & below & drawn_strokes(art.image)
    strokes = Image.fromarray(np.where(lines, 255, 0).astype(np.uint8), "L")
    pieces = [np.asarray(_painted(strokes.size, runs)) > 0 for runs in _labelled(strokes)]
    boxes = [leg.mask.getbbox() for leg in legs]
    order = sorted(
        (i for i, box in enumerate(boxes) if box is not None),
        key=lambda i: (boxes[i][0] + boxes[i][2]),  # type: ignore[index]
    )
    split: dict[int, tuple[int, int]] = {}
    for rank, i in enumerate(order):
        left_end, right_end = 0, width
        if rank > 0:
            other = boxes[order[rank - 1]]
            assert other is not None and boxes[i] is not None
            left_end = (other[2] + boxes[i][0]) // 2  # type: ignore[index]
        if rank < len(order) - 1:
            other = boxes[order[rank + 1]]
            assert other is not None and boxes[i] is not None
            right_end = (boxes[i][2] + other[0]) // 2  # type: ignore[index]
        split[i] = (left_end, right_end)
    grown = []
    for i, leg in enumerate(legs):
        box = boxes[i]
        if box is None:
            grown.append(leg)
            continue
        left, _top, right, bottom = box
        side = round((right - left) * _LEG_SIDE)
        lo, hi = split[i]
        band = np.zeros_like(alpha)
        band[:bottom + margin + 1, max(lo, left - side):min(hi, right + side)] = True
        held = (np.asarray(binary(leg.mask)) > 0) & alpha & below
        hem = min(floor[left:right])
        rows = np.flatnonzero(held.any(axis=1)).size / max(1, bottom - hem)
        drawn = (held & lines).sum() / max(1, held.sum())
        if not held.any() or (rows >= _LEG_ROWS and drawn >= _LEG_DRAWN):
            grown.append(leg)  # found well (or not below the body at all): it keeps what it had
            continue
        own = np.asarray(binary(leg.mask)) > 0
        near = np.asarray(binary(leg.mask).filter(ImageFilter.MaxFilter(7))) > 0
        taken = np.zeros_like(alpha)
        for piece in pieces:
            if (piece & near).any():
                taken |= piece
        # never below the leg's own feet, taken across the whole band it may reach
        feet = np.asarray(_above_soles(binary(leg.mask), 2 * side + 1, margin)) > 0
        taken &= band & feet
        inside = np.zeros_like(alpha)
        most = max(2, round(_LEG_INSIDE * (right - left)))
        for y in np.flatnonzero(taken.any(axis=1)):
            xs = np.flatnonzero(taken[y])
            for gap in np.flatnonzero(np.diff(xs) > 1):
                start, end = xs[gap] + 1, xs[gap + 1]
                if end - start <= most:
                    inside[y, start:end] = True
        mask = own | taken | (inside & alpha)
        grown.append(PartMask(
            leg.concept, Image.fromarray(np.where(mask, 255, 0).astype(np.uint8), "L"),
            leg.hidden,
        ))
    return grown


def _floor(upper: Image.Image, edge: int) -> list[int] | None:
    """Per column, the row below the lowest of the upper body (plus its stroke edge); a column
    past its ends takes the floor of the nearest end. None when there is no upper body.
    """

    solid = upper.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    width, height = solid.size
    pixels = solid.load()
    assert pixels is not None
    floor: list[int | None] = []
    for x in range(width):
        lowest = next((y for y in range(height - 1, -1, -1) if pixels[x, y]), None)
        floor.append(None if lowest is None else min(height, lowest + 1 + edge))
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
    """The person without the drawn ground under the upper body, cropped to what is left.

    Below the upper body only the legs (widened for the shoes) stay; the masks are cropped with
    the picture. With no legs, no upper body, or one too small to be a person's, nothing changes;
    nor when the trim would take too much of the drawing.
    """

    if art.whole_card or art.image.mode != "RGBA":
        return art, masks
    alpha = binary(art.image.getchannel("A"))
    area = alpha.histogram()[255]
    upper = Image.new("L", art.image.size)
    legs = Image.new("L", art.image.size)
    for part in masks:
        if part.mask.size != art.image.size:
            return art, masks
        if part.concept in _UPPER:
            upper = ImageChops.lighter(upper, binary(part.mask))
        elif part.concept == "leg":
            legs = ImageChops.lighter(legs, binary(part.mask))
    if not area or legs.getbbox() is None:
        return art, masks
    if ImageChops.darker(upper, alpha).histogram()[255] < _LEAST_UPPER * area:
        return art, masks
    height = art.image.height
    floor = _floor(upper, max(2, round(_EDGE * height)))
    if floor is None:
        return art, masks
    reach = max(3, round(_SHOE * height)) | 1
    margin = max(1, round(_SOLE * height))
    found = [part for part in masks if part.concept == "leg"]
    reached = iter(_reaching_strokes(art, found, floor, reach, margin))
    grown = [next(reached) if part.concept == "leg" else part for part in masks]
    legs = Image.new("L", art.image.size)
    for part in grown:
        if part.concept == "leg":
            legs = ImageChops.lighter(legs, binary(part.mask))
    # Widened to the sides and up for the shoes and the stroke edge, not down into the grass.
    legs = ImageChops.darker(
        legs.filter(ImageFilter.MaxFilter(reach)),
        _above_soles(legs, reach, margin),
    )
    below = Image.new("L", art.image.size)
    pen = below.load()
    assert pen is not None
    for x, top in enumerate(floor):
        for y in range(top, height):
            pen[x, y] = 255
    dropped = ImageChops.subtract(below, legs)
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
        for part in grown
    ]
    return replace(art, image=image), cropped


def small_holes_shut(art: SubjectArt) -> SubjectArt:
    """``art`` with every see-through hole that it closes all round and that is small against
    it made solid again, in the colours of the drawing there.
    """

    if art.whole_card or art.image.mode != "RGBA":
        return art
    alpha = binary(art.image.getchannel("A"))
    area = alpha.histogram()[255]
    if not area:
        return art
    framed = Image.new("L", (alpha.width + 2, alpha.height + 2))
    framed.paste(alpha, (1, 1))
    ImageDraw.floodfill(framed, (0, 0), 128)
    holes = framed.crop((1, 1, alpha.width + 1, alpha.height + 1)).point(
        lambda value: 255 if value == 0 else 0
    )
    if holes.getbbox() is None:
        return art
    shut = Image.new("L", alpha.size)
    for runs in _labelled(holes):
        piece = _painted(alpha.size, runs)
        if piece.histogram()[255] <= _HOLE_MOST * area:
            shut = ImageChops.lighter(shut, piece)
    if shut.getbbox() is None:
        return art
    image = art.image.copy()
    image.putalpha(ImageChops.lighter(image.getchannel("A"), shut))
    return replace(art, image=image)


def without_paper_rim(
    art: SubjectArt, masks: list[PartMask],
) -> tuple[SubjectArt, list[PartMask]]:
    """``art`` and ``masks`` without the bare paper a cut leaves round the drawn lines: over a
    picture it shows as a white halo that walks with the person. Only paper at the edge goes,
    ring by ring and no deeper than ``_RIM``; pale crayon inside the lines stays.
    """

    if art.whole_card or art.image.mode != "RGBA":
        return art, masks
    alpha = binary(art.image.getchannel("A"))
    area = alpha.histogram()[255]
    if not area:
        return art, masks
    red, green, blue = art.image.convert("RGB").split()
    lightest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    darkest = ImageChops.darker(ImageChops.darker(red, green), blue)
    paper = ImageChops.darker(
        darkest.point(lambda value: 255 if value >= _PAPER else 0),
        ImageChops.subtract(lightest, darkest).point(
            lambda value: 255 if value <= _PAPER_GREY else 0
        ),
    )
    kept = alpha
    for _ in range(max(2, round(min(alpha.size) * _RIM))):
        ring = ImageChops.subtract(kept, kept.filter(ImageFilter.MinFilter(3)))
        peeled = ImageChops.darker(ring, paper)
        if peeled.getbbox() is None:
            break
        kept = ImageChops.subtract(kept, peeled)
    left = kept.histogram()[255]
    if left == area or left < (1 - _RIM_MOST) * area:
        return art, masks
    image = art.image.copy()
    image.putalpha(ImageChops.darker(image.getchannel("A"), kept))
    trimmed = [
        replace(part, mask=ImageChops.darker(part.mask, kept))
        if part.mask.size == kept.size else part
        for part in masks
    ]
    return replace(art, image=image), trimmed


def without_hair_paper(
    art: SubjectArt, masks: list[PartMask],
) -> tuple[SubjectArt, list[PartMask]]:
    """``art`` without the bare paper that lies in wedges between the hair strands at the top of
    the head: the cut fills the gaps between strands that reach out, and the paper there shows as
    ragged white patches over the picture. Only paper at the head, near dark strands and joined
    to the outside, goes; a pale face or cheek, shut in by its own outline, stays."""

    if art.whole_card or art.image.mode != "RGBA":
        return art, masks
    rgba = np.asarray(art.image, np.uint8)
    inside = rgba[..., 3] > 127
    rows = np.flatnonzero(inside.any(axis=1))
    area = int(inside.sum())
    if rows.size == 0 or not area:
        return art, masks
    top, height = int(rows[0]), int(rows[-1] - rows[0] + 1)
    rgb = rgba[..., :3].astype(np.int16)
    lightest, darkest = rgb.max(axis=2), rgb.min(axis=2)
    paper = (darkest >= _PAPER) & (lightest - darkest <= _PAPER_GREY) & inside
    dark = Image.fromarray(((lightest < 110) & inside).astype(np.uint8) * 255)
    framed = np.asarray(dark.filter(ImageFilter.MaxFilter(2 * _HAIR_NEAR + 1))) > 0
    head = np.zeros_like(inside)
    head[top:top + max(1, round(_HEAD_ROWS * height))] = True
    wedges = paper & framed & head
    grown = np.asarray(Image.fromarray((~inside).astype(np.uint8) * 255).filter(
        ImageFilter.MaxFilter(5))) > 0
    reached = wedges & grown
    while True:  # the wedges that run on from the outside, step by step
        wider = np.asarray(Image.fromarray(reached.astype(np.uint8) * 255).filter(
            ImageFilter.MaxFilter(3))) > 0
        more = wider & wedges
        if (more == reached).all():
            break
        reached = more
    if not reached.any() or reached.sum() > _WEDGES_MOST * area:
        return art, masks
    gone = np.asarray(Image.fromarray(reached.astype(np.uint8) * 255).filter(
        ImageFilter.MaxFilter(3))) > 0
    kept = Image.fromarray((inside & ~gone).astype(np.uint8) * 255)
    image = art.image.copy()
    image.putalpha(ImageChops.darker(image.getchannel("A"), kept))
    trimmed = [
        replace(part, mask=ImageChops.darker(part.mask, kept))
        if part.mask.size == kept.size else part
        for part in masks
    ]
    return replace(art, image=image), trimmed


def person_cut(art: SubjectArt, masks: list[PartMask]) -> tuple[SubjectArt, list[PartMask]]:
    """A person's cut, its small holes shut, clear of the drawn ground, of the paper rim and of
    the paper wedges between the hair strands."""

    return without_hair_paper(*without_paper_rim(*clear_of_ground(small_holes_shut(art), masks)))


__all__ = [
    "clear_of_ground", "person_cut", "small_holes_shut", "without_hair_paper", "without_paper_rim",
]
