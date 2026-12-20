"""Small things a person holds in the hand, drawn in code in the same crayon manner.

A teacher holds a book to tell a story from, a flower picked in the meadow, a vase with the flower
in it. The library has no picture of these (and a painting model is never asked for them), so each
is drawn here at the size the person is: the picture, and the place on it that the hand grips.
Pure code and Pillow, the same on every run.
"""

from __future__ import annotations

import math
import random
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter

# The told names (``Setting.gestures``) of the things that can be held.
KINDS: Final = ("has_book", "has_flower", "has_vase")
_INK: Final = (62, 52, 48, 255)
_SCALE: Final = 3  # drawn this much larger, then reduced: smooth edges

Colour = tuple[int, int, int, int]


def _crayon(shape: Image.Image, fill: Colour, seed: str) -> Image.Image:
    """The ``shape`` (a mask) filled with ``fill`` in light diagonal crayon strokes."""

    rng = random.Random(seed)
    width, height = shape.size
    layer = Image.new("RGBA", shape.size, fill)
    strokes = ImageDraw.Draw(layer)
    darker = (max(fill[0] - 36, 0), max(fill[1] - 36, 0), max(fill[2] - 36, 0), 255)
    for offset in range(-height, width, 7 * _SCALE):
        jitter = rng.randint(-2, 2) * _SCALE
        strokes.line([(offset + jitter, height), (offset + height + jitter, 0)],
                     fill=darker, width=_SCALE)
    out = Image.new("RGBA", shape.size, (0, 0, 0, 0))
    out.paste(layer, mask=shape)
    return out


def _book(height: int) -> tuple[Image.Image, tuple[float, float]]:
    wide = round(height * 1.25)
    size = (wide * _SCALE, height * _SCALE)
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (_SCALE * 2, _SCALE * 2, size[0] - _SCALE * 2, size[1] - _SCALE * 2),
        radius=_SCALE * 3, fill=255)
    body = _crayon(mask, (196, 70, 66, 255), "book")
    draw = ImageDraw.Draw(body)
    # The pages show as a pale strip along the bottom edge, the spine as a darker band at the left.
    draw.rectangle((_SCALE * 5, size[1] - _SCALE * 8, size[0] - _SCALE * 4, size[1] - _SCALE * 3),
                   fill=(250, 240, 214, 255))
    draw.rectangle((_SCALE * 2, _SCALE * 2, _SCALE * 8, size[1] - _SCALE * 2),
                   fill=(150, 44, 46, 255))
    draw.rounded_rectangle((size[0] * 0.30, size[1] * 0.22, size[0] * 0.78, size[1] * 0.46),
                           radius=_SCALE * 2, fill=(252, 214, 92, 255))
    draw.rounded_rectangle(
        (_SCALE * 2, _SCALE * 2, size[0] - _SCALE * 2, size[1] - _SCALE * 2),
        radius=_SCALE * 3, outline=_INK, width=_SCALE * 2)
    picture = body.resize((wide, height), Image.Resampling.LANCZOS)
    return picture, (wide * 0.5, height * 0.62)


def _daisy(draw: ImageDraw.ImageDraw, centre: tuple[float, float], radius: float) -> None:
    petal = radius * 0.62
    for turn in range(8):
        angle = turn * math.pi / 4
        x = centre[0] + radius * 0.62 * math.cos(angle)
        y = centre[1] + radius * 0.62 * math.sin(angle)
        draw.ellipse((x - petal, y - petal, x + petal, y + petal), fill=(252, 206, 52, 255),
                     outline=_INK, width=max(1, _SCALE))
    core = radius * 0.5
    draw.ellipse((centre[0] - core, centre[1] - core, centre[0] + core, centre[1] + core),
                 fill=(240, 150, 38, 255), outline=_INK, width=max(1, _SCALE))


def _flower(height: int) -> tuple[Image.Image, tuple[float, float]]:
    wide = max(8, round(height * 0.62))
    size = (wide * _SCALE, height * _SCALE)
    picture = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    top = (size[0] * 0.5, size[1] * 0.24)
    foot = (size[0] * 0.5, size[1] - _SCALE * 2)
    draw.line([top, foot], fill=(70, 130, 56, 255), width=_SCALE * 3)
    draw.polygon([(size[0] * 0.5, size[1] * 0.66), (size[0] * 0.86, size[1] * 0.5),
                  (size[0] * 0.58, size[1] * 0.74)], fill=(96, 160, 70, 255), outline=_INK)
    _daisy(draw, top, size[0] * 0.3)
    small = picture.resize((wide, height), Image.Resampling.LANCZOS)
    return small, (wide * 0.5, height * 0.86)


def _vase(height: int) -> tuple[Image.Image, tuple[float, float]]:
    wide = max(8, round(height * 0.7))
    size = (wide * _SCALE, height * _SCALE)
    picture = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    # Two flowers over the rim, a round blue vase under them.
    for lean, up in ((0.40, 0.22), (0.62, 0.12)):
        top = (size[0] * lean, size[1] * up)
        draw.line([top, (size[0] * 0.5, size[1] * 0.5)], fill=(70, 130, 56, 255),
                  width=_SCALE * 2)
        _daisy(draw, top, size[0] * 0.2)
    mask = Image.new("L", size, 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.ellipse((size[0] * 0.14, size[1] * 0.5, size[0] * 0.86, size[1] * 0.97), fill=255)
    mdraw.rectangle((size[0] * 0.34, size[1] * 0.42, size[0] * 0.66, size[1] * 0.6), fill=255)
    body = _crayon(mask, (92, 146, 214, 255), "vase")
    outline = ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(_SCALE * 2 + 1)), mask)
    body.paste(Image.new("RGBA", size, _INK), mask=outline)
    picture.alpha_composite(body)
    small = picture.resize((wide, height), Image.Resampling.LANCZOS)
    return small, (wide * 0.5, height * 0.72)


_DRAW: Final = {"has_book": _book, "has_flower": _flower, "has_vase": _vase}
# How tall each is, as a share of the person's height.
_HEIGHT: Final = {"has_book": 0.11, "has_flower": 0.2, "has_vase": 0.17}
_CACHE: dict[tuple[str, int], tuple[Image.Image, tuple[float, float]]] = {}


def picture(kind: str, person_height: float) -> tuple[Image.Image, tuple[float, float]]:
    """What a person ``person_height`` pixels tall holds: its picture and the place on it that the
    hand grips (in its pixels)."""

    tall = max(8, round(_HEIGHT[kind] * person_height))
    key = (kind, tall)
    if key not in _CACHE:
        _CACHE[key] = _DRAW[kind](tall)
    return _CACHE[key]


__all__ = ["KINDS", "picture"]
