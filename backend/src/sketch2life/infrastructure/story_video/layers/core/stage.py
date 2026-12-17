"""The world behind the drawing: a painted default background and small effects, all repeatable."""

from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw


def default_background(size: tuple[int, int], seed: int = 7) -> Image.Image:
    """A plain sky and ground, used when preparation gave no painted background."""

    width, height = size
    fade = Image.linear_gradient("L").resize(size)
    sky = Image.composite(
        Image.new("RGB", size, (250, 248, 238)), Image.new("RGB", size, (200, 227, 246)), fade
    )
    draw = ImageDraw.Draw(sky)
    ground = round(height * 0.76)
    draw.rectangle((0, ground, width, height), fill=(176, 208, 134))
    jitter = random.Random(seed)
    for _ in range(width // 6):
        x, y = jitter.randrange(width), jitter.randrange(ground, height)
        reach = max(4, height // 60)
        draw.line(
            (x, y, x + jitter.randint(-3, 3), y - jitter.randint(reach // 2, reach)),
            fill=(126, 170, 92),
            width=2,
        )
    return sky


def draw_effect(
    draw: ImageDraw.ImageDraw, effect: str, seconds: float, size: tuple[int, int], strength: float
) -> None:
    """One frame of an effect. ``strength`` (0 to 1) thins it while a fact is being shown."""

    if effect in ("none", "dust") or strength <= 0:
        return
    width, height = size
    unit = height / 720
    jitter = random.Random(effect)  # a text seed is stable between runs
    count = max(12, round(72 * strength)) if effect == "rain" else round(26 * strength)
    for index in range(count):
        x0, y0, phase = jitter.random(), jitter.random(), jitter.random()
        age = (seconds * (0.12 + 0.1 * phase) + y0) % 1.0
        if effect == "rain":
            x, y = (
                ((index % 4 + (x0 - age * .25) % 1) / 4) * width,
                (((index // 4) % 3 + (y0 + seconds * 1.5) % 1) / 3) * height,
            )
            colour = (65, 130, 190)
            end_x, end_y = x - 6 * unit, y + 22 * unit
            thickness = max(2, round(5 * unit))
            draw.line((x, y, end_x, end_y), fill=colour, width=thickness)
            radius = thickness / 2
            for px, py in ((x, y), (end_x, end_y)):
                draw.ellipse((px - radius, py - radius, px + radius, py + radius), fill=colour)
        elif effect == "bubbles":
            x = x0 * width + 14 * unit * math.sin(seconds * 2 + index)
            y, r = (1 - age) * height, (6 + 12 * phase) * unit
            for _ in range(2):
                points = [(x + (r + jitter.uniform(-unit, unit)) * math.cos(t),
                           y + (r + jitter.uniform(-unit, unit)) * math.sin(t))
                          for t in (2 * math.pi * n / 28 for n in range(29))]
                draw.line(points, fill=(150, 195, 220), width=max(1, round(unit)))
        elif effect == "clouds":
            if index >= 5:
                break
            x = (x0 * width + seconds * (18 + 14 * phase) * unit) % (
                width + 200 * unit
            ) - 100 * unit
            y = (0.06 + 0.22 * y0) * height
            for dx, dy, r in ((-34, 6, 24), (0, -6, 34), (36, 6, 26)):
                draw.ellipse((x + (dx - r) * unit, y + (dy - r) * unit,
                              x + (dx + r) * unit, y + (dy + r) * unit),
                             fill=(241, 242, 233))
                for _ in range(30):
                    angle = jitter.uniform(0, 2 * math.pi)
                    distance = r * math.sqrt(jitter.random()) * .85
                    px = x + (dx + distance * math.cos(angle)) * unit
                    py = y + (dy + distance * math.sin(angle)) * unit
                    radius = max(.5, unit * jitter.uniform(1, 3))
                    draw.ellipse((px - radius, py - radius, px + radius, py + radius),
                                 fill=(248, 247, 238))
        elif effect == "leaves":
            x = x0 * width + 34 * unit * math.sin(seconds * 1.5 + index)
            y = age * height * 0.82
            for offset in range(-3, 4):
                reach = 9 - abs(offset)
                draw.line((x - reach * unit, y + offset * unit,
                           x + reach * unit, y + (offset + 1) * unit),
                          fill=(130 + jitter.randrange(20), 170 + jitter.randrange(20), 94),
                          width=max(1, round(2 * unit)))
        else:  # stars and sparkles twinkle in place
            x, y = x0 * width, y0 * height * (0.45 if effect == "stars" else 0.75)
            r = (3 + 9 * abs(math.sin(seconds * (1.5 + 2 * phase) + index))) * unit
            colour = (236, 180, 30) if effect == "stars" else (232, 130, 180)
            for _ in range(3):
                dx, dy = jitter.uniform(-unit, unit), jitter.uniform(-unit, unit)
                draw.line((x - r + dx, y + dy, x + r + dx, y + dy), fill=colour,
                          width=max(1, round(unit)))
                draw.line((x + dx, y - r + dy, x + dx, y + r + dy), fill=colour,
                          width=max(1, round(unit)))


__all__ = ["default_background", "draw_effect"]
