"""Movement and narrated objects on a boat or at its bank."""

from __future__ import annotations

import math
import random
import re

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary
from sketch2life.infrastructure.story_video.layers.core.render_shared import Rect
from sketch2life.infrastructure.story_video.layers.families.vehicle.rigging import above_hull_point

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
          people: bool, boxes: bool) -> None:
    x, y = at
    if boxes:
        _sprite(picture, "cargo", (x + 14 * unit, y), 30 * unit)
    if people:
        # The boat's own group picture if the library has one, else two of the shared people.
        if PictureLibrary(subject="boat").prop("passengers") is not None:
            _sprite(picture, "passengers", (x - 22 * unit, y), 32 * unit)
        else:
            _sprite(picture, "mother", (x - 34 * unit, y), 32 * unit)
            _sprite(picture, "father", (x - 6 * unit, y), 34 * unit)


def boarding_of(words: str) -> bool:
    """Do the words tell people getting on or off a plane that stands at the airport?"""

    return bool(_PEOPLE.search(words) and _GATE.search(words))


def boarding_party(
    picture: Image.Image, shown: Rect, *, left: bool, share: float,
) -> None:
    """Steps up to the door of a plane that stands at the airport, and two people who climb
    them (``share`` 0-1 of the scene): the line the words "people get on and off" tell."""

    near, top, far, bottom = shown
    wide, high = far - near, bottom - top
    unit = picture.height / 720
    sign = -1.0 if left else 1.0  # the way its nose points: the steps are laid out that way
    # Its door is at the tail end of the cabin, clear of the cockpit windows, the wings and the
    # gear; the steps come down away from the nose on to the runway.
    door = near + (0.76 if left else 0.24) * wide
    sill = top + 0.47 * high  # the underside of the cabin there
    foot = door - sign * 0.28 * wide
    draw = ImageDraw.Draw(picture, "RGBA")
    ink, plank = (70, 80, 110, 255), (176, 180, 190, 255)
    count = 5
    for step in range(count):
        along = step / count
        x0 = foot + (door - foot) * along
        y0 = bottom - (bottom - sill) * (along + 1 / count)  # the top of this step
        x1 = foot + (door - foot) * (along + 1 / count)
        corners = [(x0, y0), (x1, y0), (x1, bottom), (x0, bottom)]
        draw.polygon(corners, fill=plank, outline=ink, width=max(1, round(2 * unit)))
    draw.line((foot, bottom - 0.08 * high, door, sill - 0.08 * high), fill=ink,
              width=max(1, round(3 * unit)))
    walk = min(max((share - 0.2) / 0.6, 0.0), 1.0)
    for index, tag in enumerate(("mother", "father")):
        at = min(max(walk * 1.25 - 0.25 * index, 0.0), 1.0)
        start = foot - sign * 0.08 * wide * (1 + index)
        x = start + (door - start) * at
        y = bottom - (bottom - sill) * min(max((at - 0.1) / 0.9, 0.0), 1.0)
        _sprite(picture, tag, (x, y), 0.14 * high)


def dock_at(picture: Image.Image, bank: float, shift: int, *, people: bool, boxes: bool) -> None:
    """The boat library's pier, reaching from the bank into the water."""
    width, height = picture.size
    unit = height / 720 * 2.5
    x, y = width * .13 + shift, bank * height
    end = y + 57 * unit
    _sprite(picture, "dock", (x, end + 15 * unit), 95 * unit)
    _load(picture, (x + 5 * unit, end - 8 * unit), unit, people, boxes)


def on_deck(
    picture: Image.Image, shown: Rect, *, people: bool, boxes: bool, left: bool,
    walk: float = 0.0, ground: float | None = None,
) -> None:
    """The load on the deck, on the side the boat faces away from. ``walk`` (0 to 1) takes it
    off the deck towards the pier, which lies on that side: bigger than a speck, in front of the
    sail, and stepping on to the planks."""

    near, top, far, bottom = shown
    unit = picture.height / 720 * (3.4 if walk > 0 else 2.3)
    # A boat that faces left has its stern on the right: the load stands by the stern.
    stern = .78 if left else .22
    reach = (.5 if left else -.5) * (far - near) * walk
    feet = bottom - (.34 - .12 * math.sin(math.pi * walk)) * (bottom - top)
    if ground is not None:
        # ``ground`` is the picture's bank line (in pixels): the load steps on to it and stays
        # there, no longer riding the rocking boat.
        feet = feet * (1 - walk) + ground * walk
    _load(picture, (near + stern * (far - near) + reach, feet), unit, people, boxes)
