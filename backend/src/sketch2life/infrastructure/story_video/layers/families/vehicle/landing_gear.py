"""The landing gear of a plane drawn without one, drawn in the drawing's own crayon: its outline
colour, its light fill, its stroke width and its paper grain, with wobbly strokes gone over a few
times as a child would. A strut runs from the belly at each of the rig's ``landing_gear`` legs to
a wheel (a thick ring of a tyre, a hub, a few scribbles inside) that stands lowest and turns by the
way gone; off the ground the strut draws up into the belly and the gear fades out.

The gear belongs to the subject and is made from its drawing, never from another picture. Its
strokes follow a seed of their own, so they stay still from frame to frame.
"""

from __future__ import annotations

import math
import random
import zlib
from dataclasses import dataclass, field
from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

GROW: Final = 1.6  # the rig's wheel radius is the drawn hub's size; the tyre reads this much bigger
_PASSES: Final = 3  # a line gone over this many times
_HUB: Final = 0.3  # of the wheel's radius
_STRUT: Final = 2.0  # the strut's width, in outline strokes

Point = tuple[float, float]
Leg = tuple[Point, Point, float]  # strut top, wheel centre (canvas pixels), wheel radius


_PLAIN: Final = (78, 78, 82)  # a soft pencil grey, for a drawing whose crayon cannot be read
_PAPER: Final = (238, 238, 236)


@dataclass(frozen=True, eq=False)
class GearStyle:
    """How the drawing is drawn: its outline colour, light fill, stroke width, how much its hand
    wobbles (a share of the stroke width), whether it colours in with strokes, and a seed."""

    outline: tuple[int, int, int]
    fill: tuple[int, int, int]
    width: float
    seed: int
    wobble: float = 0.22
    hatch: bool = True
    wheels: dict[int, Image.Image] = field(default_factory=dict, compare=False)


def _runs(grid: np.ndarray, shortest: int = 2) -> list[int]:
    """The lengths of the runs of ``grid`` across rows and down columns, sampled."""

    found: list[int] = []
    for lines in (grid, grid.T):
        for line in lines[:: max(1, lines.shape[0] // 80)]:
            edges = np.diff(np.concatenate(([0], line.astype(np.int8), [0])))
            starts, ends = np.nonzero(edges == 1)[0], np.nonzero(edges == -1)[0]
            found.extend(int(v) for v in ends - starts if v >= shortest)
    return found


def _wobble(solid: np.ndarray, width: float) -> float:
    """How unsteady the drawing's outer edge is, as a share of its stroke width."""

    rows = [np.nonzero(row)[0] for row in solid]
    left = np.asarray([row.min() for row in rows if row.size], dtype=np.float64)
    if left.size < 8:
        return 0.22
    bends = np.abs(np.diff(left, 2))
    shaky = float(np.median(bends[bends < 4 * width])) if (bends < 4 * width).any() else 0.0
    return min(max(shaky / max(width, 1.0), 0.1), 0.45)


def plain(picture: Image.Image, name: str = "") -> GearStyle:
    """A thin, neutral pencil gear for a drawing whose crayon cannot be read (one flat colour,
    a wash of paint, no clear outline): grey, a moderate stroke, nothing coloured in."""

    width = min(max(0.008 * picture.size[1], 1.5), 4.0)
    return GearStyle(_PLAIN, _PAPER, width, zlib.crc32(name.encode("utf8")), 0.15, False)


def style_of(picture: Image.Image, name: str = "") -> GearStyle | None:
    """The crayon of ``picture`` (a cut-out drawing): the colour of its strongest strokes (dark
    and saturated), the colour of its lightest coloured-in parts, the width of its outline strokes
    and the wobble of its hand. A drawing whose outline cannot be told from its colouring gets
    ``plain``; ``None`` only for a picture with almost no ink."""

    pixels = np.asarray(picture.convert("RGBA")).astype(np.float32)
    solid = pixels[..., 3] > 150
    if solid.sum() < 50:
        return None
    colours = pixels[..., :3][solid]
    light = colours.mean(axis=1)
    saturation = colours.max(axis=1) - colours.min(axis=1)
    strength = (255 - light) + 0.5 * saturation
    strong = colours[strength >= np.percentile(strength, 97)]
    pale = colours[light >= np.percentile(light, 70)]
    outline = np.median(strong, axis=0)
    fill = np.median(pale, axis=0)
    near = solid & (np.abs(pixels[..., :3] - outline).sum(axis=2) < 110)
    runs = _runs(near)
    share = float(near.sum()) / float(solid.sum())
    spread = float(np.median(np.abs(strong - outline).sum(axis=1)))
    if (np.abs(outline - fill).sum() < 120 or spread > 90 or len(runs) < 20
            or not 0.01 <= share <= 0.75):
        return plain(picture, name)  # no clear stroke colour: a solid fill or a wash
    width = min(max(float(np.median(runs)), 1.5), 0.04 * picture.size[1])
    # It colours in with strokes when its outline crayon is also found well inside the shape.
    inner = np.asarray(Image.fromarray(solid.astype(np.uint8) * 255).filter(
        ImageFilter.MinFilter(2 * round(1.5 * width) + 1))) > 0
    marks = near & inner
    thin = _runs(marks, shortest=1)
    hatch = bool(marks.sum() > 0.01 * max(int(inner.sum()), 1) and thin
                 and float(np.median(thin)) < 0.6 * width)
    seed = zlib.crc32((name or str(outline.astype(int).tolist())).encode("utf8"))
    return GearStyle(
        (int(outline[0]), int(outline[1]), int(outline[2])),
        (int(fill[0]), int(fill[1]), int(fill[2])), width, seed, _wobble(solid, width), hatch,
    )


def _wobbly(points: list[Point], amount: float, chance: random.Random) -> list[Point]:
    """``points`` moved a little, smoothly along the line, as a hand does."""

    phase, speed = chance.uniform(0, math.tau), chance.uniform(0.6, 1.4)
    return [(x + amount * math.sin(phase + speed * i * 0.9) + chance.uniform(-0.3, 0.3) * amount,
             y + amount * math.cos(phase * 1.3 + speed * i * 0.7)
             + chance.uniform(-0.3, 0.3) * amount)
            for i, (x, y) in enumerate(points)]


def _pencil(layer: Image.Image, points: list[Point], colour: tuple[int, int, int], wide: float,
            chance: random.Random, passes: int = _PASSES, closed: bool = False,
            wobble: float = 0.22) -> None:
    """A crayon line gone over a few times, each time a little off the last."""

    draw = ImageDraw.Draw(layer)
    for _ in range(passes):
        line = _wobbly(points, wobble * wide, chance)
        if closed:
            line = [*line, line[0]]
        shade = chance.randint(-14, 10)
        tone = tuple(min(max(v + shade, 0), 255) for v in colour)
        draw.line(line, fill=(*tone, chance.randint(215, 255)),
                  width=max(1, round(wide * chance.uniform(0.75, 1.0))), joint="curve")


def _circle(centre: Point, radius: float, count: int = 36) -> list[Point]:
    return [(centre[0] + radius * math.cos(math.tau * i / count),
             centre[1] + radius * math.sin(math.tau * i / count)) for i in range(count)]


def _grained(layer: Image.Image, seed: int) -> Image.Image:
    """The paper's grain in the crayon: specks where the crayon skipped."""

    noise = np.random.default_rng(seed).uniform(0.72, 1.0, (layer.height, layer.width))
    grain = Image.fromarray((noise * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(0.6))
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), grain))
    return layer


def _wheel(style: GearStyle, radius: float) -> Image.Image:
    """The part of the wheel that looks the same however it turns (tyre, fill, scribbles, hub),
    on its own square."""

    key = round(radius)
    if key in style.wheels:
        return style.wheels[key]
    tyre = max(1.5, 1.6 * style.width)
    side = math.ceil(2 * radius + 2 * tyre) + 2
    centre = (side / 2, side / 2)
    box = (centre[0] - radius, centre[1] - radius, centre[0] + radius, centre[1] + radius)
    layer = Image.new("RGBA", (side, side))
    chance = random.Random(style.seed * 31 + key)
    ImageDraw.Draw(layer).ellipse(box, fill=(*style.fill, 235 if style.hatch else 200))
    scribbles = Image.new("RGBA", layer.size)
    for _ in range(9 if style.hatch else 0):  # slanted strokes colouring the wheel in
        y = chance.uniform(-0.8, 0.8) * radius
        x = math.sqrt(max(radius * radius - y * y, 0.0))
        _pencil(scribbles, [(centre[0] - x, centre[1] + y + 0.3 * x),
                            (centre[0] + x, centre[1] + y - 0.3 * x)],
                style.outline, 0.7 * style.width, chance, passes=1, wobble=style.wobble)
    disc = Image.new("L", layer.size)
    ImageDraw.Draw(disc).ellipse(box, fill=170)
    scribbles.putalpha(ImageChops.multiply(scribbles.getchannel("A"), disc))
    layer.alpha_composite(scribbles)
    _pencil(layer, _circle(centre, radius - tyre / 2), style.outline, tyre, chance, closed=True,
            wobble=style.wobble)
    _pencil(layer, _circle(centre, _HUB * radius, 18), style.outline, 0.8 * style.width, chance,
            passes=2, closed=True, wobble=style.wobble)
    wheel = _grained(layer, style.seed + key)
    style.wheels[key] = wheel
    return wheel


def drawn(canvas: Image.Image, style: GearStyle, legs: list[Leg], turn: float,
          down: float) -> Image.Image:
    """``canvas`` (the posed plane) with the gear under it. ``turn``: how far the wheels have
    turned (radians); ``down``: 1 with the gear down on the ground, 0 drawn up into the belly."""

    down = max(0.0, min(1.0, down))
    if down <= 0 or not legs:
        return canvas
    under = Image.new("RGBA", canvas.size)
    for index, (top, centre, wheel_radius) in enumerate(legs):
        radius = max(wheel_radius, 3.2 * style.width)  # room for the hub inside a thick tyre
        # Drawn up, the strut shortens into the belly and takes the wheel with it.
        x = centre[0]
        y = top[1] + (centre[1] - top[1]) * down
        strut = Image.new("RGBA", canvas.size)
        steps = 6
        _pencil(strut, [(top[0] + (x - top[0]) * i / steps,
                         top[1] - style.width + (y - top[1] + style.width) * i / steps)
                        for i in range(steps + 1)],
                style.outline, _STRUT * style.width, random.Random(style.seed * 7 + index),
                wobble=style.wobble)
        under.alpha_composite(_grained(strut, style.seed + 101 + index))
        wheel = _wheel(style, radius).copy()
        middle = (wheel.width / 2, wheel.height / 2)
        reach = radius - 1.6 * style.width
        for spoke in range(3):  # spokes from the hub that turn with the wheel
            angle = turn + spoke * math.tau / 3
            _pencil(wheel, [(middle[0] + _HUB * radius * math.cos(angle),
                             middle[1] + _HUB * radius * math.sin(angle)),
                            (middle[0] + reach * math.cos(angle),
                             middle[1] + reach * math.sin(angle))],
                    style.outline, 0.7 * style.width, random.Random(style.seed + spoke),
                    passes=2, wobble=style.wobble)
        under.alpha_composite(wheel, (round(x - wheel.width / 2), round(y - wheel.height / 2)))
    if down < 1:
        under.putalpha(under.getchannel("A").point(lambda v: round(v * down)))
    under.alpha_composite(canvas)
    return under


__all__ = ["GROW", "GearStyle", "Leg", "drawn", "plain", "style_of"]
