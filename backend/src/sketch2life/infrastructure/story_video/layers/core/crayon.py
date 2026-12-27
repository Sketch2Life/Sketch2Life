"""Shapes and lines coloured as with a crayon, drawn by code."""

from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw


def crayon(
    picture: Image.Image,
    outline: list[tuple[float, float]],
    colour: tuple[int, int, int],
    unit: float,
    *,
    seed: int,
) -> None:
    """A shape coloured in as with a crayon: slanted strokes, lighter and darker, on paper."""

    xs, ys = [x for x, _ in outline], [y for _, y in outline]
    left, top = math.floor(min(xs)), math.floor(min(ys))
    size = (max(1, math.ceil(max(xs)) - left), max(1, math.ceil(max(ys)) - top))
    fill = Image.new("RGB", size, colour)
    draw = ImageDraw.Draw(fill)
    chance = random.Random(seed)
    for _ in range(round(size[0] * size[1] / max(60 * unit * unit, 1.0))):
        x, y = chance.uniform(0, size[0]), chance.uniform(0, size[1])
        long = chance.uniform(8, 20) * unit
        shade = chance.choice((-22, -12, 14, 30, 55))
        tone = tuple(min(max(value + shade, 0), 255) for value in colour)
        draw.line((x, y, x + long, y - long * 0.55), fill=tone, width=max(1, round(2 * unit)))
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).polygon([(x - left, y - top) for x, y in outline], fill=255)
    picture.paste(fill, (left, top), mask)


def stroke(
    picture: Image.Image,
    points: list[tuple[float, float]],
    colour: tuple[int, int, int],
    wide: float,
) -> None:
    """A crayon line: a soft-edged stroke with a paler grain along it."""

    draw = ImageDraw.Draw(picture)
    draw.line(points, fill=colour, width=max(1, round(wide)), joint="curve")
    pale = tuple(min(value + 34, 255) for value in colour)
    draw.line(
        [(x + wide * 0.12, y - wide * 0.18) for x, y in points],
        fill=pale,
        width=max(1, round(wide * 0.28)),
        joint="curve",
    )


__all__ = ["crayon", "stroke"]
