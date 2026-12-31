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

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.woodwork import planks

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


def _ladle(height: int) -> tuple[Image.Image, tuple[float, float]]:
    """What a hand stirs a pot with, hung from the fist of one that looks left: the handle down
    and a little ahead, the bowl at its end."""

    wide = max(8, round(height * 0.5))
    size = (wide * _SCALE, height * _SCALE)
    picture = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    top = (size[0] * 0.82, size[1] * 0.06)  # the end of the handle, over the fist
    low = (size[0] * 0.40, size[1] * 0.74)  # where it meets the bowl
    thick = max(_SCALE * 2, round(size[1] * 0.045))
    _stroke(draw, [top, low], thick + _SCALE * 2, _INK)
    _stroke(draw, [top, low], thick, (168, 172, 182, 255))
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).pieslice(  # the bowl: the lower half of a round, open upwards
        (size[0] * 0.06, size[1] * 0.46, size[0] * 0.74, size[1] * 0.98), 0, 180, fill=255)
    bowl = _crayon(mask, (176, 182, 194, 255), "ladle")
    outline = ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(_SCALE * 2 + 1)), mask)
    bowl.paste(Image.new("RGBA", size, _INK), mask=outline)
    picture.alpha_composite(bowl)
    small = picture.resize((wide, height), Image.Resampling.LANCZOS)
    return small, (wide * 0.76, height * 0.16)


def _tube_end(height: int) -> tuple[Image.Image, tuple[float, float]]:
    """The end of a doctor's listening tube in the fist of one that looks left: the round metal
    piece held out ahead, a length of the dark tube running back from it towards the chest."""

    wide = max(8, round(height * 1.5))
    size = (wide * _SCALE, height * _SCALE)
    picture = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    radius = size[1] * 0.2
    centre = (radius + _SCALE * 2, size[1] * 0.3)
    thick = max(_SCALE * 2, round(size[1] * 0.07))
    # The tube hangs in a bow from the piece back to the chest it comes from.
    _stroke(draw, [centre, (size[0] * 0.4, size[1] * 0.42), (size[0] * 0.66, size[1] * 0.78),
                   (size[0] * 0.96, size[1] * 0.9)], thick, _INK)
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).ellipse(
        (centre[0] - radius, centre[1] - radius, centre[0] + radius, centre[1] + radius), fill=255)
    piece = _crayon(mask, (178, 186, 200, 255), "tube_end")
    outline = ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(_SCALE * 2 + 1)), mask)
    piece.paste(Image.new("RGBA", size, _INK), mask=outline)
    picture.alpha_composite(piece)
    small = picture.resize((wide, height), Image.Resampling.LANCZOS)
    return small, (wide * 0.3, height * 0.34)


def listening_tube(
    size: tuple[int, int], *, ear: tuple[float, float] | None, collar: tuple[float, float],
    hand: tuple[float, float], end: tuple[float, float], height: float,
) -> Image.Image:
    """A doctor's listening tube in use, on a picture of ``size``: one line from the ear to the
    collar, on in a loose bow to the hand, and its round metal end at ``end``. ``ear`` is ``None``
    for a tube worn round the neck: it goes on from the collar where the drawn one ends."""

    scale = 3
    picture = Image.new("RGBA", (size[0] * scale, size[1] * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)

    def curve(a: tuple[float, float], bend: tuple[float, float], b: tuple[float, float],
              ) -> list[tuple[float, float]]:
        steps = [k / 24 for k in range(25)]
        return [(scale * ((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * bend[0] + t * t * b[0]),
                 scale * ((1 - t) ** 2 * a[1] + 2 * t * (1 - t) * bend[1] + t * t * b[1]))
                for t in steps]

    thick = max(3.0, 0.013 * height * scale)
    if ear is not None:
        _stroke(draw, curve(ear, (ear[0], (ear[1] + collar[1]) / 2), collar), thick, _INK)
    sag = (collar[0], max(collar[1], hand[1]) + 0.1 * height)
    _stroke(draw, curve(collar, sag, hand), thick, _INK)
    _stroke(draw, curve(hand, ((hand[0] + end[0]) / 2, max(hand[1], end[1])), end), thick, _INK)
    if ear is not None:
        plug = 0.011 * height * scale
        draw.ellipse((ear[0] * scale - plug, ear[1] * scale - plug,
                      ear[0] * scale + plug, ear[1] * scale + plug), fill=_INK)
    radius = 0.026 * height * scale
    middle = (end[0] * scale, end[1] * scale)
    ring = max(2.0, 0.006 * height * scale)
    draw.ellipse((middle[0] - radius - ring, middle[1] - radius - ring,
                  middle[0] + radius + ring, middle[1] + radius + ring), fill=_INK)
    draw.ellipse((middle[0] - radius, middle[1] - radius,
                  middle[0] + radius, middle[1] + radius), fill=(178, 186, 200, 255))
    return picture.resize(size, Image.Resampling.LANCZOS)


_BRASS: Final = (226, 170, 40, 255)
_HOSE: Final = (204, 58, 48, 255)
_HOSE_DARK: Final = (146, 36, 34, 255)
_DROPS: Final = ((96, 170, 232, 235), (150, 205, 245, 225), (236, 248, 255, 235))


def _stroke(draw: ImageDraw.ImageDraw, points: list[tuple[float, float]], width: float,
            fill: Colour) -> None:
    """A thick line through ``points``, round at every joint."""

    draw.line(points, fill=fill, width=round(width), joint="curve")
    for x, y in points:
        draw.ellipse((x - width / 2, y - width / 2, x + width / 2, y + width / 2), fill=fill)


def lay_hose(
    picture: Image.Image, mouth: float, ground: float, height: float, forward: int,
) -> None:
    """The hose lying ready on the ground of ``picture``: its nozzle at ``mouth``, the hose off
    behind it to the edge of the picture, for a person ``height`` pixels tall."""

    scale, back = 2, -forward
    tube, low = 0.03 * height, ground - 0.012 * height
    far = picture.width + 40 if back > 0 else -40
    first = mouth + back * 0.13 * height
    path = []
    for step in range(61):
        t = step / 60
        bend = 0.022 * height * math.sin(4.2 * math.pi * t) * math.exp(-1.5 * t)
        path.append(((first + (far - first) * t) * scale, (low + bend) * scale))
    layer = Image.new("RGBA", (picture.width * scale, picture.height * scale))
    draw = ImageDraw.Draw(layer)
    _stroke(draw, path, (tube + 2) * scale, _HOSE_DARK)
    _stroke(draw, path, tube * scale, _HOSE)
    _stroke(draw, [(x, y - 0.25 * tube * scale) for x, y in path], tube * 0.25 * scale,
            (232, 110, 96, 255))
    wide, thin = 0.026 * height, 0.016 * height
    cone = [(first * scale, (low - wide) * scale), (mouth * scale, (low - thin) * scale),
            (mouth * scale, (low + thin) * scale), (first * scale, (low + wide) * scale)]
    draw.polygon(cone, fill=_BRASS)
    draw.line([*cone, cone[0]], fill=_INK, width=scale * 2, joint="curve")
    small = layer.resize(picture.size, Image.Resampling.LANCZOS)
    picture.paste(small, (0, 0), small)


def firehose(
    size: tuple[int, int], *, grip: tuple[float, float], body: float, ground: float,
    forward: int, height: float, seconds: float, land: tuple[float, float] | None = None,
    water: bool = True, drawn: tuple[float, float] | None = None,
) -> tuple[Image.Image, Image.Image]:
    """The hose a firefighter holds on a fire, for a person ``height`` pixels tall on a canvas of
    ``size``: the hose itself, which leaves the hand backwards and runs behind the body to the
    ground, and, to lay over the person, the brass nozzle in the fist and the water shot from it.

    ``grip`` is the fist, ``body`` the x of the middle of the body, ``ground`` the y of the
    ground and ``forward`` -1 for a person that faces left, 1 for right. ``land`` is where the
    water comes down (the fire it is turned on), on this canvas: the arc ends there, ahead of
    the mouth and inside the picture. Without it the water falls away a little ahead. With
    ``water`` off (the fire is out) the nozzle is held, and nothing comes out of it. A person
    ``drawn`` with the nozzle and a piece of hose has ``grip`` at the nozzle's mouth and ``drawn``
    where that piece ends: the hose goes on from there, and no second nozzle is laid over.
    """

    scale = 2
    big = (size[0] * scale, size[1] * scale)
    behind, front = Image.new("RGBA", big), Image.new("RGBA", big)
    hose, over = ImageDraw.Draw(behind), ImageDraw.Draw(front)
    gx, gy = grip[0] * scale, grip[1] * scale
    unit = height * scale
    tube = 0.03 * unit
    # The hose: from the fist back over the arm, down behind the back to the ground, then off
    # along the ground to where the coil lies.
    back = -forward
    path = [(gx + back * 0.04 * unit, gy + 0.006 * unit),
            (gx + back * 0.16 * unit, gy + 0.03 * unit),
            (body * scale + back * 0.18 * unit, gy + 0.09 * unit),
            (body * scale + back * 0.30 * unit, gy + 0.3 * unit),
            (body * scale + back * 0.36 * unit, ground * scale - 0.025 * unit),
            (body * scale + back * 0.5 * unit, ground * scale - 0.012 * unit),
            (body * scale + back * 1.2 * unit, ground * scale - 0.012 * unit)]
    if drawn is not None:
        ex, ey = drawn[0] * scale, drawn[1] * scale
        low = ground * scale - 0.012 * unit
        path = [(ex, ey), (ex + back * 0.05 * unit, ey + 0.05 * unit),
                (ex + back * 0.1 * unit, (ey + low) / 2), (ex + back * 0.18 * unit, low),
                (ex + back * 0.35 * unit, low), (ex + back * 1.2 * unit, low)]
    smooth: list[tuple[float, float]] = []
    for step in range(len(path) - 1):
        a, b = path[step], path[step + 1]
        for k in range(6):
            t = k / 6
            smooth.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    smooth.append(path[-1])
    for _ in range(3):  # round the corners
        smooth = [smooth[0]] + [
            ((smooth[i - 1][0] + 2 * smooth[i][0] + smooth[i + 1][0]) / 4,
             (smooth[i - 1][1] + 2 * smooth[i][1] + smooth[i + 1][1]) / 4)
            for i in range(1, len(smooth) - 1)] + [smooth[-1]]
    _stroke(hose, smooth, tube + 2 * scale, _HOSE_DARK)
    _stroke(hose, smooth, tube, _HOSE)
    _stroke(hose, [(x, y - 0.25 * tube) for x, y in smooth], tube * 0.25, (232, 110, 96, 255))
    # The nozzle: a brass cone, narrow at the tip, tilted a little down onto the fire.
    tilt = math.radians(7)
    along = (forward * math.cos(tilt), math.sin(tilt))
    across = (-along[1], along[0])
    base, tip = -0.03 * unit, 0.13 * unit
    wide, thin = 0.026 * unit, 0.016 * unit

    def at(distance: float, off: float) -> tuple[float, float]:
        return (gx + along[0] * distance + across[0] * off,
                gy + along[1] * distance + across[1] * off)

    if drawn is not None:
        tip = 0.0
    cone = [at(base, -wide), at(tip, -thin), at(tip, thin), at(base, wide)]
    if drawn is None:
        over.polygon(cone, fill=_BRASS)
        over.line(cone + [cone[0]], fill=_INK, width=scale * 2, joint="curve")
    for ring in (0.02, 0.06) if drawn is None else ():  # the bands of the coupling
        over.line([at(ring * unit, -wide * 1.1), at(ring * unit, wide * 1.1)],
                  fill=(168, 118, 24, 255), width=scale * 3)
    mouth = at(tip, 0)
    # The water: drops thrown from the mouth ahead, falling away from the person, never past
    # the edge of the picture.
    room = (size[0] - mouth[0] / scale - 4) if forward > 0 else (mouth[0] / scale - 4)
    reach = max(0.0, min(0.55 * height, room)) * scale
    if not water:
        land = None
    if land is not None:
        aimed = min(max(forward * (land[0] * scale - mouth[0]), 0.2 * unit), max(room, 0.0) * scale)
        fall = min(max(land[1], 0.0), float(size[1] - 4)) * scale - mouth[1]
        for i in range(72):
            u = (seconds * 1.3 + i / 72) % 1
            wobble = (((i * 7) % 11) / 10 - 0.5) * 0.035 * unit * (0.4 + u)
            x = mouth[0] + forward * aimed * u
            y = mouth[1] + fall * u * u - 0.16 * aimed * 4 * u * (1 - u) + wobble
            radius = (0.012 + 0.008 * ((i * 5) % 7) / 6) * unit * (1 - 0.3 * u)
            fill = _DROPS[i % 3]
            over.ellipse((x - radius, y - radius * 1.2, x + radius, y + radius * 1.2), fill=fill)
        for i in range(10):  # where it comes down it splashes
            u = (seconds * 2.1 + i / 10) % 1
            side = (i % 5 - 2) / 2
            x = mouth[0] + forward * aimed + side * 0.09 * unit * u
            y = mouth[1] + fall - 0.07 * unit * 4 * u * (1 - u) * (1 - 0.3 * abs(side))
            radius = 0.009 * unit * (1 - 0.5 * u)
            fill = _DROPS[i % 3]
            over.ellipse((x - radius, y - radius, x + radius, y + radius),
                         fill=(*fill[:3], round(fill[3] * (1 - u))))
    for i in range(56 if land is None and water else 0):  # aimed at nothing: it falls away ahead
        u = (seconds * 1.4 + i / 56) % 1
        spread = 0.75 + 0.5 * ((i * 7) % 11) / 10
        x = mouth[0] + forward * reach * u * spread
        y = mouth[1] - 0.05 * unit * spread * 4 * u * (1 - u) + 0.14 * unit * u * u
        radius = (0.012 + 0.008 * ((i * 5) % 7) / 6) * unit * (1 - 0.4 * u)
        fade = 1.0 - max(0.0, u * spread - 0.75) * 4
        if fade <= 0:
            continue
        fill = _DROPS[i % 3]
        over.ellipse((x - radius, y - radius * 1.2, x + radius, y + radius * 1.2),
                     fill=(*fill[:3], round(fill[3] * min(1.0, fade))))
    tube_layer = behind.resize(size, Image.Resampling.LANCZOS)
    # The hose is longer than the picture: its far end fades away along the ground.
    start = body + back * 0.5 * height
    end = body + back * 1.1 * height
    fade = np.clip((np.arange(size[0]) - start) / (end - start), 0.0, 1.0) if back > 0 \
        else np.clip((start - np.arange(size[0])) / (start - end), 0.0, 1.0)
    alpha = np.asarray(tube_layer.getchannel("A"), np.float32) * (1.0 - fade)[None, :]
    tube_layer.putalpha(Image.fromarray(alpha.astype(np.uint8), "L"))
    return tube_layer, front.resize(size, Image.Resampling.LANCZOS)


# What stirs a pot (``LADLE``) is no told thing: the hand that stirs has it.
LADLE: Final = "ladle"
# Nor is the end of the tube a doctor listens with: the hand held out to the patient has it.
TUBE_END: Final = "tube_end"
# Nor is what a cook takes off a market stall.
CARROT: Final = "carrot"


def _carrot(height: int) -> tuple[Image.Image, tuple[float, float]]:
    """A carrot held by its greens, hanging from the hand."""

    wide = max(8, round(height * 0.5))
    size = (wide * _SCALE, height * _SCALE)
    picture = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    neck = (size[0] * 0.5, size[1] * 0.36)
    for lean in (0.1, 0.32, 0.5, 0.68, 0.9):
        _stroke(draw, [neck, (size[0] * lean, size[1] * 0.05)], _SCALE * 3, (84, 150, 62, 255))
    mask = Image.new("L", size, 0)
    shape = ImageDraw.Draw(mask)
    shape.ellipse((size[0] * 0.2, size[1] * 0.3, size[0] * 0.8, size[1] * 0.54), fill=255)
    shape.polygon([(size[0] * 0.2, size[1] * 0.42), (size[0] * 0.8, size[1] * 0.42),
                   (size[0] * 0.5, size[1] * 0.98)], fill=255)
    root = _crayon(mask, (242, 136, 44, 255), "carrot")
    edge = ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(_SCALE * 2 + 1)), mask)
    root.paste(Image.new("RGBA", size, _INK), mask=edge)
    picture.alpha_composite(root)
    return picture.resize((wide, height), Image.Resampling.LANCZOS), (wide * 0.5, height * 0.2)


_DRAW: Final = {"has_book": _book, "has_flower": _flower, "has_vase": _vase, LADLE: _ladle,
                TUBE_END: _tube_end, CARROT: _carrot}
# How tall each is, as a share of the person's height.
_HEIGHT: Final = {"has_book": 0.11, "has_flower": 0.2, "has_vase": 0.17, LADLE: 0.22,
                  TUBE_END: 0.1, CARROT: 0.17}
_CACHE: dict[tuple[str, int], tuple[Image.Image, tuple[float, float]]] = {}


def picture(kind: str, person_height: float) -> tuple[Image.Image, tuple[float, float]]:
    """What a person ``person_height`` pixels tall holds: its picture and the place on it that the
    hand grips (in its pixels)."""

    tall = max(8, round(_HEIGHT[kind] * person_height))
    key = (kind, tall)
    if key not in _CACHE:
        _CACHE[key] = _DRAW[kind](tall)
    return _CACHE[key]


_STEM: Final = (70, 130, 56, 255)
_LEAF: Final = (96, 160, 70, 255)
_WOOD: Final = (196, 142, 84, 255)


def growing(person_height: float, up: float) -> tuple[Image.Image, tuple[float, float]]:
    """The flower a person ``person_height`` pixels tall will pick, as it grows in the ground:
    the very flower the hand will hold, on a stem that goes down to the ground ``up`` pixels
    under the hand that takes it. The picture, and the place on it the hand grips."""

    bloom, grip = picture("has_flower", person_height)
    tall = max(bloom.height, round(grip[1] + up))
    grown = Image.new("RGBA", (bloom.width, tall), (0, 0, 0, 0))
    draw = ImageDraw.Draw(grown)
    x = grip[0]
    thick = max(2, round(0.012 * person_height))
    draw.line([(x, bloom.height - 2), (x, tall)], fill=_STEM, width=thick)
    low = bloom.height + 0.45 * (tall - bloom.height)
    if tall - bloom.height > 4 * thick:  # a leaf on the stem under the hand
        draw.polygon([(x, low), (x + 0.34 * bloom.width, low - 0.2 * bloom.width),
                      (x + 0.1 * bloom.width, low + 0.1 * bloom.width)], fill=_LEAF, outline=_INK)
    grown.alpha_composite(bloom)
    return grown, grip


def _rounded(shape: Image.Image) -> Image.Image:
    """A flat crayon shape lit from the left: light on its near side, dark towards the right."""

    pixels = np.asarray(shape).astype(np.float32)
    across = np.linspace(-1.0, 1.0, shape.width, dtype=np.float32)[None, :, None]
    lit = 1.0 - 0.34 * np.clip(across - 0.05, 0, 1) - 0.12 * np.clip(-across - 0.6, 0, 1)
    shine = 78.0 * np.exp(-((across + 0.42) / 0.16) ** 2)
    pixels[..., :3] = np.clip(pixels[..., :3] * lit + shine, 0, 255)
    return Image.fromarray(pixels.astype(np.uint8), "RGBA")


def vase_on_table(
    person_height: float, up: float, full: float,
) -> tuple[Image.Image, tuple[float, float]]:
    """A vase on a small table before a person ``person_height`` pixels tall, its mouth ``up``
    pixels over the floor (where the hand comes with the flower); ``full`` (0-1) is how far the
    flower is in it. The picture, and the place of the vase's mouth on it."""

    bloom, grip = picture("has_flower", person_height)
    high = max(8, round(min(0.26 * person_height, max(0.18 * person_height, 0.5 * up))))
    wide = max(8, round(0.72 * high))
    board = max(3, round(0.05 * person_height))
    table = max(wide * 2, round(0.34 * person_height))
    head = round(grip[1])  # room over the mouth for the flower
    size = (table, head + max(round(up), high + board))
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    mouth = (table / 2, float(head))
    if full > 0.02:
        flower = bloom
        if full < 1.0:
            flower = bloom.copy()
            flower.putalpha(bloom.getchannel("A").point(lambda v: round(v * full)))
        out.alpha_composite(flower, (round(mouth[0] - grip[0]), 0))
    scale = _SCALE
    big = (wide * scale, high * scale)
    mask = Image.new("L", big, 0)
    shape = ImageDraw.Draw(mask)
    shape.ellipse((big[0] * 0.04, big[1] * 0.3, big[0] * 0.96, big[1] * 0.98), fill=255)
    shape.rectangle((big[0] * 0.3, big[1] * 0.02, big[0] * 0.7, big[1] * 0.4), fill=255)
    body = _crayon(mask, (92, 146, 214, 255), "vase")
    edge = ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(scale * 2 + 1)), mask)
    body = _rounded(body)
    body.paste(Image.new("RGBA", big, _INK), mask=edge)
    out.alpha_composite(body.resize((wide, high), Image.Resampling.LANCZOS),
                        (round(mouth[0] - wide / 2), head))
    top = head + high
    draw = ImageDraw.Draw(out)
    leg = max(3, round(0.04 * person_height))
    long = size[1] - 1 - top - board
    plank, post = planks((table - 2, board)), planks((leg, max(long, 1)), upright=True)
    if plank is not None and post is not None:
        if long > 0:
            for x in (round(table * 0.08), round(table * 0.92) - leg):
                out.alpha_composite(post, (x, top + board))
                draw.rectangle((x, top + board, x + leg, size[1] - 1), outline=_INK)
        out.alpha_composite(plank, (1, top))
        draw.rounded_rectangle((1, top, table - 2, top + board), radius=2, outline=_INK)
        return out, mouth
    for left in (table * 0.14, table * 0.86 - leg):  # the table: two legs under a board
        if size[1] - 1 > top + board:
            draw.rectangle((left, top + board, left + leg, size[1] - 1), fill=_WOOD, outline=_INK)
    draw.rounded_rectangle((1, top, table - 2, top + board), radius=2, fill=_WOOD, outline=_INK)
    return out, mouth


__all__ = ["CARROT", "KINDS", "LADLE", "TUBE_END", "firehose", "growing", "picture",
           "vase_on_table"]
