"""Movement and narrated objects on a boat or at its bank."""

from __future__ import annotations

import itertools
import math
import random
import re
import zlib
from functools import lru_cache
from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from sketch2life.infrastructure.story_video.layers.core.crayon import crayon
from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary
from sketch2life.infrastructure.story_video.layers.core.render_shared import Rect, _ease
from sketch2life.infrastructure.story_video.layers.families.vehicle.landing_gear import _pencil
from sketch2life.infrastructure.story_video.layers.families.vehicle.rigging import above_hull_point
from sketch2life.infrastructure.story_video.layers.families.vehicle.stick_people import stick_person

_DOCK = re.compile(r"\b(bến|cầu tàu|dock|pier|wharf|jetty)\b")
_PEOPLE = re.compile(r"\b(người|hành khách|people|passengers?|crew|sailors?)\b")
_GATE = re.compile(r"\b(sân bay|đỗ|đậu|airport|parked)\b")
_CARGO = re.compile(r"\b(hàng|thùng|cargo|boxes|crates?|freight)\b")


def cargo_of(words: str) -> tuple[bool, bool, bool]:
    return bool(_DOCK.search(words)), bool(_PEOPLE.search(words)), bool(_CARGO.search(words))


def has_sail(image: Image.Image) -> bool:
    """Find a broad, tapering sail above the hull, with room for a mast or flag."""
    alpha = image.getchannel("A")
    point = above_hull_point(alpha)
    if point is None:
        return False
    ink = np.asarray(alpha) > 110
    height, width = ink.shape
    y = round(point[1] * height)
    upper = ink[round(.16 * height):y]
    middle = ink[y:round(.69 * height)]
    if not upper.size or not middle.size:
        return False
    return bool(middle.sum(axis=1).max() > max(.22 * width, 1.25 * upper.sum(axis=1).mean()))


def wind_in_sail(layer: Image.Image, seconds: float, amount: float) -> Image.Image:
    """Belly the sail and flick its flag, keeping the hull in place."""
    width, height = layer.size
    if not amount or height < 8:
        return layer
    pad = max(2, round(width * .045))
    rows = [*range(0, height, 6), height]
    def offset(y: int) -> float:
        above = max(0.0, 1 - y / (.74 * height))
        gust = math.sin(math.tau * (seconds * 1.15 + y / height * .5))
        return above * pad * amount * gust
    mesh = []
    for top, bottom in zip(rows, rows[1:], strict=False):
        a, b = -pad - offset(top), -pad - offset(bottom)
        mesh.append(((0, top, width + 2 * pad, bottom),
                     (a, top, b, bottom, b + width + 2 * pad, bottom,
                      a + width + 2 * pad, top)))
    return layer.transform((width + 2 * pad, height), Image.Transform.MESH, mesh,
                           Image.Resampling.BICUBIC)


def smoke(picture: Image.Image, point: tuple[float, float], seconds: float, left: bool) -> None:
    """A stream of small crayon puffs fading above the funnel."""
    unit = picture.height / 720
    x, y = point
    draw = ImageDraw.Draw(picture, "RGBA")
    for index in range(5):
        age = (seconds * .87 + index / 5) % 1
        cx = x + (1 if left else -1) * 62 * age * unit
        cy = y - 56 * age * unit
        radius = (5 + 17 * age) * unit
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius),
                     fill=(111, 110, 119, round(140 * (1 - age))))


def plume(picture: Image.Image, point: tuple[float, float], seconds: float, left: bool) -> None:
    """A train's smoke: crayon puffs that leave the funnel, drift back and up and fade away for
    good: each swells as it goes and is gone (alpha 0) before it starts again at the funnel."""
    unit = picture.height / 720
    x, y = point
    layer = Image.new("RGBA", picture.size)
    draw = ImageDraw.Draw(layer)
    count = 7
    for index in range(count):
        age = (seconds * .6 + index / count) % 1
        cx = x + (1 if left else -1) * 150 * age * unit
        cy = y - 34 * age * unit - 24 * age * age * unit
        radius = (6 + 20 * age) * unit
        alpha = round(170 * min(1.0, age * 8) * (1 - age) ** 1.4)
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius),
                     fill=(111, 110, 119, alpha))
    if picture.mode == "RGBA":
        picture.alpha_composite(layer)
    else:
        picture.paste(layer, (0, 0), layer)


def steam(
    picture: Image.Image, point: tuple[float, float], amount: float, left: bool,
    age: float = 0.0,
) -> None:
    """A burst of grey-white crayon steam out of the funnel as the whistle blows (``amount`` 0-1, the
    whistle's ``age`` in seconds): a fresh cloud leaves the funnel every third of a second,
    swells, and is carried back (``left``: to the right) and up as it fades, so the burst is
    plain to see and trails away behind the train."""

    unit = picture.height / 720
    x, y = point
    layer = Image.new("RGBA", picture.size)
    back = 1 if left else -1
    life = 1.0  # seconds a puff lasts
    pulse = 0.14
    # A jet: round white puffs, each ringed in a pale grey crayon, shoot up out of the funnel in a
    # thin column that leans back, swell as they rise and thin away at the top.
    for index in range(8):
        born = age - index * pulse
        if born < 0:
            continue
        share = born / life
        if share >= 1.0:
            continue
        radius = (11 + 28 * share) * unit
        cx = x + back * ((26 + 70 * share * share) * unit + 0.9 * radius)
        cy = y - (10 + 190 * share) * unit
        fade = min(1.0, share * 8) * (1 - share) ** 0.6 * min(1.0, amount * 2)
        alpha = round(255 * min(1.0, 1.6 * fade))
        # A crayon cloud, not a circle: a few lumps, a pale inside and a grey wavering edge.
        lumps = random.Random(index * 7 + 3)
        mask = Image.new("L", picture.size, 0)
        mdraw = ImageDraw.Draw(mask)
        for dx, dy, scale in ((0, 0, 1.0), (-.7, .3, .62), (.7, .25, .66), (.15, -.65, .6),
                              (-.2, .7, .55)):
            jx, jy = lumps.uniform(-.12, .12), lumps.uniform(-.12, .12)
            r = radius * scale * lumps.uniform(.9, 1.1)
            mx, my = cx + (dx + jx) * radius, cy + (dy + jy) * radius
            mdraw.ellipse((mx - r, my - r, mx + r, my + r), fill=255)
        edge = ImageChops.subtract(
            mask.filter(ImageFilter.MaxFilter(max(3, 2 * round(1.1 * unit) + 1))), mask)
        layer.paste((226, 228, 232, alpha), (0, 0), mask.point(lambda v, a=alpha: v * a // 255))
        layer.paste((120, 122, 130, alpha), (0, 0), edge.point(lambda v, a=alpha: v * a // 255))
    layer = layer.filter(ImageFilter.GaussianBlur(0.6 * unit))
    if picture.mode == "RGBA":
        picture.alpha_composite(layer)
    else:
        picture.paste(layer, (0, 0), layer)


def _sprite(
    picture: Image.Image, tag: str, at: tuple[float, float], tall: float,
) -> None:
    """The boat library's picture of ``tag`` standing with its foot at ``at``: reported missing
    (and left out) when the library has none."""

    library = PictureLibrary(subject="boat")
    sprite = library.prop(tag)
    if sprite is None:
        library.note_missing(f"prop.{tag}")
        return
    height = max(4, round(tall))
    sprite = sprite.resize(
        (max(4, round(sprite.width * height / sprite.height)), height), Image.Resampling.LANCZOS,
    )
    corner = (round(at[0] - sprite.width / 2), round(at[1] - height))
    if picture.mode == "RGBA":
        picture.alpha_composite(sprite.convert("RGBA"), corner)
    else:  # the frame under it is no RGBA picture (alpha_composite refuses it)
        sprite = sprite.convert("RGBA")
        picture.paste(sprite, corner, sprite)


def _load(picture: Image.Image, at: tuple[float, float], unit: float,
          people: bool, boxes: bool, *, ahead: int = 1, travelled: float = 0.0,
          moving: bool = False, seconds: float = 0.0) -> None:
    x, y = at
    if boxes:
        _sprite(picture, "cargo", (x + 14 * unit, y), 30 * unit)
    if people:
        # Two children, a small skeleton each: they walk with their feet planted, swing
        # their arms, and stand with a small sway.
        stick_person(picture, (x - 36 * unit, y), 44 * unit, ahead=ahead, travelled=travelled,
                     moving=moving, seconds=seconds, who=0)
        stick_person(picture, (x - 6 * unit, y), 47 * unit, ahead=ahead,
                     travelled=travelled + 9 * unit, moving=moving, seconds=seconds, who=1)


# Of the plane's height: how tall one who climbs its steps is. A plane that stands at the airport
# is shown small, and one a seventh of it is a dot nobody sees.
_CLIMBER = 0.25


def boarding_of(words: str) -> bool:
    """Do the words tell people getting on or off a plane that stands at the airport?"""

    return bool(_PEOPLE.search(words) and _GATE.search(words))


_DOOR_AT: Final = 0.29  # of the plane's length from its nose: the door, ahead of the wing
_STAIR_RUN: Final = 1.05  # how far the steps go along for what they rise
_STEP_INK: Final = (74, 84, 112)
_STEP_FILL: Final = (248, 206, 98)  # the yellow of an airport's steps
_DOORWAY: Final = (64, 78, 116)  # the dark of the cabin seen through the open door
_DOOR_EDGE: Final = (38, 118, 200)  # its frame, in the blue crayon of a drawn plane


@lru_cache(maxsize=16)
def _doorway(half: int, high: int, tall: int) -> Image.Image:
    """A plane's open door in crayon: the dark of the cabin in a rounded blue frame."""

    pad = max(4, round(0.08 * tall))
    sheet = Image.new("RGBA", (2 * half + 2 * pad, high + 2 * pad), (0, 0, 0, 0))
    round_ = 0.7 * half
    left, top, right, bottom = pad, pad, pad + 2 * half, pad + high
    arc = [(left + round_ * (1 - math.cos(math.pi / 2 * step / 4)),
            top + round_ * (1 - math.sin(math.pi / 2 * step / 4))) for step in range(5)]
    frame = [(left, bottom), *arc,
             *[(2 * pad + 2 * half - x, y) for x, y in reversed(arc)], (right, bottom)]
    crayon(sheet, frame, _DOORWAY, max(0.6, 0.022 * tall), seed=zlib.crc32(b"doorway"))
    _pencil(sheet, frame, _DOOR_EDGE, max(2.4, 0.06 * tall),
            random.Random(zlib.crc32(b"doorway")), closed=True)
    return sheet


def _fuselage(body: Image.Image, column: int) -> tuple[float, float] | None:
    """The top and the belly of a plane's body about one column of its layer: the first solid
    run from above (what hangs under it there, a wheel or a wing, is another run)."""

    alpha = np.asarray(body.getchannel("A")) > 90
    found = []
    for at in range(column - 4, column + 5, 2):
        if not 0 <= at < alpha.shape[1]:
            continue
        rows = np.flatnonzero(alpha[:, at])
        if rows.size == 0:
            continue
        top = int(rows[0])
        gaps = np.flatnonzero(~alpha[top:, at])
        found.append((top, top + int(gaps[0]) - 1 if gaps.size else int(rows[-1])))
    if not found:
        return None
    return float(np.median([top for top, _ in found])), float(np.median([low for _, low in found]))


@lru_cache(maxsize=16)
def _airstairs(rise: int, half: int, tall: int, nose_left: bool) -> tuple[Image.Image, int, int]:
    """Boarding steps in crayon, wheeled up to a plane's door: their picture, and where the
    middle of the door's sill is in it. They come down toward the plane's nose, clear of its
    wing, from a small landing at the door; ``tall`` is the height of the people who climb."""

    run = round(_STAIR_RUN * rise)
    rail = round(0.5 * tall)
    pad = max(6, round(0.12 * tall))
    size = (2 * half + run + 2 * pad, rise + rail + 2 * pad)
    sheet = Image.new("RGBA", size, (0, 0, 0, 0))
    # Drawn for a nose that points left: the landing on the right, the foot on the left.
    level, right = pad + rail, size[0] - pad
    left, floor = right - 2 * half, pad + rail + rise
    foot = left - run
    count = max(4, min(9, round(rise / max(6.0, 0.17 * tall))))
    steps: list[tuple[float, float]] = [(left, level)]
    for step in range(count):
        low = level + rise * (step + 1) / count
        steps.append((left - run * step / count, low))
        steps.append((left - run * (step + 1) / count, low))
    wheel = max(3.0, 0.08 * tall)
    under = floor - 1.3 * wheel  # the bottom of its side, which stands on small wheels
    body = [(right, level), *steps[:-1], (foot, under), (right, under)]
    crayon(sheet, body, _STEP_FILL, max(0.6, 0.022 * tall), seed=zlib.crc32(b"airstairs"))
    draw = ImageDraw.Draw(sheet)
    chance = random.Random(zlib.crc32(b"airstairs"))
    wide = max(2.2, 0.055 * tall)
    for x in (right - 0.6 * half, foot + 0.25 * run):
        draw.ellipse((x - wheel, floor - 2 * wheel, x + wheel, floor), fill=(52, 58, 80, 255))
        draw.ellipse((x - 0.35 * wheel, floor - 1.35 * wheel, x + 0.35 * wheel,
                      floor - 0.65 * wheel), fill=(206, 211, 224, 255))
    _pencil(sheet, body, _STEP_INK, wide, chance, closed=True)
    hand: list[tuple[float, float]] = [
        (right, level - rail), (left, level - rail), (foot, under - rail)]
    _pencil(sheet, hand, _STEP_INK, wide, chance)
    for x, y in ((right, level), (left, level), (left - 0.5 * run, level + 0.5 * rise),
                 (foot, under)):
        _pencil(sheet, [(x, y - rail), (x, y)], _STEP_INK, 0.8 * wide, chance, passes=2)
    middle = round((left + right) / 2)
    if not nose_left:
        return ImageOps.mirror(sheet), size[0] - 1 - middle, level
    return sheet, middle, level


def boarding_party(
    picture: Image.Image, shown: Rect, *, left: bool, stairs: float = 1.0, walk: float = 0.0,
    seconds: float = 0.0, body: Image.Image | None = None, corner: tuple[int, int] = (0, 0),
    ground: float | None = None,
) -> None:
    """A plane parked on the apron is boarded: its door stands open ahead of the wing, steps are
    wheeled up to it (``stairs`` 0-1: how far they have come) and two people climb them and go
    in (``walk`` 0-1). ``body`` is the plane's layer pasted at ``corner`` (its door is found on
    it), ``ground`` the line its wheels stand on."""

    near, top, far, bottom = shown
    wide, high = far - near, bottom - top
    floor = bottom if ground is None else ground
    sign = -1.0 if left else 1.0  # the way its nose points: the steps come down that way
    door = near + (_DOOR_AT if left else 1.0 - _DOOR_AT) * wide
    span = None if body is None else _fuselage(body, round(door - corner[0]))
    if span is None or not 0.08 * high < span[1] - span[0] < 0.6 * high:
        roof, belly = top + 0.3 * high, top + 0.55 * high
    else:
        roof, belly = corner[1] + span[0], corner[1] + span[1]
    thick = belly - roof
    sill, lintel = belly - 0.1 * thick, belly - 0.66 * thick
    half = max(4, round(0.15 * thick))
    rise = round(floor - sill)
    if rise < 8:
        return
    tall = round(max(0.24 * high, min(0.3 * high, 1.15 * (sill - lintel))))
    opening = _doorway(half, round(sill - lintel), tall)
    if stairs < 1.0:  # the door opens as the steps come
        opening = opening.copy()
        seen = _ease(min(stairs * 1.6, 1.0))
        opening.putalpha(
            opening.getchannel("A").point([round(value * seen) for value in range(256)]))
    pad = (opening.width - 2 * half) // 2
    picture.paste(opening, (round(door - half - pad), round(lintel - pad)), opening)
    steps, middle, level = _airstairs(rise, half, tall, left)
    # They are wheeled up from ahead of the nose, along the ground.
    away = sign * (1.0 - _ease(stairs)) * 0.45 * wide
    picture.paste(steps, (round(door - middle + away), round(sill - level)), steps)
    if stairs < 1.0:
        return
    run = _STAIR_RUN * rise
    foot = door + sign * (half + run)
    for index in range(2):
        # The first has gone in at the door when the other comes to it, as the scene ends.
        at = min(max(walk * 1.42 - 0.42 * index, 0.0), 1.0)
        if index == 0 and at >= 1.0:
            continue
        start = foot + sign * (0.9 + 0.8 * index) * tall
        way = [(start, floor), (foot, floor), (door + sign * half, sill), (door, sill)]
        spans = [math.dist(a, b) for a, b in itertools.pairwise(way)]
        gone = at * sum(spans)
        x, y = way[0]
        for (ax, ay), (bx, by), length in zip(way, way[1:], spans, strict=False):
            if gone <= length or (bx, by) == way[-1]:
                share = min(gone / max(length, 1e-6), 1.0)
                x, y = ax + (bx - ax) * share, ay + (by - ay) * share
                break
            gone -= length
        stick_person(picture, (x, y), tall, ahead=int(-sign), travelled=at * sum(spans),
                     moving=0.0 < at < 1.0, seconds=seconds, who=index, climbing=y < floor - 1)


def dock_at(
    picture: Image.Image, bank: float, shift: int, *, people: bool, boxes: bool,
    seconds: float = 0.0,
) -> None:
    """The boat library's pier, reaching from the bank into the water."""
    width, height = picture.size
    unit = height / 720 * 2.5
    x, y = width * .13 + shift, bank * height
    end = y + 57 * unit
    _sprite(picture, "dock", (x, end + 15 * unit), 95 * unit)
    _load(picture, (x + 5 * unit, end - 8 * unit), unit, people, boxes, seconds=seconds)


_RIM_WIDE: Final = 0.8  # of the hull's widest row: a row this wide is the hull, not its sail


def hull_rim(body: Image.Image) -> float | None:
    """How far down the boat's own picture its hull begins (its upper edge, in pixels): the first
    row, from the top, that is about as wide as the hull's widest. ``None`` for an empty one."""

    ink = np.asarray(body.getchannel("A")) > 110
    rows = np.flatnonzero(ink.any(axis=1))
    if not rows.size:
        return None
    low = ink[(rows[0] + rows[-1]) // 2:]  # the hull is in the lower half, a sail above it
    widest = int(low.sum(axis=1).max())
    wide = np.flatnonzero(ink.sum(axis=1) >= _RIM_WIDE * widest)
    wide = wide[wide >= rows[0] + 0.35 * (rows[-1] - rows[0])]  # never a broad sail's foot
    return float(wide[0]) if wide.size else None


def on_deck(
    picture: Image.Image, shown: Rect, *, people: bool, boxes: bool, left: bool,
    walk: float = 0.0, ground: float | None = None, seconds: float = 0.0,
    body: Image.Image | None = None, corner: tuple[float, float] = (0.0, 0.0),
) -> None:
    """The load on the deck, on the side the boat faces away from. ``walk`` (0 to 1) takes it
    off the deck towards the pier, which lies on that side: bigger than a speck, in front of the
    sail, and stepping on to the planks."""

    near, top, far, bottom = shown
    unit = picture.height / 720 * (2.3 + 1.1 * walk)  # they grow as they come, never at once
    # A boat that faces left has its stern on the right: the load stands by the stern.
    stern = .78 if left else .22
    reach = (.5 if left else -.5) * (far - near) * walk
    if ground is not None:
        # At the pier they walk the other way: to the bow side, where the planks are, and a
        # little past the hull so that they stand on the planks, not on the water.
        reach = (-1.05 if left else 1.05) * (far - near) * walk
    feet = bottom - (.34 - .12 * math.sin(math.pi * walk)) * (bottom - top)
    rim = hull_rim(body) if body is not None else None
    if rim is not None:
        # On the boat's own hull, where its picture has it: their feet just inside its edge,
        # never in the air over it.
        stand = corner[1] + rim + 0.02 * (bottom - top)
        feet = stand - .12 * math.sin(math.pi * walk) * (bottom - top)
    if ground is not None:
        # ``ground`` is the picture's bank line (in pixels): the load steps on to it and stays
        # there, no longer riding the rocking boat.
        feet = feet * (1 - walk) + ground * walk
    _load(picture, (near + stern * (far - near) + reach, feet), unit, people, boxes,
          ahead=1 if left else -1, travelled=abs(reach), moving=0.0 < walk < 1.0,
          seconds=seconds)
