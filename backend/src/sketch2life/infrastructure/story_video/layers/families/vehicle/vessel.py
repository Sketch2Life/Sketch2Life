"""Movement and narrated objects on a boat or at its bank."""

from __future__ import annotations

import math
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary
from sketch2life.infrastructure.story_video.layers.core.render_shared import Rect
from sketch2life.infrastructure.story_video.layers.families.vehicle.rigging import above_hull_point

_DOCK = re.compile(r"\b(bến|cầu tàu|dock|pier|wharf|jetty)\b")
_PEOPLE = re.compile(r"\b(người|hành khách|people|passengers?|crew|sailors?)\b")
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
    """A big white burst of steam out of the funnel as the whistle blows (``amount`` 0-1, the
    whistle's ``age`` in seconds): a fresh cloud leaves the funnel every third of a second,
    swells, and is carried back (``left``: to the right) and up as it fades, so the burst is
    plain to see and trails away behind the train."""

    unit = picture.height / 720
    x, y = point
    layer = Image.new("RGBA", picture.size)
    draw = ImageDraw.Draw(layer)
    back = 1 if left else -1
    life = 1.3  # seconds a cloud lasts
    pulse = 0.33
    for index in range(5):
        born = age - index * pulse
        if born < 0:
            continue
        share = born / life
        if share >= 1.0:
            continue
        swell = 0.25 + 0.75 * min(1.0, share * 3)
        cx = x + back * (28 + 120 * share) * unit
        cy = y - (22 + 90 * share) * unit
        radius = (26 + 46 * share) * unit * swell
        fade = min(1.0, share * 6) * (1 - share) ** 0.7 * min(1.0, amount * 2)
        for dx, dy, scale in ((0, 0, 1.0), (-.55, .25, .7), (.5, .3, .75), (.1, -.6, .65)):
            r = radius * scale
            draw.ellipse((cx + dx * radius - r, cy + dy * radius - r,
                          cx + dx * radius + r, cy + dy * radius + r),
                         fill=(252, 252, 255, round(235 * fade)))
    layer = layer.filter(ImageFilter.GaussianBlur(2.0 * unit))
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
    picture.alpha_composite(sprite, (round(at[0] - sprite.width / 2), round(at[1] - height)))


def _load(picture: Image.Image, at: tuple[float, float], unit: float,
          people: bool, boxes: bool) -> None:
    x, y = at
    if boxes:
        _sprite(picture, "cargo", (x + 14 * unit, y), 30 * unit)
    if people:
        _sprite(picture, "passengers", (x - 22 * unit, y), 32 * unit)


def dock_at(picture: Image.Image, bank: float, shift: int, *, people: bool, boxes: bool) -> None:
    """The boat library's pier, reaching from the bank into the water."""
    width, height = picture.size
    unit = height / 720 * 2.5
    x, y = width * .13 + shift, bank * height
    end = y + 57 * unit
    _sprite(picture, "dock", (x, end + 15 * unit), 95 * unit)
    _load(picture, (x + 5 * unit, end - 8 * unit), unit, people, boxes)


def on_deck(picture: Image.Image, shown: Rect, *, people: bool, boxes: bool, left: bool) -> None:
    near, top, far, bottom = shown
    unit = picture.height / 720 * 2.3
    _load(picture, (near + (.25 if left else .78) * (far - near),
                    bottom - .28 * (bottom - top)),
          unit, people, boxes)
