"""The look of a teaching label: a paper tag with a wobbly crayon outline, and a short crayon
line to what it names, ending in a small drawn dot. Drawn by hand-like strokes, never by a
clean box, so that a label belongs to the crayon world of the picture.
"""

from __future__ import annotations

import hashlib
import math
import random
from typing import Final

from PIL import Image, ImageDraw, ImageFilter

PAPER: Final = (255, 246, 214)  # soft yellow-cream paper
CRAYON: Final = (96, 56, 28)  # dark brown crayon: outline, line and the word
_SCALE: Final = 3  # the tag is drawn this much larger and scaled down: soft crayon edges


def _seed(text: str) -> int:
    return int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:4], "big")


def wobbly(
    points: list[tuple[float, float]], amount: float, chance: random.Random, *,
    closed: bool = False,
) -> list[tuple[float, float]]:
    """A path as a hand draws it: it sways slowly to one side and the other (a few long waves,
    never a jagged edge), and never the same way twice."""

    count = max(len(points), 2)
    cx = sum(x for x, _ in points) / count
    cy = sum(y for _, y in points) / count
    waves = [(chance.choice((2, 3)), chance.uniform(0, math.tau), 0.6),
             (chance.choice((5, 7)), chance.uniform(0, math.tau), 0.4)]
    swayed = []
    for index, (x, y) in enumerate(points):
        share = index / count
        push = amount * sum(part * math.sin(math.tau * turns * share + phase)
                            for turns, phase, part in waves)
        far = max(math.hypot(x - cx, y - cy), 1.0)
        swayed.append((x + (x - cx) / far * push, y + (y - cy) / far * push))
    return [*swayed, swayed[0]] if closed else swayed


def _outline(
    width: float, height: float, radius: float, chance: random.Random,
) -> list[tuple[float, float]]:
    """The rim of a rounded tag, in steps a pencil might take."""

    points: list[tuple[float, float]] = []
    corners = (
        (width - radius, radius, -90), (width - radius, height - radius, 0),
        (radius, height - radius, 90), (radius, radius, 180),
    )
    step = max(radius / 3, 4.0)
    for cx, cy, start in corners:
        for k in range(7):
            angle = math.radians(start + 90 * k / 6)
            points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    dense: list[tuple[float, float]] = []
    for (x0, y0), (x1, y1) in zip(points, [*points[1:], points[0]], strict=True):
        count = max(1, round(math.hypot(x1 - x0, y1 - y0) / step))
        dense += [(x0 + (x1 - x0) * i / count, y0 + (y1 - y0) * i / count) for i in range(count)]
    return dense


def tag(text: str, size: tuple[int, int], unit: float) -> tuple[Image.Image, Image.Image]:
    """The tag's paper (RGB) and its mask (L) for a label of ``size`` pixels. ``unit`` is the
    frame height over 240: about the width of a thin line."""

    chance = random.Random(_seed(text) ^ size[0] * 7919 ^ size[1])
    scale = _SCALE
    width, height = size[0] * scale, size[1] * scale
    wide = max(2, round(unit * 1.6 * scale))
    margin = wide
    paper = Image.new("RGB", (width, height), PAPER)
    grain = ImageDraw.Draw(paper)
    for _ in range(round(width * height / (260 * scale))):
        x, y = chance.uniform(0, width), chance.uniform(0, height)
        long = chance.uniform(5, 14) * scale
        shade = chance.choice((-14, -8, 8, 10))
        tone = tuple(min(max(v + shade, 0), 255) for v in PAPER)
        grain.line((x, y, x + long, y - long * 0.5), fill=tone, width=max(1, scale))
    mask = Image.new("L", (width, height), 0)
    rim = _outline(width - 2 * margin, height - 2 * margin, (height - 2 * margin) / 3, chance)
    rim = [(x + margin, y + margin) for x, y in rim]
    ImageDraw.Draw(mask).polygon(wobbly(rim, wide * 0.5, chance), fill=255)
    drawn = ImageDraw.Draw(paper)
    # Two rounds of the crayon round the tag, a little apart, as a child goes over a line twice.
    for tone, shift, amount in ((CRAYON, 0.0, 0.5), ((150, 96, 52), 0.9, 0.9)):
        path = wobbly(rim, wide * amount, chance, closed=True)
        path = [(x + shift * scale, y + shift * scale * 0.6) for x, y in path]
        drawn.line(path, fill=tone, width=max(2, round(wide * (1.0 if shift == 0 else 0.55))),
                   joint="curve")
    return (
        paper.resize(size, Image.Resampling.LANCZOS),
        mask.filter(ImageFilter.GaussianBlur(scale * 0.6)).resize(size, Image.Resampling.LANCZOS),
    )


def line(
    draw: ImageDraw.ImageDraw, start: tuple[float, float], end: tuple[float, float], width: int,
    colour: tuple[int, int, int], seed: str, *, dot: bool = True,
) -> None:
    """A short crayon line from ``start`` to ``end`` that bends a little on the way and ends in
    a small drawn dot."""

    chance = random.Random(_seed(seed))
    x0, y0 = start
    x1, y1 = end
    length = max(math.hypot(x1 - x0, y1 - y0), 1.0)
    nx, ny = -(y1 - y0) / length, (x1 - x0) / length
    steps = max(3, round(length / 6))
    bend = chance.choice((-1, 1)) * min(length * 0.04, 1.5 * width)
    turns, phase = chance.choice((1.5, 2.0)), chance.uniform(0, math.tau)
    strokes = ((colour, 0.0, width + 1), (_lighter(colour), 0.9, max(1, width - 1)))
    for tone, shift, thick in strokes:
        path = []
        for i in range(steps + 1):
            share = i / steps
            swing = math.sin(math.tau * turns * share + phase)
            sway = 0.3 * width * swing * math.sin(math.pi * share)
            side = bend * math.sin(math.pi * share) + sway
            path.append((x1 * share + x0 * (1 - share) + nx * (side + shift),
                         y1 * share + y0 * (1 - share) + ny * (side + shift)))
        draw.line(path, fill=tone, width=max(1, thick), joint="curve")
    if dot:
        radius = width * 2.0
        round_ = [
            (x1 + (radius + chance.uniform(-0.4, 0.4) * width) * math.cos(a),
             y1 + (radius + chance.uniform(-0.4, 0.4) * width) * math.sin(a))
            for a in (k * math.tau / 10 for k in range(10))
        ]
        draw.polygon(round_, fill=colour)


def _lighter(colour: tuple[int, int, int]) -> tuple[int, int, int]:
    return (
        min(colour[0] + 55, 255), min(colour[1] + 45, 255), min(colour[2] + 40, 255),
    )
