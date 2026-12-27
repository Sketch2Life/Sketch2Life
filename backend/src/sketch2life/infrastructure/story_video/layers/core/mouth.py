"""The mouth a child drew, opened for a call.

The drawn mouth is a dark line on the head, under the nose. Opening it lets the jaw drop: what the
child drew below that line, the line itself included, moves down, most in the middle and not at
all at the two ends, while the line also stays where it is as the upper lip. Both lips are so the
child's own stroke, in its own colour and weight, and only the small gap between them is filled,
dark. A drawing with no such line keeps its face as it is. Pure code over the pixels of the
drawing.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Final

from PIL import Image, ImageFilter

_DARK: Final = 90  # a pixel darker than this may belong to a drawn line
_SOLID: Final = 128
_INSIDE: Final = (104, 30, 40)  # the dark of an open mouth, mixed half with the line's own colour
_DROP: Final = 0.4  # of the line's length: how far the jaw drops when the mouth is wide open
_ROUND: Final = 0.75  # under 1 the opening is rounder, nearer its ends
_CHIN: Final = 0.12  # of the head's height below its box: down to here the jaw moves as one
_WEIGHT: Final = 0.04  # of the head's height: a line's weight when it could not be measured
_INK: Final = (45, 28, 28)

Box = tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class Mouth:
    # The drawn line from one end to the other, in shares of the head's box.
    line: tuple[tuple[float, float], ...]
    weight: float = _WEIGHT  # how thick the line is drawn, as a share of the head's height
    ink: tuple[int, int, int] = _INK  # its colour


def _blots(dark: set[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """The connected groups of dark pixels."""

    left = set(dark)
    groups = []
    while left:
        first = left.pop()
        group, edge = [first], [first]
        while edge:
            x, y = edge.pop()
            for near in ((x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                if near in left:
                    left.remove(near)
                    group.append(near)
                    edge.append(near)
        groups.append(group)
    return groups


def find_mouth(subject: Image.Image, head: Box) -> Mouth | None:
    """The mouth line of a drawing whose head is at ``head`` (shares of the drawing): the widest
    flat dark stroke that lies under the nose and wholly inside the drawing, or nothing.
    """

    width, height = subject.size
    left, top = max(0, math.floor(head[0] * width)), max(0, math.floor(head[1] * height))
    right, bottom = min(width, math.ceil(head[2] * width)), min(height, math.ceil(head[3] * height))
    if right - left < 16 or bottom - top < 16:
        return None
    crop = subject.convert("RGBA").crop((left, top, right, bottom))
    wide, tall = crop.size
    light = list(crop.convert("L").getdata())
    alpha = list(crop.getchannel("A").getdata())
    dark = {(at % wide, at // wide) for at, value in enumerate(light)
            if value < _DARK and alpha[at] > _SOLID}
    blots = _blots(dark)

    def box(group: list[tuple[int, int]]) -> tuple[int, int, int, int]:
        xs, ys = [x for x, _ in group], [y for _, y in group]
        return min(xs), min(ys), max(xs) + 1, max(ys) + 1

    def inside(group: list[tuple[int, int]]) -> bool:
        # A line on the edge of the drawing is its outline.
        return all(
            0 <= x + dx < wide and 0 <= y + dy < tall
            and alpha[(y + dy) * wide + x + dx] > _SOLID
            for x, y in group[::3] for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3))
        )

    def filled(group: list[tuple[int, int]]) -> float:
        a, b, c, d = box(group)
        return len(group) / ((c - a) * (d - b))

    # The nose: the largest filled dark patch in the lower two thirds of the head. Thin lines are
    # taken off first, so a nose that an outline runs into is still found.
    thick = Image.new("L", crop.size)
    thick.putdata([255 if (at % wide, at // wide) in dark else 0 for at in range(wide * tall)])
    thick = thick.filter(ImageFilter.MinFilter(5))
    cores = {(at % wide, at // wide) for at, value in enumerate(thick.getdata()) if value}
    noses = [g for g in _blots(cores) if filled(g) > 0.3 and box(g)[3] > 0.33 * tall and len(g) > 8]
    if not noses:
        return None
    nose = box(max(noses, key=len))
    nose_x, nose_y = (nose[0] + nose[2]) / 2, (nose[1] + nose[3]) / 2
    strokes = []
    for group in blots:
        a, b, c, d = box(group)
        if (0.08 * wide <= c - a <= 0.6 * wide and c - a >= 1.2 * (d - b)
                and filled(group) < 0.6 and (b + d) / 2 > nose_y
                and abs((a + c) / 2 - nose_x) < 0.55 * wide and d - nose_y < 0.45 * tall
                and inside(group)):
            strokes.append(group)
    if not strokes:
        return None
    stroke = max(strokes, key=lambda g: box(g)[2] - box(g)[0])
    a, _b, c, _d = box(stroke)
    line = []
    for step in range(9):
        x = a + (c - 1 - a) * step / 8
        near = [y for px, y in stroke if abs(px - x) <= 2]
        if near:
            line.append(((left + x) / width, (top + sum(near) / len(near)) / height))
    if len(line) < 3:
        return None
    across = (head[2] - head[0]), (head[3] - head[1])
    # The line's weight: how many of its pixels stand over one another, in the middle column.
    columns: dict[int, int] = {}
    for x, _y in stroke:
        columns[x] = columns.get(x, 0) + 1
    weight = sorted(columns.values())[len(columns) // 2]
    colours = crop.convert("RGB").load()
    ink = tuple(
        round(sum(colours[x, y][band] for x, y in stroke) / len(stroke)) for band in range(3)
    )
    return Mouth(
        tuple(((x - head[0]) / across[0], (y - head[1]) / across[1]) for x, y in line),
        weight=weight / (across[1] * height), ink=(ink[0], ink[1], ink[2]),
    )


def open_mouth(layer: Image.Image, head: Box, mouth: Mouth, amount: float) -> Image.Image:
    """``layer`` with the mouth open by ``amount`` (0 shut, 1 wide). ``head`` is the head's box
    in the layer, in pixels.
    """

    wide, tall = head[2] - head[0], head[3] - head[1]
    upper = [(head[0] + x * wide, head[1] + y * tall) for x, y in mouth.line]
    across = upper[-1][0] - upper[0][0]
    deep = _DROP * across * min(max(amount, 0.0), 1.0)
    if across < 3 or deep < 0.4:
        return layer
    half = max(1.0, mouth.weight * tall / 2 + 0.5)  # from the middle of the line to its edge
    chin = head[3] + _CHIN * tall  # the jaw moves as one down to here
    fade = max(3 * deep, 0.25 * tall)  # below it the move dies away, so nothing tears
    left = max(0, math.floor(upper[0][0]))
    right = min(layer.width, math.ceil(upper[-1][0]) + 1)
    top = max(0, math.floor(min(y for _, y in upper) - half) - 1)
    bottom = min(layer.height, math.ceil(chin + fade) + 1)
    if right - left < 2 or bottom - top < 2:
        return layer
    result = layer.convert("RGBA").copy()
    region = result.crop((left, top, right, bottom))
    seen, rows = region.load(), region.height
    inside = tuple((a + b) / 2 for a, b in zip(mouth.ink, _INSIDE, strict=True))
    for column in range(region.width):
        x = left + column
        share = min(max((x - upper[0][0]) / across, 0.0), 1.0)
        drop = deep * math.sin(math.pi * share) ** _ROUND
        if drop < 0.05:
            continue
        after = next((at for at, (px, _) in enumerate(upper) if px >= x), len(upper) - 1)
        (ax, ay), (bx, by) = upper[max(after - 1, 0)], upper[after]
        line = ay if bx <= ax else ay + (by - ay) * min(max((x - ax) / (bx - ax), 0.0), 1.0)
        cut = line - half - top  # the upper edge of the line, in the region's rows
        # The column as it is drawn, colour weighed by how solid it is.
        drawn = []
        for y in range(rows):
            r, g, b, a = seen[column, y]
            drawn.append((r * a / 255, g * a / 255, b * a / 255, float(a)))
        firm, slow = chin - top, drop / fade
        for y in range(max(0, math.floor(cut)), rows):
            # Where this row of the dropped jaw comes from.
            if y <= firm + drop:
                source = y - drop
            elif y >= firm + fade:
                source = float(y)
            else:
                source = (y - drop * (1 + firm / fade)) / (1 - slow)
            low = min(max(math.floor(source), 0), rows - 1)
            high, part = min(low + 1, rows - 1), min(max(source - low, 0.0), 1.0)
            moved = [drawn[low][band] * (1 - part) + drawn[high][band] * part for band in range(4)]
            jaw = min(max(y - (cut + drop) + 0.5, 0.0), 1.0)  # the dropped jaw is here
            lip = 1 - min(max(y - (cut + 2 * half) + 0.5, 0.0), 1.0)  # the upper lip is here
            shown = []
            for band in range(4):
                dark = 255.0 if band == 3 else inside[band]
                kept = drawn[y][band] * lip + dark * (1 - lip)
                shown.append(moved[band] * jaw + kept * (1 - jaw))
            solid = shown[3]
            seen[column, y] = (
                (0, 0, 0, 0) if solid < 0.5 else
                (round(min(255, shown[0] * 255 / solid)), round(min(255, shown[1] * 255 / solid)),
                 round(min(255, shown[2] * 255 / solid)), round(min(255, solid)))
            )
    result.paste(region, (left, top))
    return result


__all__ = ["Mouth", "find_mouth", "open_mouth"]
