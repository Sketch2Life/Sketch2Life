"""Things the subject uses where the story is told: a home it goes into and food it eats.

A home stands large at the far end of the picture and keeps that place from scene to scene; its
way in (``WayIn``) is written beside its picture or, when it is not, looked for in the picture
(``way_in_seen``), and a subject that goes home walks up to the door and in, step by step up its
ramp. Food is served where the subject pecks, one helping at each stand, and every peck takes a
bite of it. Only the things' pictures are moved, resized and hidden behind the door: nothing is
painted here. Which things are homes or food is told by the words of their codes, so any home
and any food of the catalogue is used this way, not one animal's.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from sketch2life.infrastructure.story_video.layers.core.doorway import (
    Doorway,
    WayIn,
    kind_of,
    way_in_from,
    way_in_seen,
)

HOME_TALL: Final = 0.72  # of the frame's height
HOME_WIDEST: Final = 0.46  # of the frame's width
HOME_WIDEST_GROWN: Final = 0.52  # ... when it is made larger for a subject to go in at its door
HOME_EDGE: Final = 0.0125  # its far side is this far inside the frame
HOME_FOOT: Final = 0.065  # its nearest foot is this far in front of the ground line
HELPING_FOOT: Final = 0.02  # a helping lies this far in front of the ground line
HELPING_TALL: Final = (0.09, 0.17)  # of the frame's height
HELPING_WIDEST: Final = 0.2
BITE: Final = 0.18  # of a helping's first size (its area) that one peck takes
_BEAK_INTO: Final = 0.35  # of a helping's width, from its near edge to the beak
_BITE_MS: Final = 160
_FOOT_ROWS: Final = 0.12  # of the subject's height: where its feet are
_BEAK_COLUMNS: Final = 0.2  # of its width, from its front: where its beak comes down
_FEET_CLEAR: Final = 6  # pixels between a helping and the nearest foot
_GROUND_SHRINK: Final = 0.2  # of its shrinking, done on the ground before the ramp
_HEAD_ROOM: Final = 0.85  # of its height, what has to go under the lintel
_FAR_FOOT: Final = 4  # pixels: its farthest foot stands this far in front of the ground line
_CROUCH_ON_RAMP: Final = 0.5  # the share of the ramp, at its top, over which it crouches
# A thing's feet: what ends in this lower share of it; neighbouring columns of one foot end within
# ``_FOOT_STEP`` pixels of each other, and those within ``_FOOT_SLACK`` of its lowest touch.
_FEET_PART: Final = 0.25
_FOOT_STEP: Final = 6
_FOOT_SLACK: Final = 3
_FOOT_LEAST: Final = 4  # columns


def home_placed(
    picture: Image.Image, way_in: WayIn | None, size: tuple[int, int], ground: float,
    mirrored: bool, goer: tuple[tuple[int, int], float] | None = None,
) -> tuple[Image.Image, tuple[int, int], Doorway | None]:
    """A home's picture as it stands in the frame, its corner and its way in: large, whole in
    the frame, at the end the subject looks to. When the subject that goes in (``goer``: its
    size and the share of its height it can crouch by) would not go under the lintel even
    crouched, the home is made larger, up to as large as stays whole in the frame.
    """

    width, height = size
    tall = round(height * HOME_TALL)
    wide = max(1, round(picture.width * tall / picture.height))
    if wide > width * HOME_WIDEST:
        wide = round(width * HOME_WIDEST)
        tall = max(8, round(picture.height * wide / picture.width))
    if goer is not None and way_in is not None and way_in.door[3] > way_in.door[1]:
        (_goer_wide, goer_tall), crouch = goer
        needed = _HEAD_ROOM * goer_tall * (1.0 - min(max(crouch, 0.0), 0.6)) / 1.05
        door = tall * (way_in.door[3] - way_in.door[1])
        if door < needed:
            most = min(
                height * (ground + HOME_FOOT),  # its roof stays in the picture
                picture.height * width * HOME_WIDEST_GROWN / picture.width,
            )
            grown = min(tall * needed / door, most)
            if grown > tall:
                tall = round(grown)
                wide = max(1, round(picture.width * tall / picture.height))
    art = picture.resize((wide, tall), Image.Resampling.LANCZOS)
    edge = round(width * HOME_EDGE)
    left = edge if mirrored else width - wide - edge
    # Its nearest corner comes forward of the ground line, and every foot of it, the far ones
    # too, stands on or in front of the line the subject walks on: a far leg ending above it
    # stands in the air in front of what the picture shows behind (a fence, bushes).
    top = max(0, round(height * (ground + HOME_FOOT)) - tall)
    feet = ground_contacts(art)
    if feet:
        farthest = min(foot for _left, _right, foot in feet)
        top = max(top, round(height * ground) + _FAR_FOOT - farthest)
    top = min(top, height - tall)  # whole in the frame
    if mirrored:
        art = ImageOps.mirror(art)
    doorway = None
    if way_in is not None:
        def across(share: float) -> float:
            return left + wide * ((1 - share) if mirrored else share)

        x0, y0, x1, y1 = way_in.door
        ends = sorted((across(x0), across(x1)))
        doorway = Doorway(
            (ends[0], top + tall * y0, ends[1], top + tall * y1),
            (across(way_in.ramp[0][0]), top + tall * way_in.ramp[0][1]),
            (across(way_in.ramp[1][0]), top + tall * way_in.ramp[1][1]),
        )
    return art, (left, top), doorway


# ---------------------------------------------------------------------------- going home
def _between(a: tuple[float, float], b: tuple[float, float], share: float) -> tuple[float, float]:
    return a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share


def _way_home(
    start: tuple[float, float], doorway: Doorway, subject: tuple[int, int], crouch: float = 0.0,
) -> tuple[tuple[tuple[float, float], ...], tuple[float, ...]]:
    """The points of the way home (where it sets off, the ramp's foot and top, inside the door)
    and how large the subject is at each: at the sill as large as goes under the lintel once it
    has crouched (``crouch``: the share of its height it can lower its body by bending its legs);
    on the ground it shrinks only a little, the rest as it climbs away up the ramp.
    """

    x0, y0, x1, y1 = doorway.door
    way = -1.0 if doorway.top[0] < start[0] else 1.0
    low = _HEAD_ROOM * subject[1] * (1.0 - min(max(crouch, 0.0), 0.6))
    fits = min(max(1.05 * (y1 - y0) / max(low, 1), 0.3), 1.0)
    below = fits + (1.0 - _GROUND_SHRINK) * (1.0 - fits)
    inside = (
        doorway.top[0] + way * ((x1 - x0) / 2 + 0.5 * subject[0] * fits + 4), doorway.top[1],
    )
    return (start, doorway.foot, doorway.top, inside), (1.0, below, fits, fits)


def _walked_on(length: float, first: float, last: float) -> float:
    """The steps (in the subject's own size) it takes to go ``length`` pixels while it shrinks
    from ``first`` to ``last``: a smaller subject takes smaller steps.
    """

    if abs(first - last) < 1e-6:
        return length / first
    return length * math.log(first / last) / (first - last)


def _gone_on(walked: float, length: float, first: float, last: float) -> float:
    """How far (pixels) along a leg ``walked`` steps take it (the inverse of ``_walked_on``)."""

    if abs(first - last) < 1e-6:
        return walked * first
    return (first * math.exp(walked * (last - first) / length) - first) * length / (last - first)


def home_walk(
    start: tuple[float, float], doorway: Doorway, subject: tuple[int, int], crouch: float = 0.0,
) -> float:
    """How far (pixels of its own size) the subject walks from ``start`` to inside its home."""

    points, sizes = _way_home(start, doorway, subject, crouch)
    return sum(
        _walked_on(math.dist(points[i], points[i + 1]), sizes[i], sizes[i + 1]) for i in range(3)
    )


def gone_home(
    layer: Image.Image, anchor: tuple[float, float], start: tuple[float, float],
    doorway: Doorway, walked: float, subject: tuple[int, int],
    landings: Sequence[float] = (), crouch: float = 0.0,
) -> tuple[Image.Image, tuple[int, int], float]:
    """The subject after ``walked`` pixels (of its own size, as its legs step them) of its way
    home: along the ground to the ramp, up it and in at the door. Smaller, it takes smaller
    steps, so its feet keep to the ground. On the ramp it rises as its feet land
    (``landings``: how far it has walked at each), step by step; what has passed the door's near
    side shows only in the opening. Returns the layer, the corner it is pasted at and how much
    of its shadow is left on the ground.

    ``anchor`` is the point of ``layer`` that stands on the ground (under the subject's middle),
    ``start`` where that point is in the frame when it sets off.
    """

    points, sizes = _way_home(start, doorway, subject, crouch)
    lengths = [math.dist(points[i], points[i + 1]) for i in range(3)]
    steps = [_walked_on(lengths[i], sizes[i], sizes[i + 1]) for i in range(3)]
    left = max(walked, 0.0)
    leg, on = 2, steps[2]
    for index in range(3):
        if left <= steps[index] or index == 2:
            leg, on = index, min(left, steps[index])
            break
        left -= steps[index]
    before = sum(steps[:leg])

    def along(walked_on: float) -> tuple[tuple[float, float], float]:
        length = lengths[leg]
        gone = _gone_on(walked_on, length, sizes[leg], sizes[leg + 1]) if length > 0 else 0.0
        share = min(gone / length, 1.0) if length > 0 else 1.0
        return (
            _between(points[leg], points[leg + 1], share),
            sizes[leg] + (sizes[leg + 1] - sizes[leg]) * share,
        )

    at, scale = along(on)
    if leg == 1 and landings:
        # Up the ramp it rises with each step: level while a foot stands, up while one swings.
        marks = sorted(mark - before for mark in landings if 0.0 < mark - before < steps[1])
        marks = [0.0, *marks, steps[1]]
        low = max(mark for mark in marks if mark <= on)
        high = min((mark for mark in marks if mark > on), default=steps[1])
        share = (on - low) / max(high - low, 1e-6)
        level = low + (high - low) * share * share * (3 - 2 * share)
        at = (at[0], along(level)[0][1])
    # Its shadow lies under it on the ground, and fades as the ramp lifts it off.
    shadow = 1.0 if leg == 0 else (
        1.0 - min(on / steps[1], 1.0) if leg == 1 and steps[1] > 0 else 0.0
    )
    x0, y0, x1, y1 = doorway.door
    way = -1.0 if doorway.top[0] < start[0] else 1.0
    if scale < 0.999:
        layer = layer.convert("RGBa").resize(
            (max(1, round(layer.width * scale)), max(1, round(layer.height * scale))),
            Image.Resampling.LANCZOS,
        ).convert("RGBA")
    corner = (round(at[0] - anchor[0] * scale), round(at[1] - anchor[1] * scale))
    # Past the near side of the door it is seen only through the opening.
    jamb = x1 if way < 0 else x0
    near = round(jamb) - corner[0]
    hidden = (0, 0, min(max(near, 0), layer.width), layer.height) if way < 0 else (
        min(max(near, 0), layer.width), 0, layer.width, layer.height
    )
    if hidden[2] > hidden[0]:
        seen = Image.new("L", layer.size, 255)
        draw = ImageDraw.Draw(seen)
        draw.rectangle((hidden[0], hidden[1], hidden[2] - 1, hidden[3] - 1), fill=0)
        opening = (
            max(round(x0) - corner[0], hidden[0]), round(y0) - corner[1],
            min(round(x1) - corner[0], hidden[2]) - 1, round(y1) - corner[1] - 1,
        )
        if opening[2] >= opening[0] and opening[3] >= opening[1]:
            draw.rectangle(opening, fill=255)
        layer = layer.copy()
        layer.putalpha(ImageChops.multiply(layer.getchannel("A"), seen))
    return layer, corner, shadow


# ------------------------------------------------------------------------------- eating
def ground_contacts(picture: Image.Image) -> list[tuple[int, int, int]]:
    """Where a thing standing on the ground touches it: for each foot (a leg, the end of a ramp,
    the base of a heap) its left and right column and its lowest row, in ``picture``'s pixels.
    A foot is a run of neighbouring columns whose lowest drawn pixel is in the lower part of the
    picture and close to its neighbours'; of a slanting run only its lowest end touches.
    """

    solid = picture.getchannel("A").point(lambda value: 255 if value > 128 else 0)
    bounds = solid.getbbox()
    if bounds is None:
        return []
    tall = bounds[3] - bounds[1]
    low_part = bounds[1] + (1.0 - _FEET_PART) * tall
    flipped = solid.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    bottoms: list[int | None] = []
    for column in range(solid.width):
        strip = flipped.crop((column, 0, column + 1, solid.height)).getbbox()
        bottom = None if strip is None else solid.height - strip[1]
        bottoms.append(bottom if bottom is not None and bottom >= low_part else None)
    feet: list[tuple[int, int, int]] = []
    run: list[tuple[int, int]] = []

    def close() -> None:
        if run:
            lowest = max(bottom for _column, bottom in run)
            touching = [column for column, bottom in run if bottom >= lowest - _FOOT_SLACK]
            if len(run) >= _FOOT_LEAST:  # not a sliver of a leg's slanting outline
                feet.append((min(touching), max(touching) + 1, lowest))
        run.clear()

    for column, bottom in enumerate(bottoms):
        if bottom is None or (run and abs(bottom - run[-1][1]) > _FOOT_STEP):
            close()
        if bottom is not None:
            run.append((column, bottom))
    close()
    return feet


def home_crouch(
    start: tuple[float, float], doorway: Doorway, walked: float, subject: tuple[int, int],
    crouch: float,
) -> float:
    """How far down (0 standing, 1 as low as ``crouch`` lets it) a subject that can bend its legs
    holds its body at this point of its way home: it lowers itself over the upper part of the
    ramp, when the opening ahead is lower than it stands, and goes in crouched.
    """

    if crouch <= 0:
        return 0.0
    points, sizes = _way_home(start, doorway, subject, crouch)
    if doorway.door[3] - doorway.door[1] >= _HEAD_ROOM * subject[1] * sizes[2]:
        return 0.0  # it walks in standing
    lengths = [math.dist(points[i], points[i + 1]) for i in range(3)]
    steps = [_walked_on(lengths[i], sizes[i], sizes[i + 1]) for i in range(3)]
    begin = steps[0] + (1.0 - _CROUCH_ON_RAMP) * steps[1]
    share = min(max((walked - begin) / max(_CROUCH_ON_RAMP * steps[1], 1e-6), 0.0), 1.0)
    return share * share * (3 - 2 * share)


def beak_tip(
    layer: Image.Image, corner: tuple[int, int], facing_left: bool,
) -> tuple[float, float] | None:
    """Where the beak is in the frame: the lowest point of the subject's front end."""

    alpha = layer.getchannel("A").point(lambda value: 255 if value > 96 else 0)
    box = alpha.getbbox()
    if box is None:
        return None
    reach = max(2, round((box[2] - box[0]) * _BEAK_COLUMNS))
    columns = (box[0], box[0] + reach) if facing_left else (box[2] - reach, box[2])
    front = alpha.crop((columns[0], box[1], columns[1], box[3])).getbbox()
    if front is None:
        return None
    lowest = alpha.crop((columns[0], box[1] + front[3] - 2, columns[1], box[1] + front[3]))
    row = lowest.getbbox()
    middle = columns[0] + ((row[0] + row[2]) / 2 if row else reach / 2)
    return corner[0] + middle, corner[1] + box[1] + front[3]


def front_foot(
    layer: Image.Image, corner: tuple[int, int], facing_left: bool,
) -> float | None:
    """How far across the frame the front of the subject's feet is."""

    alpha = layer.getchannel("A")
    box = alpha.getbbox()
    if box is None:
        return None
    low = box[3] - max(1, round(_FOOT_ROWS * (box[3] - box[1])))
    # Not the beak, which is down at the ground too while it pecks.
    head = round((_BEAK_COLUMNS + 0.08) * (box[2] - box[0]))
    columns = (box[0] + head, box[2]) if facing_left else (box[0], box[2] - head)
    feet = alpha.crop((columns[0], low, columns[1], box[3])).getbbox()
    if feet is None:
        return None
    return corner[0] + columns[0] + (feet[0] if facing_left else feet[2])


def helping(
    picture: Image.Image, tip: tuple[float, float], foot: float | None,
    size: tuple[int, int], ground: float, mirrored: bool,
) -> tuple[Image.Image, tuple[int, int]]:
    """One helping of a food's picture and its corner: under the beak, tall enough to be
    reached by it, in front of the ground line and wholly clear of the feet.
    """

    width, height = size
    solid = picture.getchannel("A").point(lambda value: 255 if value > 128 else 0)
    box = solid.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5)).getbbox()
    art = picture.crop(box) if box else picture
    base = round(height * (ground + HELPING_FOOT))
    tall = min(max(base - tip[1] + 10, height * HELPING_TALL[0]), height * HELPING_TALL[1])
    wide = art.width * tall / art.height
    most = width * HELPING_WIDEST
    if wide > most:
        tall, wide = tall * most / wide, most
    art = art.resize((max(1, round(wide)), max(1, round(tall))), Image.Resampling.LANCZOS)
    if mirrored:
        art = ImageOps.mirror(art)
    # The beak comes down in its near third; it lies on from there, away from the feet.
    ahead = -1 if mirrored else 1
    near = tip[0] - ahead * art.width * _BEAK_INTO
    if foot is not None and (near - foot) * ahead < _FEET_CLEAR:
        near = foot + ahead * _FEET_CLEAR
    left = round(near - art.width if mirrored else near)
    left = min(max(left, 0), width - art.width)
    return art, (left, base - art.height)


def shares_left(pecks: int) -> list[float]:
    """How large (a share of its width and height) a helping is before its first peck and after
    each one: every peck takes the same small bite (``BITE`` of its area), so a few pecks leave
    most of it, as a few grains are eaten from a heap.
    """

    return [math.sqrt(max(1.0 - BITE * count, 0.0)) for count in range(pecks + 1)]


def left_at(eaten: Sequence[tuple[float, float]], ms: float) -> float:
    """How much of a helping is there at this moment: ``eaten`` lists (when, how much is left
    from then on), the first one being how much the scene begins with.
    """

    share = eaten[0][1]
    for when, left in eaten[1:]:
        if ms < when:
            break
        share += (left - share) * min((ms - when) / _BITE_MS, 1.0)
    return share


def eaten_down(
    picture: Image.Image, corner: tuple[int, int], share: float, mirrored: bool = False,
) -> tuple[Image.Image, tuple[int, int]] | None:
    """A helping with ``share`` of it left: smaller towards its near edge, the side the subject
    stands on. The beak comes down between that edge and ``_BEAK_INTO`` of the way across (less
    where the helping keeps clear of the feet), so it stays over what is left.
    """

    if share <= 0.03:
        return None
    if share >= 0.999:
        return picture, corner
    wide, tall = max(1, round(picture.width * share)), max(1, round(picture.height * share))
    small = picture.resize((wide, tall), Image.Resampling.LANCZOS)
    under_beak = 1.0 if mirrored else 0.0
    return small, (
        corner[0] + round((picture.width - wide) * under_beak), corner[1] + picture.height - tall,
    )


__all__ = [
    "BITE", "Doorway", "WayIn", "beak_tip", "eaten_down", "front_foot", "gone_home",
    "ground_contacts", "helping", "home_crouch", "home_placed", "home_walk", "kind_of", "left_at",
    "shares_left", "way_in_from", "way_in_seen",
]
