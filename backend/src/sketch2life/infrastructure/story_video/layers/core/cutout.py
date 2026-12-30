"""Found part masks made ready to move (FEAT-099 P2).

Each mask is cleaned, every pixel gets one owner (the body lies behind the other parts), a line that
runs through a wheel is left with what it belongs to, and what a moved part uncovers is filled with
the colour around it. Only that fill is not the child's; the rest is the drawing's own pixels.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.parts import PartMask

INK_DISTANCE: Final = 28  # how far from the paper colour a drawn pixel is
_SPECK: Final = 12  # pieces of a mask smaller than this, or than this share of its largest, go
_SPECK_SHARE: Final = 0.04
# From the back to the front: where two masks claim a pixel, the one in front owns it.
_DEPTH: Final = {
    "body": 0, "head": 1, "beak": 2, "tail": 2, "fin": 2, "wing": 3, "leg": 3, "arm": 3, "antenna": 3, "wheel": 4,
}
_AROUND: Final = (1.06, 1.35)  # where a line entering a wheel is looked for (shares of its radius)
_THROUGH: Final = 0.85  # it passes this close to the middle
_ACROSS: Final = 1.6  # and its two ends are this far apart (in radii)
_COVERED: Final = 0.9  # share of the straight way between them that is drawn
_THIN: Final = (14, 0.3)  # a line is at most this wide: pixels, or a share of the wheel's radius
_RING: Final = 2  # pixels
_RING_SHARE: Final = 0.55  # a ring this much covered by the wheel goes on under what hides it
# One mask holding several of these is taken apart; strokes this close are still one piece.
_MOST_CROSSED: Final = 0.25  # of a wheel's round under lines drawn across it
_SCRIBBLED: Final = 0.2  # a scribbled wheel is this much out of round and still whole
_END_SHARE: Final = 0.2  # a column with less of a wheel's height in ink is a loose end
_SPLIT: Final = ("leg", "wheel", "wing", "antenna", "arm")
_SPLIT_SHARE: Final = 0.25
_BRIDGE: Final = 4
_SAME: Final = 0.5  # a piece this far inside the box of another belongs to it
_INSIDE_TYRE: Final = 0.86
_STEP_COLOUR: Final = 40  # a larger step between neighbours is a line, not a colouring
# A joint gap: paper that the lines of two parts close in where they meet, left without colour.
_GAP_AREA: Final = (0.003, 0.03)  # its share of the subject: larger is a face or a wall
_GAP_LINED: Final = 0.6  # this much of its rim is dark line; a gap of the colouring has none
_GAP_OPEN: Final = 0.1  # at most this much of its rim lies off the subject
_GAP_POINTED: Final = 0.6  # it fills less of its box than this; an eye or a window fills more
_GAP_COLOURED: Final = 0.35  # the subject is coloured at least this much, and so is what is around
_LINE_DARK: Final = 110  # a line is darker than this in every channel
# A ground pocket: bare paper under a body between two legs that stand close. Closing the outline
# sealed it at the feet, but it is open to the ground there and is no part of the animal.
_POCKET_AREA: Final = (0.002, 0.08)  # its share of the subject
_POCKET_LOW: Final = 0.45  # it lies wholly below this share of the subject's height
_POCKET_SOLE: Final = 0.10  # and meets the outside within this share of the height above the soles

Colour = tuple[int, int, int]
Box = tuple[int, int, int, int]
_RUN: Final = re.compile(rb"\xff+")


@dataclass(frozen=True, slots=True)
class Component:
    area: int
    box: Box
    centre: tuple[float, float]


def binary(mask: Image.Image) -> Image.Image:
    return mask.convert("L").point([0] * 128 + [255] * 128)


def ink_of(picture: Image.Image, paper: Colour) -> Image.Image:
    """255 on every pixel that is drawn on the paper (and not transparent)."""

    flat = picture.convert("RGB")
    difference = ImageChops.difference(flat, Image.new("RGB", flat.size, paper))
    red, green, blue = difference.split()
    ink = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    ink = ink.point([0] * (INK_DISTANCE + 1) + [255] * (255 - INK_DISTANCE))
    if picture.mode == "RGBA":
        ink = ImageChops.darker(ink, binary(picture.getchannel("A")))
    return ink


def _labelled(mask: Image.Image, *, corners: bool = True) -> list[list[tuple[int, int, int]]]:
    """The runs ``(row, from, to)`` of each connected part of a binary mask."""

    box = mask.getbbox()
    if box is None:
        return []
    cut = mask.crop(box)
    width, height = cut.size
    data = cut.tobytes()
    runs: list[tuple[int, int, int]] = []
    parent: list[int] = []

    def root(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    reach = int(corners)
    above: list[int] = []
    for row in range(height):
        here: list[int] = []
        first = 0
        for found in _RUN.finditer(data[row * width : (row + 1) * width]):
            start, end = found.span()
            index = len(runs)
            runs.append((row + box[1], start + box[0], end + box[0]))
            parent.append(index)
            here.append(index)
            while first < len(above) and runs[above[first]][2] + reach <= start + box[0]:
                first += 1
            for previous in range(first, len(above)):
                other = above[previous]
                if runs[other][1] >= end + box[0] + reach:
                    break
                parent[root(other)] = root(index)
        above = here
    pieces: dict[int, list[tuple[int, int, int]]] = {}
    for index, run in enumerate(runs):
        pieces.setdefault(root(index), []).append(run)
    return list(pieces.values())


def _measured(runs: Sequence[tuple[int, int, int]]) -> Component:
    area = sum(end - start for _row, start, end in runs)
    across = sum((start + end - 1) / 2 * (end - start) for _row, start, end in runs)
    down = sum(row * (end - start) for row, start, end in runs)
    box = (
        min(start for _row, start, _end in runs),
        min(row for row, _start, _end in runs),
        max(end for _row, _start, end in runs),
        max(row for row, _start, _end in runs) + 1,
    )
    return Component(area, box, (across / area, down / area))


def components(mask: Image.Image) -> list[Component]:
    return [_measured(runs) for runs in _labelled(binary(mask))]


def _painted(size: tuple[int, int], runs: Sequence[tuple[int, int, int]]) -> Image.Image:
    mask = Image.new("L", size, 0)
    for row, start, end in runs:
        mask.paste(255, (start, row, end, row + 1))
    return mask


def pieces_of(mask: Image.Image, share: float) -> list[Image.Image]:
    """A mask for every piece at least ``share`` of the largest one."""

    found = [(runs, sum(end - start for _row, start, end in runs))
             for runs in _labelled(binary(mask))]
    least = share * max((area for _runs, area in found), default=0)
    return [_painted(mask.size, runs) for runs, area in found if area >= least]


def _without_specks(mask: Image.Image) -> Image.Image:
    pieces = [(runs, sum(end - start for _r, start, end in runs)) for runs in _labelled(mask)]
    if not pieces:
        return mask
    least = max(_SPECK, _SPECK_SHARE * max(area for _runs, area in pieces))
    kept = Image.new("L", mask.size, 0)
    for runs, area in pieces:
        if area >= least:
            for row, start, end in runs:
                kept.paste(255, (start, row, end, row + 1))
    return kept


def filled_in(mask: Image.Image) -> Image.Image:
    """The mask with everything it encloses."""

    # Outside air connects by edges. Only components that reach the image border can escape.
    width, height = mask.size
    empty = mask.point([255] + [0] * 255)
    outside = mask.point([0] * 128 + [255] + [0] * 127)
    for runs in _labelled(empty, corners=False):
        if any(row in (0, height - 1) or start == 0 or end == width for row, start, end in runs):
            for row, start, end in runs:
                outside.paste(255, (start, row, end, row + 1))
    return ImageChops.invert(outside)


def _disc(size: tuple[int, int], centre: tuple[float, float], radius: float) -> Image.Image:
    mask = Image.new("L", size, 0)
    x, y = centre
    ImageDraw.Draw(mask).ellipse((x - radius, y - radius, x + radius, y + radius), fill=255)
    return mask


def _thickness(ink: Image.Image, at: tuple[float, float], normal: tuple[float, float]) -> int:
    count = 1
    for sign in (1, -1):
        for step in range(1, 40):
            x = round(at[0] + sign * step * normal[0])
            y = round(at[1] + sign * step * normal[1])
            if not (0 <= x < ink.width and 0 <= y < ink.height) or not ink.getpixel((x, y)):
                break
            count += 1
    return count


def crossing_lines(ink: Image.Image, wheel: Box) -> Image.Image:
    """The ink of straight lines that run into a wheel on one side and out on the other.

    A spoke stops at the tyre and a road touches it from outside, so neither is one.
    """

    centre = ((wheel[0] + wheel[2] - 1) / 2, (wheel[1] + wheel[3] - 1) / 2)
    radius = (wheel[2] - wheel[0] + wheel[3] - wheel[1]) / 4
    ring = ImageChops.subtract(
        _disc(ink.size, centre, radius * _AROUND[1]), _disc(ink.size, centre, radius * _AROUND[0])
    )
    ends = [part for part in components(ImageChops.darker(ink, ring)) if part.area >= 6]
    near = ink.filter(ImageFilter.MaxFilter(5))
    found = Image.new("L", ink.size, 0)
    draw = ImageDraw.Draw(found)
    for index, one in enumerate(ends):
        for other in ends[index + 1 :]:
            (ax, ay), (bx, by) = one.centre, other.centre
            length = math.hypot(bx - ax, by - ay)
            if length < _ACROSS * radius:
                continue
            ux, uy = (bx - ax) / length, (by - ay) / length
            if abs((centre[0] - ax) * uy - (centre[1] - ay) * ux) > _THROUGH * radius:
                continue
            steps = int(length)
            drawn = sum(
                near.getpixel((round(ax + ux * step), round(ay + uy * step))) > 0
                for step in range(steps + 1)
            )
            if drawn < _COVERED * (steps + 1):
                continue
            width = min(
                _thickness(ink, one.centre, (-uy, ux)), _thickness(ink, other.centre, (-uy, ux))
            )
            inner = sorted(
                _thickness(ink, (ax + ux * length * at, ay + uy * length * at), (-uy, ux))
                for at in (0.25, 0.4, 0.5, 0.6, 0.75)
            )
            if max(width, inner[len(inner) // 2]) > max(_THIN[0], _THIN[1] * radius):
                continue  # a coloured area, not a line
            draw.line((ax, ay, bx, by), fill=255, width=width + 4)
    inside = _disc(ink.size, centre, radius * _INSIDE_TYRE)
    return ImageChops.darker(ImageChops.darker(found, ink), inside)


def _area(box: Box) -> int:
    return (box[2] - box[0]) * (box[3] - box[1])


def _shared(one: Box, other: Box) -> int:
    return (max(0, min(one[2], other[2]) - max(one[0], other[0]))
            * max(0, min(one[3], other[3]) - max(one[1], other[1])))


def _apart(mask: Image.Image) -> list[Image.Image]:
    """The separate things in one mask. A small gap in a stroke does not separate them, nor does
    a mark inside another (a hub in a tyre).
    """

    box = mask.getbbox()
    window = (max(0, box[0] - _BRIDGE), max(0, box[1] - _BRIDGE),
              min(mask.width, box[2] + _BRIDGE), min(mask.height, box[3] + _BRIDGE))
    wide = mask.crop(window)
    for _ in range(_BRIDGE):
        wide = wide.filter(ImageFilter.MaxFilter(3))
    joined = Image.new("L", mask.size, 0)
    joined.paste(wide, window[:2])
    own: list[Image.Image] = []
    for piece in sorted(
        (ImageChops.darker(piece, mask) for piece in pieces_of(joined, 0.0)),
        key=lambda item: -_area(item.getbbox()),
    ):
        for index, larger in enumerate(own):
            if _shared(piece.getbbox(), larger.getbbox()) >= _SAME * _area(piece.getbbox()):
                own[index] = ImageChops.lighter(larger, piece)
                break
        else:
            own.append(piece)
    least = _SPLIT_SHARE * max(piece.histogram()[255] for piece in own)
    return [piece for piece in own if piece.histogram()[255] >= least]


def _without_ends(mask: Image.Image) -> tuple[int, int, int, int]:
    """The box of ``mask`` less the loose ends of a scribble that stick out of it."""

    left, top, right, bottom = mask.getbbox()
    held = np.asarray(mask.crop((left, top, right, bottom))) > 127
    columns = np.nonzero(held.sum(axis=0) >= _END_SHARE * held.shape[0])[0]
    rows = np.nonzero(held.sum(axis=1) >= _END_SHARE * held.shape[1])[0]
    if not columns.size or not rows.size:
        return left, top, right, bottom
    return (left + int(columns[0]), top + int(rows[0]),
            left + int(columns[-1]) + 1, top + int(rows[-1]) + 1)


def round_of(mask: Image.Image) -> tuple[tuple[float, float], float]:
    """The middle and radius of a wheel, also when one side of it is covered.

    The longer side of its box is the diameter; across the shorter one the circle is placed where
    the mask lies along more of its rim.
    """

    left, top, right, bottom = _without_ends(mask)
    width, height = right - left, bottom - top
    radius = (max(width, height) - 1) / 2
    middle = ((left + right - 1) / 2, (top + bottom - 1) / 2)
    if abs(width - height) <= _SCRIBBLED * max(width, height):
        return middle, (width + height - 2) / 4
    if width > height:
        places = [(middle[0], top + radius), (middle[0], bottom - 1 - radius)]
    else:
        places = [(left + radius, middle[1]), (right - 1 - radius, middle[1])]

    def along_rim(centre: tuple[float, float]) -> int:
        rim = ImageChops.subtract(
            _disc(mask.size, centre, radius + 1), _disc(mask.size, centre, radius - 3)
        )
        return ImageChops.darker(mask, rim).histogram()[255]

    return max(places, key=along_rim), radius


def _covered_by_strokes(mask: Image.Image, ink: Image.Image) -> Image.Image:
    """Where a tyre, a hub or a colouring goes on beneath a stroke that lies over a wheel: ink
    inside the wheel that is not the wheel's, on rings the wheel mostly covers.
    """

    centre, radius = round_of(mask)
    over = ImageChops.darker(ImageChops.subtract(ink, mask), _disc(ink.size, centre, radius))
    found = Image.new("L", ink.size, 0)
    if over.getbbox() is None:
        return found
    window = (max(0, int(centre[0] - radius) - 1), max(0, int(centre[1] - radius) - 1),
              min(ink.width, int(centre[0] + radius) + 3),
              min(ink.height, int(centre[1] + radius) + 3))
    own, other = mask.crop(window), over.crop(window)
    middle = (centre[0] - window[0], centre[1] - window[1])
    inner = 0.0
    while inner <= radius:
        ring = ImageChops.subtract(
            _disc(own.size, middle, inner + _RING), _disc(own.size, middle, inner)
        )
        there = ImageChops.darker(other, ring)
        free = ImageChops.subtract(ring, other).histogram()[255]
        held = ImageChops.darker(own, ring).histogram()[255]
        if there.getbbox() is not None and free and held >= _RING_SHARE * free:
            found.paste(255, window[:2], there)
        inner += _RING
    return found


def claim_strokes(
    subject: Image.Image, found: Sequence[PartMask], paper: Colour, reach: int
) -> list[PartMask]:
    """Each mask grown along the strokes it touches, up to ``reach`` pixels, so that the outline of
    a part goes with it. Only ink nobody holds is taken, and the moving parts take it before the
    body does.
    """

    ink = ink_of(subject, paper)
    masks = []
    for part in found:
        mask = binary(part.mask)
        if mask.size != subject.size:
            mask = mask.resize(subject.size, Image.Resampling.NEAREST)
        masks.append(mask)
    free = ink
    for mask in masks:
        free = ImageChops.subtract(free, mask)
    order = sorted(range(len(masks)), key=lambda index: found[index].concept == "body")
    for _step in range(reach):
        grew = False
        for index in order:
            box = masks[index].getbbox()
            if box is None:
                continue
            window = (max(0, box[0] - 2), max(0, box[1] - 2),
                      min(subject.width, box[2] + 2), min(subject.height, box[3] + 2))
            wider = masks[index].crop(window).filter(ImageFilter.MaxFilter(3))
            more = ImageChops.darker(wider, free.crop(window))
            if more.getbbox() is None:
                continue
            grew = True
            masks[index].paste(255, window[:2], more)
            free.paste(0, window[:2], more)
        if not grew:
            break
    return [
        PartMask(part.concept, mask, part.hidden) for part, mask in zip(found, masks, strict=True)
    ]


def clean_masks(
    subject: Image.Image, found: Sequence[PartMask], paper: Colour
) -> list[PartMask]:
    """The found parts on the subject layer, back to front, none sharing a pixel.

    A wheel keeps its drawn pixels only, so that what shows through it stays still; any other part
    takes what it encloses with it. A mask holding several legs, wheels or wings gives one each.
    """

    solid = binary(subject.getchannel("A"))
    ink = ink_of(subject, paper)
    cleaned: list[PartMask] = []
    for part in found:
        mask = binary(part.mask)
        if mask.size != subject.size:
            mask = mask.resize(subject.size, Image.Resampling.NEAREST)
        mask = _without_specks(ImageChops.darker(mask, solid))
        if mask.getbbox() is None:
            continue
        for one in _apart(mask) if part.concept in _SPLIT else [mask]:
            if part.concept == "wheel":
                crossing = crossing_lines(ink, one.getbbox())
                own = ImageChops.darker(one, ink)
                across = ImageChops.darker(own, crossing)
                if across.histogram()[255] > _MOST_CROSSED * one.histogram()[255]:
                    one = own  # so much of it is no line over the wheel: it is its own scribble
                else:
                    one = ImageChops.subtract(own, crossing)
                if one.getbbox() is None:
                    continue
                beneath = _covered_by_strokes(one, ink)
                cleaned.append(
                    PartMask(part.concept, ImageChops.lighter(one, beneath), beneath)
                )
            else:
                one = ImageChops.darker(filled_in(one), solid)
                cleaned.append(PartMask(part.concept, one))
    # The front claims first; of two at one depth the smaller one lies on the larger.
    cleaned.sort(key=lambda part: (-_DEPTH[part.concept], part.mask.histogram()[255]))
    claimed = Image.new("L", subject.size, 0)
    owned: list[PartMask] = []
    for part in cleaned:
        mask = ImageChops.subtract(part.mask, claimed)
        claimed = ImageChops.lighter(claimed, part.mask)
        if mask.getbbox() is not None:
            owned.append(PartMask(part.concept, mask, part.hidden))
    return owned[::-1]


def _smooth(colours: Image.Image, known: Image.Image) -> Image.Image:
    """Known pixels whose known neighbours have about their colour."""

    steps = Image.new("L", known.size, 0)
    for band in colours.split():
        high = ImageChops.darker(band, known).filter(ImageFilter.MaxFilter(3))
        low = ImageChops.lighter(band, ImageChops.invert(known)).filter(ImageFilter.MinFilter(3))
        steps = ImageChops.lighter(steps, ImageChops.subtract(high, low))
    even = steps.point([255] * (_STEP_COLOUR + 1) + [0] * (255 - _STEP_COLOUR))
    return ImageChops.darker(even, known)


def fill_hidden(base: Image.Image, hole: Image.Image) -> Image.Image:
    """``base`` with the pixels of ``hole`` painted in the colouring around them."""

    bounds = binary(hole).getbbox()
    if bounds is None:
        return base
    reach = 24
    window = (
        max(0, bounds[0] - reach), max(0, bounds[1] - reach),
        min(base.width, bounds[2] + reach), min(base.height, bounds[3] + reach),
    )
    # One empty pixel all round, so that shifting never brings colours in from the other side.
    size = (window[2] - window[0] + 2, window[3] - window[1] + 2)
    colours = Image.new("RGB", size, (0, 0, 0))
    colours.paste(base.crop(window).convert("RGB"), (1, 1))
    wanted = Image.new("L", size, 0)
    wanted.paste(binary(hole).crop(window), (1, 1))
    known = Image.new("L", size, 0)
    known.paste(binary(base.getchannel("A").crop(window)), (1, 1))
    known = ImageChops.subtract(known, wanted)
    even = _smooth(colours, known)
    # Stay clear of lines: beside the hole, the far side of a line can look even.
    rough = ImageChops.subtract(known, even).filter(ImageFilter.MaxFilter(5))
    source = ImageChops.subtract(even, rough)
    if source.getbbox() is None:
        source = even
    if source.getbbox() is None:
        source = known
    if source.getbbox() is None:
        return base
    # Colour travels out of the even colouring, through lines (which keep their own) into the hole.
    open_to = ImageChops.subtract(ImageChops.lighter(wanted, known), source)
    for _ in range(max(size)):
        if ImageChops.darker(open_to, wanted).getbbox() is None:
            break
        moved = False
        for across, down in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            take = ImageChops.darker(open_to, ImageChops.offset(source, across, down))
            if take.getbbox() is None:
                continue
            colours.paste(ImageChops.offset(colours, across, down), (0, 0), take)
            source = ImageChops.lighter(source, take)
            open_to = ImageChops.subtract(open_to, take)
            moved = True
        if not moved:
            break
    reached = ImageChops.darker(wanted, source).crop((1, 1, size[0] - 1, size[1] - 1))
    paint = colours.crop((1, 1, size[0] - 1, size[1] - 1)).convert("RGBA")
    result = base.copy()
    result.paste(paint, window[:2], reached)
    return result


def fill_with_torso_texture(
    base: Image.Image, hole: Image.Image, torso: Image.Image,
) -> Image.Image:
    """Copy intact patches of drawn pigment, keeping the original stroke direction and scale."""
    result = fill_hidden(base, hole)
    bounds = hole.getbbox()
    if bounds is None:
        return result
    # Leave a buffer around the silhouette and the wing cut, including stray outline pixels.
    donors = ImageChops.subtract(binary(torso), hole.filter(ImageFilter.MaxFilter(7)))
    red, green, blue = base.convert("RGB").split()
    light = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(
        [0] * 125 + [255] * 131
    )
    pigment = ImageChops.darker(donors, light)
    preferred = max(8, min(24, round(base.width * .08)))
    # A broad cut may leave only a narrow band of clean pigment at the edge of the body.
    for source, step in ((pigment, preferred), (pigment, 8), (donors, 8)):
        half = step // 2
        centres = source.filter(ImageFilter.MinFilter(2 * (half + 1) + 1))
        region = centres.getbbox()
        if region is not None:
            break
    else:
        return result
    candidates = [
        (x, y)
        for y in range(region[1], region[3], 2)
        for x in range(region[0], region[2], 2)
        if centres.getpixel((x, y))
    ]
    if not candidates:
        return result
    left, top, right, bottom = bounds
    for y in range(top, bottom, step):
        for x in range(left, right, step):
            cell = (x, y, min(x + step, right), min(y + step, bottom))
            coverage = hole.crop(cell)
            if coverage.getbbox() is None:
                continue
            cx, cy = min(
                candidates, key=lambda p: (p[0] - x - half) ** 2 + (p[1] - y - half) ** 2,
            )
            sx, sy = cx - half, cy - half
            patch = base.crop((sx, sy, sx + coverage.width, sy + coverage.height))
            result.paste(patch, (x, y), coverage)
    return result


def joint_gaps(subject: Image.Image, paper: Colour) -> Image.Image:
    """255 on the bare paper that the outlines of two parts close in where the parts meet: the
    pointed piece between a head and a back, or under the root of a tail.

    An eye, a window, a face left bare and the gaps between crayon strokes are none: they are
    round or square, large, or lie in the colouring and not between lines. A drawing that is not
    coloured has none either.
    """

    solid = binary(subject.getchannel("A"))
    found = Image.new("L", subject.size, 0)
    total = solid.histogram()[255]
    if not total:
        return found
    ink = ImageChops.darker(ink_of(subject, paper), solid)
    red, green, blue = subject.convert("RGB").split()
    dark = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(
        [255] * _LINE_DARK + [0] * (256 - _LINE_DARK)
    )
    crayon = ImageChops.subtract(ink, dark)
    if crayon.histogram()[255] < _GAP_COLOURED * total:
        return found
    bare = ImageChops.subtract(solid, ink)
    grain = max(3, round(max(subject.size) / 300) | 1)  # strokes thinner than this join nothing
    opened = bare.filter(ImageFilter.MinFilter(grain)).filter(ImageFilter.MaxFilter(grain))
    light = ImageChops.invert(dark)
    for runs in _labelled(opened, corners=False):
        part = _measured(runs)
        left, top, right, bottom = part.box
        if not _GAP_AREA[0] * total <= part.area <= _GAP_AREA[1] * total:
            continue
        if part.area >= _GAP_POINTED * (right - left) * (bottom - top):
            continue
        reach = 3 * grain
        window = (max(0, left - reach), max(0, top - reach),
                  min(subject.width, right + reach), min(subject.height, bottom + reach))
        piece = _painted(subject.size, runs).crop(window)
        near = piece.filter(ImageFilter.MaxFilter(3))
        rim = ImageChops.subtract(piece.filter(ImageFilter.MaxFilter(2 * grain + 3)), near)
        around = ImageChops.subtract(piece.filter(ImageFilter.MaxFilter(2 * reach + 1)), near)
        size = rim.histogram()[255]
        if ImageChops.darker(rim, dark.crop(window)).histogram()[255] < _GAP_LINED * size:
            continue
        if ImageChops.subtract(rim, solid.crop(window)).histogram()[255] > _GAP_OPEN * size:
            continue
        beside = ImageChops.subtract(
            ImageChops.darker(around, solid.crop(window)), dark.crop(window)
        )
        coloured = ImageChops.darker(beside, crayon.crop(window)).histogram()[255]
        if coloured < _GAP_COLOURED * max(1, beside.histogram()[255]):
            continue
        # out to the lines around it, also over the faint marks the opening left out
        open_to = ImageChops.darker(light.crop(window), solid.crop(window))
        for _ in range(grain + 2):
            piece = ImageChops.darker(piece.filter(ImageFilter.MaxFilter(3)), open_to)
        found.paste(255, window[:2], piece)
    return found


def ground_pockets(subject: Image.Image, paper: Colour) -> Image.Image:
    """255 on the bare paper between two legs of a coloured drawing that is open to the ground.

    The outline of two legs that stand close is closed at the feet when the subject is cut out, and
    the paper between them comes along as if it were body. It shows as a white slit beside every
    leg that moves. Such a piece lies low, is bare, and touches the outside at the soles with no
    line between; an eye, a white belly or a sock is closed in by lines and is none.
    """

    solid = binary(subject.getchannel("A"))
    found = Image.new("L", subject.size, 0)
    bounds = solid.getbbox()
    total = solid.histogram()[255]
    if bounds is None or not total:
        return found
    ink = ImageChops.darker(ink_of(subject, paper), solid)
    red, green, blue = subject.convert("RGB").split()
    dark = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(
        [255] * _LINE_DARK + [0] * (256 - _LINE_DARK)
    )
    if ImageChops.subtract(ink, dark).histogram()[255] < _GAP_COLOURED * total:
        return found  # a drawing that is not coloured: its bare paper is the body
    bare = ImageChops.subtract(solid, ink)
    grain = max(3, round(max(subject.size) / 300) | 1)
    opened = bare.filter(ImageFilter.MinFilter(grain)).filter(ImageFilter.MaxFilter(grain))
    _left, top, _right, bottom = bounds
    tall = bottom - top
    soles = bottom - math.ceil(_POCKET_SOLE * tall)
    outside = ImageChops.invert(solid).filter(ImageFilter.MaxFilter(3))
    outside.paste(0, (0, 0, subject.width, soles))
    # The row under the picture is outside too: a subject cropped at its soles ends there.
    outside.paste(255, (0, subject.height - 1, subject.width, subject.height))
    for runs in _labelled(opened, corners=False):
        part = _measured(runs)
        if not _POCKET_AREA[0] * total <= part.area <= _POCKET_AREA[1] * total:
            continue
        if part.box[1] < top + _POCKET_LOW * tall or part.box[3] < soles:
            continue
        piece = _painted(subject.size, runs)
        mouth = ImageChops.darker(piece, outside).getbbox()
        if mouth is None or mouth[2] - mouth[0] < grain:
            continue
        for _ in range(grain + 2):  # out to the lines around it, over what the opening left out
            piece = ImageChops.darker(piece.filter(ImageFilter.MaxFilter(3)), bare)
        found = ImageChops.lighter(found, piece)
    return found


def without_ground_pockets(subject: Image.Image, paper: Colour) -> Image.Image:
    """The subject without the paper between its legs that is open to the ground."""

    pockets = ground_pockets(subject, paper)
    if pockets.getbbox() is None:
        return subject
    cleared = subject.copy()
    cleared.putalpha(ImageChops.subtract(subject.getchannel("A"), pockets))
    return cleared


def fill_joint_gaps(subject: Image.Image, paper: Colour) -> Image.Image:
    """The subject with its joint gaps coloured like the crayon beside them, so that no paper
    shows between its parts. Only those pixels are not the child's.
    """

    gaps = joint_gaps(subject, paper)
    if gaps.getbbox() is None:
        return subject
    solid = binary(subject.getchannel("A"))
    filled = fill_with_torso_texture(subject, gaps, ImageChops.subtract(solid, gaps))
    # a patch may bring bare paper along: such a pixel takes the colour spread from around instead
    still = ImageChops.darker(gaps, ImageChops.invert(ink_of(filled, paper)))
    if still.getbbox() is not None:
        filled.paste(fill_hidden(subject, gaps), (0, 0), still)
    filled.putalpha(subject.getchannel("A"))
    return filled


__all__ = [
    "INK_DISTANCE", "Component", "binary", "claim_strokes", "clean_masks", "components",
    "crossing_lines", "fill_hidden", "fill_joint_gaps", "fill_with_torso_texture", "filled_in",
    "ground_pockets", "ink_of", "joint_gaps", "pieces_of", "round_of", "without_ground_pockets",
]
