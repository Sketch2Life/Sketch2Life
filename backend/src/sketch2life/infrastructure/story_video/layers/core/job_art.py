"""The things of a job that the picture library may not hold, drawn in code in the crayon manner.

A cook stirs a pot on a stove and picks vegetables into a basket; the library has a picture of
them only once a painter has been asked for it. Until it has, the scene would show the cook
stirring the air, so the thing is drawn here, at the size the scene asks for, the same on every
run. A library picture always wins over these.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter

_SCALE: Final = 3  # drawn this much larger, then reduced: smooth edges
_INK: Final = (70, 56, 50, 255)
Colour = tuple[int, int, int, int]


def _filled(shape: Image.Image, fill: Colour, seed: str) -> Image.Image:
    """``shape`` (a mask) filled with ``fill`` in light diagonal crayon strokes, outlined."""

    rng = random.Random(seed)
    width, height = shape.size
    layer = Image.new("RGBA", shape.size, fill)
    strokes = ImageDraw.Draw(layer)
    darker = (max(fill[0] - 30, 0), max(fill[1] - 30, 0), max(fill[2] - 30, 0), 255)
    for offset in range(-height, width, 6 * _SCALE):
        jitter = rng.randint(-2, 2) * _SCALE
        strokes.line([(offset + jitter, height), (offset + height + jitter, 0)],
                     fill=darker, width=_SCALE)
    out = Image.new("RGBA", shape.size, (0, 0, 0, 0))
    out.paste(layer, mask=shape)
    edge = ImageChops.subtract(shape.filter(ImageFilter.MaxFilter(_SCALE * 2 + 1)), shape)
    out.paste(Image.new("RGBA", shape.size, _INK), mask=edge)
    return out


def _shape(size: tuple[int, int], draw: Callable[[ImageDraw.ImageDraw], None]) -> Image.Image:
    mask = Image.new("L", size, 0)
    draw(ImageDraw.Draw(mask))
    return mask


def _stove_pot(high: int) -> Image.Image:
    """A pot with its lid on a small stove, steam over it: the pot's rim is at about 0.34 of the
    height down from the top, where a standing cook's hand stirs."""

    wide = max(12, round(high * 0.74))
    size = (wide * _SCALE, high * _SCALE)
    w, h = size
    picture = Image.new("RGBA", size, (0, 0, 0, 0))
    def stove_body(d: ImageDraw.ImageDraw) -> None:
        d.rounded_rectangle((w * 0.04, h * 0.5, w * 0.96, h * 0.995), radius=_SCALE * 3, fill=255)

    stove = _filled(_shape(size, stove_body), (236, 170, 98, 255), "stove")
    picture.alpha_composite(stove)
    knobs = ImageDraw.Draw(picture)
    for at in (0.3, 0.5, 0.7):
        knobs.ellipse((w * at - _SCALE * 4, h * 0.58 - _SCALE * 4, w * at + _SCALE * 4,
                       h * 0.58 + _SCALE * 4), fill=(250, 232, 190, 255), outline=_INK,
                      width=_SCALE)
    knobs.rectangle((w * 0.14, h * 0.72, w * 0.86, h * 0.9), outline=_INK, width=_SCALE)
    def pot_body(d: ImageDraw.ImageDraw) -> None:
        d.rounded_rectangle((w * 0.14, h * 0.27, w * 0.86, h * 0.52), radius=_SCALE * 5, fill=255)
        d.ellipse((w * 0.04, h * 0.31, w * 0.2, h * 0.37), fill=255)
        d.ellipse((w * 0.8, h * 0.31, w * 0.96, h * 0.37), fill=255)

    pot = _filled(_shape(size, pot_body), (120, 150, 206, 255), "pot")
    picture.alpha_composite(pot)
    def lid_shape(d: ImageDraw.ImageDraw) -> None:
        d.pieslice((w * 0.14, h * 0.15, w * 0.86, h * 0.4), 180, 360, fill=255)
        d.ellipse((w * 0.44, h * 0.1, w * 0.56, h * 0.17), fill=255)

    lid = _filled(_shape(size, lid_shape), (176, 198, 238, 255), "lid")
    picture.alpha_composite(lid)
    steam = ImageDraw.Draw(picture)
    for lean, top in ((0.38, 0.0), (0.54, 0.03), (0.68, 0.0)):
        points = [(w * (lean + 0.03 * math.sin(i)), h * (0.1 - 0.012 * i) - h * top)
                  for i in range(7)]
        steam.line(points, fill=(214, 220, 232, 235), width=_SCALE * 3, joint="curve")
    return picture.resize((wide, high), Image.Resampling.LANCZOS)


def _veg(draw: ImageDraw.ImageDraw, at: tuple[float, float], radius: float, kind: int) -> None:
    """A carrot, a tomato or a head of greens, by ``kind``."""

    x, y = at
    if kind == 0:  # a tomato
        draw.ellipse((x - radius, y - radius * 0.9, x + radius, y + radius * 0.9),
                     fill=(222, 72, 56, 255), outline=_INK, width=_SCALE)
        draw.polygon([(x - radius * 0.4, y - radius * 0.8), (x, y - radius * 1.2),
                      (x + radius * 0.4, y - radius * 0.8)], fill=(92, 160, 70, 255))
    elif kind == 1:  # a carrot
        draw.polygon([(x - radius * 0.5, y - radius * 0.5), (x + radius * 0.5, y - radius * 0.5),
                      (x, y + radius * 1.2)], fill=(244, 140, 40, 255), outline=_INK)
        draw.polygon([(x - radius * 0.4, y - radius * 0.5), (x, y - radius * 1.3),
                      (x + radius * 0.4, y - radius * 0.5)], fill=(92, 160, 70, 255))
    else:  # greens
        for turn in (-0.5, 0.0, 0.5):
            draw.ellipse((x + turn * radius - radius * 0.45, y - radius * 1.1,
                          x + turn * radius + radius * 0.45, y + radius * 0.7),
                         fill=(104, 176, 78, 255), outline=_INK, width=_SCALE)


def _vegetables(high: int) -> Image.Image:
    """A wooden crate heaped with tomatoes, carrots and greens."""

    wide = max(12, round(high * 1.3))
    size = (wide * _SCALE, high * _SCALE)
    w, h = size
    picture = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    for number, at in enumerate((0.2, 0.38, 0.56, 0.74, 0.3, 0.5, 0.68)):
        _veg(draw, (w * at, h * (0.36 if number < 4 else 0.22)), h * 0.12, number % 3)
    crate = _filled(_shape(size, lambda d: d.rounded_rectangle(
        (w * 0.04, h * 0.5, w * 0.96, h * 0.99), radius=_SCALE * 3, fill=255)),
        (214, 160, 96, 255), "crate")
    picture.alpha_composite(crate)
    slats = ImageDraw.Draw(picture)
    for at in (0.68, 0.84):
        slats.line([(w * 0.06, h * at), (w * 0.94, h * at)], fill=_INK, width=_SCALE)
    return picture.resize((wide, high), Image.Resampling.LANCZOS)


def _basket(high: int, full: bool = False) -> Image.Image:
    """A woven basket with a handle; ``full`` heaps vegetables over its rim."""

    wide = max(12, round(high * 1.15))
    size = (wide * _SCALE, high * _SCALE)
    w, h = size
    picture = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    draw.arc((w * 0.16, h * 0.0, w * 0.84, h * 0.9), 180, 360, fill=_INK, width=_SCALE * 3)
    if full:
        for number, at in enumerate((0.26, 0.44, 0.62, 0.38, 0.55)):
            _veg(draw, (w * at, h * (0.46 if number < 3 else 0.34)), h * 0.12, number % 3)
    body = _filled(_shape(size, lambda d: d.polygon([
        (w * 0.04, h * 0.5), (w * 0.96, h * 0.5), (w * 0.82, h * 0.99), (w * 0.18, h * 0.99)],
        fill=255)), (190, 140, 78, 255), "basket")
    picture.alpha_composite(body)
    weave = ImageDraw.Draw(picture)
    for at in (0.62, 0.76, 0.9):
        weave.line([(w * 0.1, h * at), (w * 0.9, h * at)], fill=_INK, width=_SCALE)
    return picture.resize((wide, high), Image.Resampling.LANCZOS)


_DRAWN: Final[dict[str, Callable[[int], Image.Image]]] = {
    "cooking_pot": _stove_pot,
    "vegetables": _vegetables,
    "basket": _basket,
    "basket_full": lambda high: _basket(high, True),
}


def drawn(name: str, high: int) -> Image.Image | None:
    """The code-drawn picture of the job thing ``name``, ``high`` pixels tall; ``None`` when
    this module draws no such thing."""

    make = _DRAWN.get(name)
    return None if make is None else make(max(8, high))


__all__ = ["drawn"]
