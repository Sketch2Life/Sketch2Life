"""Moving from one place to the next: the slide and the pan between two pictures."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Final

from PIL import Image, ImageChops, ImageFilter, ImageOps

# Of the width: the strip where one place gives way to another. Narrow, so the two meet at
# one clean upright line and nothing of the one is seen through the other.
_PAN_SOFT: Final = 0.0125
# A thing lower than this share of a walker's height lies flat: the walker goes round it at a
# cut (``SceneEdge.ahead``). One that stands stays in its picture, behind the walker.
FLAT_SHARE: Final = 0.35
_PAN_BAND: Final = 0.03  # of the picture's width: the two places fade into each other


def _quiet_cut(left: Image.Image, right: Image.Image) -> list[int]:
    """Where to change from ``left`` to ``right`` in each row of two pictures of the same strip:
    one path from top to bottom, a pixel aside at most from row to row, where the two are most
    alike, so the change goes round a bush and along grass or sky rather than through anything.
    """

    wide, tall = left.size
    near = ImageChops.difference(left.convert("L"), right.convert("L")).filter(
        ImageFilter.BoxBlur(1)
    )
    cost = list(near.getdata())
    total = cost[:wide]
    steps: list[list[int]] = []
    for row in range(1, tall):
        came: list[int] = []
        nxt: list[int] = []
        for x in range(wide):
            best = min(range(max(0, x - 1), min(wide, x + 2)), key=total.__getitem__)
            came.append(best)
            nxt.append(total[best] + cost[row * wide + x])
        steps.append(came)
        total = nxt
    x = min(range(wide), key=total.__getitem__)
    path = [x]
    for came in reversed(steps):
        x = came[x]
        path.append(x)
    return path[::-1]


def passing(
    old: Image.Image, new: Image.Image, way: int, share: float, *, keep: str = "new",
    steady: bool = False, soft: bool = False,
) -> tuple[Image.Image, Image.Image | None]:
    """The view while the camera goes with a walker from ``old`` to ``new``, which comes in from
    the right (``way`` 1) or the left (-1), and how much of each dot is the picture ``keep``
    ("old" or "new"; None: all of it or none). Each picture moves as a whole and the coming one
    arrives exactly in its place; ``keep`` never leaves its place. Where they meet, the other one
    lies a narrow strip over it and the change from one to the other follows the line where the
    two are most alike, with a few dots of softness: nothing is mirrored or seen twice.
    Only the scenery is passed here: the walker is drawn over it afterwards, whole.
    ``steady``: the two lie that strip over each other all the way (``overlap``), so both go
    at one speed from the first moment to the last and nothing jumps where ``keep`` changes.
    ``soft`` (with ``steady``): the two are different places, so no line in them is alike: one
    gives way to the other at one narrow upright line, and neither is seen through the other.
    """

    width, height = old.size
    moved = round(min(max(share, 0.0), 1.0) * width)
    if moved <= 0:
        return old, None
    if moved >= width:
        return new, None
    band = max(2, round(width * _PAN_BAND))
    seam = width - moved if way > 0 else moved
    lap = min(2 * band, moved, width - moved)
    first, second = (old, new) if way > 0 else (new, old)  # left of the seam, right of it
    left_at = -moved if way > 0 else moved - width  # where each would stand with no overlap
    right_at = seam
    if steady:
        lap = overlap(width, soft)
        moved = round(min(max(share, 0.0), 1.0) * (width - lap))
        if moved <= 0:
            return old, None
        if moved >= width - lap:
            return new, None
        left_at = -moved if way > 0 else moved - (width - lap)
        right_at = start = width - lap - moved if way > 0 else moved
    elif (keep == "old") == (way > 0):  # the right picture is the one that moves over
        right_at -= lap
        start = seam - lap
    else:
        left_at += lap
        start = seam
    picture = Image.new("RGB", (width, height))
    picture.paste(second, (right_at, 0))
    mask = Image.new("L", (width, height), 0)
    mask.paste(255, (0, 0, start, height))
    if lap >= 2:
        strip = (start, 0, start + lap, height)
        on_left = Image.new("RGB", (width, height))
        on_left.paste(first, (left_at, 0))
        if steady and soft:
            row = Image.linear_gradient("L").rotate(270).resize((lap, height))
        else:
            cut = _quiet_cut(on_left.crop(strip), picture.crop(strip))
            # Two views of one place seldom end at the same height: with a walker the change is
            # spread sideways, so a line that steps there slopes instead.
            edge = 12.0 if steady else 2.0
            row = Image.new("L", (lap, height), 0)
            row.putdata([
                round(255 * min(max((cut[y] - x) / (2 * edge) + 0.5, 0.0), 1.0))
                for y in range(height) for x in range(lap)
            ])
        mask.paste(row, (start, 0))
    picture.paste(first.crop((-left_at, 0, -left_at + start + lap, height)), (0, 0),
                  mask.crop((0, 0, start + lap, height)))
    kept_left = (keep == "old") == (way > 0)
    return picture, (mask if kept_left else ImageOps.invert(mask))


def overlap(width: int, soft: bool = False) -> int:
    """How far two pictures lie over each other while one passes ``steady`` to the next
    (``soft``: to another place).
    """

    if soft:
        return min(max(4, round(width * _PAN_SOFT)), width // 2)
    return min(2 * max(2, round(width * _PAN_BAND)), width // 2)


def passed(old: Image.Image, new: Image.Image, way: int, share: float) -> Image.Image:
    """The view while the camera goes with a walker from ``old`` to ``new`` (see ``passing``)."""

    return passing(old, new, way, share)[0]


@dataclass(frozen=True)
class SceneEdge:
    scenery: Image.Image
    centre: tuple[float, float]
    size: tuple[int, int]
    direction: int = 0  # the way a traveller crosses the cut; 0: it stays and the places blend
    resting: bool = False  # a flyer rests on both sides of the cut: it keeps its place through it
    joined: bool = False  # the same place in the same light on both sides: nothing blends
    pan: int = 0  # a flyer flies on while the picture slides to the next one: 1 it comes from
    # the right, -1 from the left, 0 it does not slide
    # A walker stays in the picture and walks on while the whole picture goes by to the next
    # one: nothing blends, and the picture is never left empty.
    ground: bool = False
    span: tuple[float, float] = (0.0, 0.0)  # how long it walks before and after the cut, in ms
    feet: float | None = None  # the ground under the subject there, in pixels from the top
    rain: bool = False  # it rains in this picture
    soft: bool = False  # a walker goes on into another place: the two meet at one narrow line
    wipe: bool = False  # two different places blend at the cut: a sweep of light takes one away
    # A walker goes on through the cut. ``kept``: things both pictures show: one thing, which
    # goes over from its place in the one to its place in the other. ``spots``: each such
    # thing as this picture shows it, and where (it is not in ``scenery``).
    kept: frozenset[str] = frozenset()
    # Things of the picture that is left that lie flat ahead of the walker, on its way. Each
    # stays in ``scenery``, where it lies, and the walker steps round in front of it
    # (``_stepped_round``); ``spots`` of that picture tells where it lies. A thing that stands
    # there stays in the picture too and goes by behind the walker.
    ahead: frozenset[str] = frozenset()
    spots: Mapping[str, tuple[Image.Image, tuple[int, int]]] = field(default_factory=dict)


def slid(old: Image.Image, new: Image.Image, way: int, share: float) -> Image.Image:
    """The view on the way from ``old`` to ``new``, which comes in from the right (``way`` 1) or
    the left (-1): both slide sideways together, and a soft seam joins them.
    """

    share = min(max(share, 0.0), 1.0)
    if share <= 0.0:
        return old
    if share >= 1.0:
        return new
    width, height = old.size
    moved = round(share * width)
    if moved >= width:
        return new
    # The seam's ramp is never wider than what is left of the going picture, so the coming one
    # always reaches the far edge of the frame and comes to rest without a jump.
    feather = min(max(2, width // 16), width - moved)
    picture = Image.new("RGB", old.size)
    shifted = Image.new("RGB", old.size)
    mask = Image.new("L", old.size, 0)
    ramp = Image.linear_gradient("L").rotate(90 if way > 0 else -90, expand=True).resize(
        (feather, height)
    )
    # The coming picture lies a seam's width over the going one, so both are there to mix.
    if way > 0:
        seam = width - moved
        picture.paste(old, (-moved, 0))
        shifted.paste(new, (seam - feather, 0))
        mask.paste(255, (seam, 0, width, height))
        mask.paste(ramp, (seam - feather, 0))
    else:
        seam = moved
        picture.paste(old, (moved, 0))
        shifted.paste(new, (seam + feather - width, 0))
        mask.paste(255, (0, 0, seam, height))
        mask.paste(ramp, (seam, 0))
    picture.paste(shifted, (0, 0), mask)
    return picture
