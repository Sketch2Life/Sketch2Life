"""The world behind the drawing in layers, with a ground line (FEAT-099 P4).

Two sources. A place can be drawn here, repeatably and without a model: the far layers drift slowly
while the ground holds still. Or it can be a painted picture from a set in which every picture has
been looked at: only entries marked ``APPROVED`` whose file is unchanged are used. A strip of ground
can lie in front of the feet.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageOps

from sketch2life.domain.layer_places import PLACES

GROUND_LOWEST: Final = 0.82  # captions are burned below this line
GROUND_HIGHEST: Final = 0.62
_GROUND: Final = 0.79
MANIFEST: Final = "manifest.json"

Colour = tuple[int, int, int]


@dataclass(frozen=True)
class Layer:
    image: Image.Image  # RGBA, at least as wide as the frame plus twice the drift
    drift: float = 0.0  # pixels each way
    period: float = 24.0  # seconds


@dataclass(frozen=True)
class Backdrop:
    place: str
    ground_y: float  # where feet stand, as a share of the height
    size: tuple[int, int]
    layers: tuple[Layer, ...]  # far to near
    front: Image.Image | None = None  # RGBA, the frame's size, laid over the feet

    def at(self, seconds: float) -> Image.Image:
        picture = Image.new("RGB", self.size, (255, 255, 255))
        for layer in self.layers:
            spare = (layer.image.width - self.size[0]) // 2
            shift = round(layer.drift * math.sin(2 * math.pi * seconds / layer.period))
            picture.paste(layer.image, (shift - spare, 0), layer.image)
        return picture


# ----------------------------------------------------------------- drawn places
def _gradient(size: tuple[int, int], top: Colour, bottom: Colour) -> Image.Image:
    fade = Image.linear_gradient("L").resize((1, size[1]))
    strip = ImageOps.colorize(fade, top, bottom).convert("RGBA")
    return strip.resize(size, Image.Resampling.NEAREST)


def _crayon_texture(
    size: tuple[int, int], seed: str, *, horizontal: bool, sky: float = 0.0,
) -> Image.Image:
    """Sparse wax strokes over a mottled wash, finished with fine paper grain. Strokes above
    ``sky`` (a share of the height; a drawn place's horizon) lie flatter and fainter: steep, dark
    ones there read as falling rain. They are mapped from the same draws, so every other stroke
    and the grain stay as without ``sky``.
    """

    width, height = size
    jitter = random.Random(seed)
    coarse = (max(2, width // 38), max(2, height // 25))
    wash = Image.frombytes("L", coarse, jitter.randbytes(math.prod(coarse)))
    wash = wash.point([119 + value // 14 for value in range(256)])
    small = (max(1, width // 2), max(1, height // 2))
    wash = wash.resize(small, Image.Resampling.BILINEAR)
    strokes = ImageDraw.Draw(wash)
    short = max(1, small[1] / 165)
    for _ in range(850):
        x = jitter.uniform(-0.06, 1.0) * small[0]
        y = jitter.uniform(0, small[1])
        reach = jitter.uniform(2.0, 8.5) * short
        quiet = y >= small[1] * GROUND_LOWEST
        tone = jitter.randint(120, 140) if quiet else jitter.randint(99, 161)
        tilt = jitter.uniform(-0.16, 0.2) if quiet or horizontal else jitter.uniform(-0.9, -0.33)
        if y < small[1] * sky:  # fainter and flatter, from the same draws: the stream is kept
            tone = 112 + (tone - 99) * 36 // 62
            if not horizontal:
                tilt = -0.3 + (tilt + 0.9) * 0.42 / 0.57
        if not (quiet or horizontal) and jitter.random() < 0.19:
            tilt *= -0.55
        for trail in range(jitter.randint(2, 4)):
            start = x + jitter.uniform(-0.35, 0.35) * reach
            line_y = y + trail * short
            end = start + reach * jitter.uniform(0.45, 1.0)
            strokes.line(
                (start, line_y, end, line_y + (end - start) * tilt), fill=tone + 2 * trail,
            )
    wash = wash.resize(size, Image.Resampling.BICUBIC)
    grain = Image.frombytes("L", size, jitter.randbytes(width * height))
    grain = grain.point([119 + value // 14 for value in range(256)])
    pigment = ImageChops.add(wash, grain, offset=-128)
    return Image.merge("RGBA", (pigment, pigment, pigment, Image.new("L", size, 128)))


def _textured(image: Image.Image, texture: Image.Image) -> Image.Image:
    # Add signed pigment variation without changing coverage or the moving layer's silhouette.
    bounds = image.getbbox()
    if bounds is None:
        return image
    if bounds == (0, 0, *image.size):
        return ImageChops.add(image, texture, offset=-128)
    image.paste(ImageChops.add(image.crop(bounds), texture.crop(bounds), offset=-128), bounds)
    return image


class _Painter:
    """Crayon-like shapes on one transparent layer."""

    def __init__(self, size: tuple[int, int], seed: str, *, stroke_alpha: int = 255) -> None:
        self.width, self.height = size
        self.image = Image.new("RGBA", size, (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.image)
        self.jitter = random.Random(seed)
        self.line = max(2, size[1] // 180)
        self.stroke_alpha = stroke_alpha

    def shape(self, points: Sequence[tuple[float, float]], fill: Colour) -> None:
        """A filled outline in shares of the frame, waxy at its edge."""

        placed = self._path([*points, points[0]])
        self.draw.polygon(placed, fill=(*fill, 255))
        edge = tuple(round(channel * 0.87 + 10) for channel in fill)
        self.draw.line(placed, fill=(*edge, 255), width=self.line, joint="curve")

    def _path(self, points: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
        placed = [(x * self.width, y * self.height) for x, y in points]
        wavering = []
        for (x, y), (end_x, end_y) in zip(placed, placed[1:], strict=False):
            span = math.hypot(end_x - x, end_y - y)
            steps = max(1, round(span / max(8, 0.04 * self.height)))
            for step in range(steps):
                offset = min(span * 0.1, self.height * 0.0026)
                fraction = step / steps
                wavering.append((
                    x + (end_x - x) * fraction + self.jitter.uniform(-offset, offset),
                    y + (end_y - y) * fraction + self.jitter.uniform(-offset, offset),
                ))
        wavering.append(wavering[0] if points[0] == points[-1] else placed[-1])
        return wavering

    def mark(
        self, points: Sequence[tuple[float, float]], colour: Colour, *, weight: float = 1.0,
    ) -> None:
        width = max(1, round(self.line * weight))
        self.draw.line(self._path(points), fill=(*colour, 255), width=width)

    def box(self, left: float, top: float, right: float, bottom: float, fill: Colour) -> None:
        self.shape([(left, top), (right, top), (right, bottom), (left, bottom)], fill)

    def blob(self, x: float, y: float, across: float, down: float, fill: Colour) -> None:
        around = [
            (
                x + across * math.cos(turn) * (1 + self.jitter.uniform(-0.07, 0.07)),
                y + down * math.sin(turn) * (1 + self.jitter.uniform(-0.07, 0.07)),
            )
            for turn in (2 * math.pi * step / 24 for step in range(24))
        ]
        self.shape(around, fill)

    def strokes(self, top: float, bottom: float, colour: Colour, count: int, reach: float) -> None:
        for _ in range(count):
            x = self.jitter.uniform(0, self.width)
            y = self.jitter.uniform(top * self.height, bottom * self.height)
            length = self.jitter.uniform(0.4, 1.0) * reach * self.height
            self.draw.line(
                (x, y, x + self.jitter.uniform(-0.4, 0.4) * length, y - length),
                fill=(*colour, self.stroke_alpha),
                width=self.jitter.randint(1, self.line),
            )

    def cloud(self, x: float, y: float, across: float, down: float, colour: Colour) -> None:
        outline = (
            (-1.0, 0.37), (-0.94, -0.10), (-0.76, -0.36), (-0.52, -0.32),
            (-0.38, -0.88), (-0.11, -1.0), (0.16, -0.77), (0.29, -0.24),
            (0.47, -0.41), (0.72, -0.22), (0.79, 0.10), (0.97, 0.20),
            (1.0, 0.54), (0.74, 0.78), (0.26, 0.88), (-0.24, 0.95), (-0.79, 0.83),
        )
        self.shape([(x + dx * across, y + dy * down) for dx, dy in outline], colour)


def _band(
    top: float, bottom: float, wave: float, jitter: random.Random,
) -> list[tuple[float, float]]:
    """A strip across the whole layer with an uneven upper edge."""

    upper = [(step / 12 * 1.08 - 0.04, top + jitter.uniform(-wave, wave)) for step in range(13)]
    return [*upper, (1.04, bottom), (-0.04, bottom)]


def drawn_backdrop(place: str, size: tuple[int, int], seed: int = 7) -> Backdrop:
    """A place drawn on the CPU; the same call gives the same picture."""

    place = place if place in PLACES else "meadow"
    width, height = size
    spare = max(16, width // 40)
    wide = (width + 2 * spare, height)
    key = f"{place}/{seed}"
    jitter = random.Random(key)
    sky = {
        "water": ((125, 195, 207), (66, 129, 169)),
        "night": ((43, 52, 96), (91, 99, 140)),
        "room": ((249, 227, 196), (234, 197, 160)),
        "sky": ((146, 198, 231), (238, 242, 231)),
        "forest": ((175, 198, 175), (244, 232, 188)),
        "garden": ((181, 216, 225), (245, 237, 204)),
        "road": ((166, 198, 216), (235, 231, 211)),
        "beach": ((145, 202, 230), (224, 239, 230)),
        "snow": ((183, 209, 225), (237, 242, 241)),
        "mountain": ((160, 200, 224), (232, 239, 226)),
    }.get(place, ((184, 217, 234), (248, 241, 211)))
    flat = place in ("water", "pond", "room", "beach", "snow")
    texture = _crayon_texture(wide, key + "/paper", horizontal=flat)
    # Only the sky's own wash gets the fainter, flatter strokes; things drawn on it keep theirs.
    sky_texture = _crayon_texture(wide, key + "/paper", horizontal=flat, sky=_GROUND - 0.07)
    layers = [Layer(_textured(_gradient(wide, *sky), sky_texture))]
    far, ground = _Painter(wide, key + "/far"), _Painter(wide, key + "/ground")
    front = _Painter(size, key + "/front", stroke_alpha=165)
    drift, period = spare * 0.35, 29.0
    horizon = _GROUND - 0.07
    if place in ("meadow", "garden", "road", "sky", "farm", "pond", "beach", "snow", "mountain"):
        clouds = _Painter(wide, key + "/clouds")
        for x, y in ((0.12, 0.12), (0.52, 0.2), (0.86, 0.09)):
            clouds.cloud(x, y + 0.01, 0.091, 0.062, (225, 232, 222))
            clouds.cloud(x - 0.008, y - 0.005, 0.077, 0.054, (247, 245, 229))
        cloud_drift = spare * (0.9 if place == "sky" else 0.6)
        layers.append(Layer(_textured(clouds.image, texture), cloud_drift, 23.0))
    if place == "beach":
        far.shape(_band(0.43, 1.02, 0.002, jitter), (108, 174, 200))
        for _ in range(28):
            x, y = jitter.random(), jitter.uniform(0.46, horizon - 0.025)
            far.mark([(x, y), (x + 0.025, y - 0.003), (x + 0.05, y)], (186, 218, 218))
        ground.shape(_band(horizon, 1.02, 0.009, jitter), (235, 217, 169))
        ground.strokes(horizon + 0.04, 0.89, (215, 195, 151), 75, 0.01)
        front.strokes(_GROUND + 0.004, _GROUND + 0.014, (210, 190, 149), 30, 0.008)
    elif place == "snow":
        far.shape(_band(horizon - 0.11, 1.02, 0.025, jitter), (211, 227, 229))
        for x, top in ((0.12, 0.32), (0.25, 0.39), (0.79, 0.34), (0.9, 0.41)):
            far.shape([(x - 0.055, horizon), (x, top), (x + 0.055, horizon)], (126, 162, 150))
            far.mark([(x - 0.03, top + 0.18), (x, top + 0.14), (x + 0.03, top + 0.18)],
                     (235, 243, 239), weight=2)
        ground.shape(_band(horizon, 1.02, 0.012, jitter), (235, 243, 243))
        ground.strokes(horizon + 0.04, 0.89, (203, 222, 230), 70, 0.008)
        front.strokes(_GROUND + 0.004, _GROUND + 0.014, (201, 219, 226), 25, 0.008)
    elif place == "mountain":
        far.shape([(-0.05, horizon), (0.23, 0.24), (0.48, horizon)], (163, 183, 188))
        far.shape([(0.21, horizon), (0.58, 0.18), (0.92, horizon)], (151, 175, 178))
        far.shape([(0.62, horizon), (0.86, 0.32), (1.05, horizon)], (176, 193, 182))
        ground.shape(_band(horizon - 0.02, 1.02, 0.025, jitter), (169, 195, 135))
        ground.strokes(horizon + 0.04, 0.89, (130, 163, 100), 110, 0.022)
        front.strokes(_GROUND + 0.004, _GROUND + 0.018, (126, 157, 95), 40, 0.02)
    elif place == "meadow":
        far.shape(_band(horizon - 0.19, 1.02, 0.045, jitter), (176, 199, 162))
        far.shape(_band(horizon - 0.1, 1.02, 0.035, jitter), (166, 195, 133))
        ground.shape(_band(horizon, 1.02, 0.008, jitter), (186, 205, 130))
        ground.strokes(horizon + 0.035, 0.88, (146, 171, 100), 160, 0.024)
        for x, y in ((0.08, 0.75), (0.15, 0.78), (0.20, 0.74), (0.82, 0.77), (0.9, 0.74)):
            ground.mark([(x, y), (x - 0.005, y - 0.032)], (135, 157, 90))
            ground.blob(x - 0.005, y - 0.033, 0.005, 0.007, (231, 216, 142))
        front.strokes(_GROUND + 0.004, _GROUND + 0.018, (139, 163, 95), 48, 0.024)
    elif place == "garden":
        far.shape(_band(horizon - 0.17, 1.02, 0.026, jitter), (183, 202, 152))
        for index in range(9):
            x = index / 8
            far.blob(x, horizon, 0.081, 0.09, (136, 175, 105))
            far.blob(x - 0.026, horizon - 0.029, 0.042, 0.049, (153, 184, 110))
        for _ in range(42):
            x, y = jitter.random(), horizon + jitter.uniform(-0.069, 0.018)
            colour = jitter.choice([(217, 137, 159), (239, 199, 109), (174, 149, 204)])
            far.mark([(x, horizon + 0.034), (x - 0.006, y + 0.018), (x, y)], (102, 141, 81))
            far.blob(x - 0.009, y + 0.022, 0.008, 0.004, (170, 192, 116))
            far.blob(x, y, 0.009, 0.013, colour)
            far.blob(x + 0.001, y + 0.001, 0.003, 0.005, (245, 220, 152))
        ground.shape(_band(horizon + 0.03, 1.02, 0.006, jitter), (168, 196, 121))
        ground.strokes(horizon + 0.05, 0.88, (124, 158, 88), 130, 0.025)
        front.strokes(_GROUND + 0.004, _GROUND + 0.018, (123, 153, 88), 48, 0.022)
    elif place == "road":
        far.shape(_band(horizon - 0.065, 1.02, 0.027, jitter), (180, 191, 150))
        for index in range(7):
            left, tall = index / 7 + 0.02, jitter.uniform(0.1, 0.22)
            colour = jitter.choice([(218, 180, 149), (188, 200, 214), (220, 204, 153)])
            roof = horizon - tall
            far.box(left, roof, left + 0.09, horizon, colour)
            far.shape([(left - 0.008, roof + 0.006), (left + 0.041, roof - 0.055),
                       (left + 0.096, roof + 0.006)], (177, 151, 143))
            for window in (left + 0.014, left + 0.059):
                far.box(window, roof + 0.03, window + 0.018, roof + 0.065, (165, 173, 169))
            far.box(left + 0.038, horizon - 0.053, left + 0.053, horizon, (172, 158, 144))
        ground.shape(_band(horizon - 0.01, 1.02, 0.003, jitter), (179, 194, 132))
        ground.strokes(horizon + 0.029, horizon + 0.036, (148, 169, 109), 90, 0.016)
        ground.shape(_band(_GROUND - 0.035, _GROUND + 0.075, 0.003, jitter), (159, 155, 157))
        ground.mark([(-0.02, 0.767), (0.44, 0.767), (1.02, 0.767)], (191, 183, 171))
        for index in range(10):
            left = index / 10
            ground.box(left, _GROUND + 0.032, left + 0.045, _GROUND + 0.042, (220, 211, 180))
        front.strokes(_GROUND + 0.002, _GROUND + 0.01, (132, 128, 134), 24, 0.008)
    elif place == "water":
        for index in range(6):
            left = index / 6 + jitter.uniform(0.0, 0.08)
            far.draw.polygon(
                [(left * wide[0], 0), ((left + 0.04) * wide[0], 0),
                 ((left - 0.05) * wide[0], height), ((left - 0.12) * wide[0], height)],
                fill=(238, 247, 218, 27),
            )
        ground.shape(_band(0.9, 1.02, 0.014, jitter), (208, 191, 142))
        for side in (0.08, 0.18, 0.81, 0.92):
            for _ in range(5):
                x, y = side + jitter.uniform(-0.04, 0.04), jitter.uniform(0.885, 0.928)
                tip = x + jitter.uniform(-0.03, 0.03)
                ground.mark([(x, y), ((tip + x) / 2, y - 0.07), (tip, y - 0.13)],
                            jitter.choice([(96, 151, 117), (131, 174, 127)]), weight=1.6)
            ground.blob(side, 0.924, 0.034, 0.016, (181, 174, 145))
        for x, y, radius in ((0.14, 0.62, 0.012), (0.17, 0.55, 0.006), (0.88, 0.3, 0.009)):
            far.blob(x, y, radius, radius * 1.6, (162, 208, 211))
        drift, period = spare * 0.8, 11.0
    elif place == "sky":
        far.blob(0.83, 0.26, 0.042, 0.072, (246, 222, 151))
        for x, y in ((0.3, 0.72), (0.74, 0.62)):
            far.cloud(x, y + 0.012, 0.123, 0.095, (213, 227, 226))
            far.cloud(x - 0.012, y - 0.01, 0.112, 0.083, (249, 245, 230))
        drift, period = spare * 0.9, 19.0
    elif place == "night":
        for _ in range(47):
            x, y = jitter.random(), jitter.uniform(0.03, horizon - 0.08)
            far.blob(x, y, 0.0024, 0.004, (215, 208, 158))
        far.blob(0.84, 0.16, 0.061, 0.103, (122, 127, 153))
        far.blob(0.84, 0.16, 0.05, 0.085, (235, 223, 168))
        far.blob(0.821, 0.183, 0.012, 0.013, (221, 208, 157))
        far.shape(_band(horizon - 0.073, 1.02, 0.033, jitter), (92, 118, 122))
        ground.shape(_band(horizon, 1.02, 0.01, jitter), (86, 120, 102))
        ground.strokes(horizon + 0.04, 0.89, (65, 96, 82), 90, 0.022)
        front.strokes(_GROUND + 0.004, _GROUND + 0.016, (67, 96, 79), 40, 0.02)
        drift = spare * 0.15
    elif place == "forest":
        far.shape(_band(horizon - 0.24, 1.02, 0.07, jitter), (156, 181, 125))
        for index in range(14):
            x = index / 13 + 0.028
            far.mark([(x, 0.12), (x + 0.007, 0.37), (x + 0.005, horizon - 0.04)],
                     (145, 156, 117), weight=2.5)
        far.shape(_band(horizon - 0.057, 1.02, 0.018, jitter), (180, 193, 127))
        for index in range(11):
            x = index / 10 + jitter.uniform(-0.025, 0.025)
            thick = jitter.uniform(0.014, 0.024)
            bark = (149, 133, 103) if 3 <= index <= 7 else (132, 109, 88)
            far.shape([(x, horizon + 0.04), (x + 0.004, 0.0), (x + thick, 0.0),
                       (x + thick + 0.006, horizon + 0.04)], bark)
            far.mark([(x + 0.013, horizon), (x + 0.012, 0.38), (x + 0.014, 0.04)],
                     (169, 148, 112))
            if index in (1, 2, 8, 9):
                far.mark([(x + 0.013, 0.39), (x - 0.002, 0.28), (x - 0.027, 0.22)],
                         bark, weight=2.6)
        for index in range(12):
            far.blob(index / 11, jitter.uniform(0.0, 0.14), 0.08, 0.13,
                     jitter.choice([(105, 148, 87), (129, 163, 99), (110, 144, 99)]))
        for x in (0.06, 0.14, 0.22, 0.82, 0.9, 0.97):
            far.blob(x, horizon + 0.015, 0.05, jitter.uniform(0.028, 0.07), (133, 164, 104))
        ground.shape(_band(horizon + 0.02, 1.02, 0.01, jitter), (163, 172, 108))
        ground.strokes(horizon + 0.05, 0.88, (121, 140, 86), 115, 0.028)
        front.strokes(_GROUND + 0.004, _GROUND + 0.02, (120, 135, 84), 52, 0.026)
        drift = spare * 0.2
    elif place == "farm":
        far.shape(_band(horizon - 0.16, 1.02, 0.03, jitter), (183, 197, 147))
        far.shape(_band(horizon - 0.07, 1.02, 0.03, jitter), (174, 190, 124))
        far.box(0.62, horizon - 0.2, 0.80, horizon, (206, 152, 119))
        far.shape([(0.605, horizon - 0.191), (0.711, horizon - 0.31),
                   (0.816, horizon - 0.191)], (158, 111, 98))
        far.box(0.68, horizon - 0.11, 0.74, horizon, (148, 110, 91))
        far.box(0.694, horizon - 0.181, 0.727, horizon - 0.137, (245, 216, 165))
        far.mark([(0.68, horizon - 0.11), (0.74, horizon)], (207, 164, 130))
        far.mark([(0.74, horizon - 0.11), (0.68, horizon)], (207, 164, 130))
        ground.shape(_band(horizon, 1.02, 0.004, jitter), (221, 191, 134))
        for index in range(11):
            x = index / 10
            ground.shape([(x, horizon + 0.02), (x, horizon - 0.07), (x + 0.012, horizon - 0.07),
                          (x + 0.012, horizon + 0.02)], (164, 122, 82))
        for rail in (0.05, 0.015):
            ground.shape([(-0.02, horizon - rail), (1.02, horizon - rail),
                          (1.02, horizon - rail + 0.012), (-0.02, horizon - rail + 0.012)],
                         (180, 138, 96))
        ground.strokes(horizon + 0.05, 0.88, (181, 153, 95), 105, 0.022)
        front.strokes(_GROUND + 0.004, _GROUND + 0.016, (176, 148, 96), 40, 0.02)
    elif place == "pond":
        far.shape(_band(0.39, 1.02, 0.023, jitter), (184, 203, 155))
        far.shape(_band(0.47, 1.02, 0.02, jitter), (147, 181, 121))
        for _ in range(65):
            x = jitter.random()
            top = jitter.uniform(0.415, 0.5)
            tip = x + jitter.uniform(-0.013, 0.013)
            far.mark([(x, 0.53), (x, 0.49), (tip, top)], (117, 154, 92), weight=0.75)
            if top < 0.44 and (x < 0.28 or x > 0.72):
                far.blob(tip, top, 0.0029, 0.012, (162, 124, 91))
        ground.shape(_band(0.52, 1.02, 0.004, jitter), (117, 174, 201))
        for _ in range(35):
            x, y = jitter.random(), jitter.uniform(0.538, 0.741)
            span = jitter.uniform(0.02, 0.065)
            ground.mark([(x, y), (x + span / 2, y - 0.003), (x + span, y)],
                        jitter.choice([(148, 194, 208), (177, 208, 212)]), weight=0.7)
        for x, y in ((0.1, 0.62), (0.2, 0.7), (0.84, 0.66), (0.93, 0.58)):
            ground.blob(x, y, 0.045, 0.018, (114, 161, 99))
            ground.mark([(x, y), (x + 0.035, y - 0.003)], (152, 180, 111))
        ground.shape(_band(horizon + 0.04, 1.02, 0.008, jitter), (162, 187, 115))
        ground.strokes(horizon + 0.08, 0.88, (128, 157, 89), 70, 0.025)
        front.strokes(_GROUND + 0.004, _GROUND + 0.018, (126, 154, 88), 45, 0.022)
    else:  # room
        far.box(0.094, 0.148, 0.346, 0.47, (179, 143, 114))
        far.box(0.1, 0.16, 0.34, 0.46, (174, 204, 212))
        far.cloud(0.151, 0.245, 0.036, 0.023, (218, 223, 204))
        far.shape([(0.1, 0.40), (0.146, 0.376), (0.19, 0.408), (0.25, 0.391),
                   (0.30, 0.365), (0.34, 0.405), (0.34, 0.46), (0.1, 0.46)],
                  (155, 183, 144))
        far.box(0.215, 0.16, 0.225, 0.46, (181, 149, 113))
        far.box(0.10, 0.303, 0.34, 0.314, (181, 149, 113))
        far.box(0.085, 0.46, 0.357, 0.478, (192, 155, 115))
        far.box(0.77, 0.28, 0.873, 0.445, (188, 145, 110))
        far.box(0.778, 0.292, 0.865, 0.432, (232, 218, 178))
        far.blob(0.828, 0.339, 0.014, 0.024, (223, 175, 118))
        far.shape([(0.778, 0.414), (0.816, 0.367), (0.852, 0.40), (0.865, 0.392),
                   (0.865, 0.432), (0.778, 0.432)], (163, 179, 130))
        ground.box(-0.02, horizon - 0.019, 1.02, horizon + 0.004, (191, 149, 111))
        ground.shape(_band(horizon, 1.02, 0.001, jitter), (215, 175, 128))
        for offset in (0.034, 0.075, 0.131, 0.202, 0.288):
            y = horizon + offset
            ground.mark([(-0.02, y), (0.44, y), (1.02, y)], (195, 155, 115), weight=0.8)
        front.strokes(_GROUND + 0.002, _GROUND + 0.006, (181, 145, 107), 24, 0.006)
        drift = 0.0
    layers.append(Layer(_textured(far.image, texture), drift, period))
    layers.append(Layer(_textured(ground.image, texture)))
    shown = front.image if front.image.getchannel("A").getbbox() else None
    return Backdrop(place, _GROUND, size, tuple(layers), shown)


# ----------------------------------------------------------------- painted pictures
def painted_backdrop(
    plate: Image.Image, ground_y: float, size: tuple[int, int], place: str = "meadow"
) -> Backdrop:
    """A painted picture, with its own ground drawn once more over the soles of the feet."""

    whole = ImageOps.fit(plate.convert("RGB"), size, Image.Resampling.LANCZOS).convert("RGBA")
    level = round(ground_y * size[1])
    # Soften the contact at the soles without painting over the shadow below it.
    top, bottom = max(0, level - 2), min(size[1], level + 1)
    cover = Image.new("L", size, 0)
    for row in range(top, bottom):
        cover.paste(round(255 * min(1.0, (row - top + 1) / 4)), (0, row, size[0], row + 1))
    front = whole.copy()
    front.putalpha(cover)
    return Backdrop(place, ground_y, size, (Layer(whole),), front)


@dataclass(frozen=True, slots=True)
class Picture:
    picture_id: str
    place: str
    path: Path
    ground_y: float

    def backdrop(self, size: tuple[int, int]) -> Backdrop:
        with Image.open(self.path) as opened:
            return painted_backdrop(opened.convert("RGB"), self.ground_y, size, self.place)


def approved_entries(directory: Path) -> Iterator[tuple[dict, Path]]:
    """The entries of a set that a person approved and whose file is unchanged since."""

    try:
        entries = json.loads((directory / MANIFEST).read_text(encoding="utf-8"))["pictures"]
    except (OSError, ValueError, KeyError, TypeError):
        return
    root = directory.resolve()
    for entry in entries if isinstance(entries, list) else []:
        try:
            path = (root / entry["file"]).resolve()
            if (
                entry["status"] == "APPROVED"
                and path.is_relative_to(root)
                and hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
            ):
                yield entry, path
        except (OSError, KeyError, TypeError, ValueError):
            continue


def load_reviewed(directory: Path) -> dict[str, list[Picture]]:
    """The approved pictures of a set by place; anything doubtful is left out."""

    found: dict[str, list[Picture]] = {}
    for entry, path in approved_entries(directory):
        try:
            place, ground = entry["place"], float(entry["ground_y"])
            if place not in PLACES or not GROUND_HIGHEST <= ground <= GROUND_LOWEST:
                continue
            found.setdefault(place, []).append(Picture(str(entry["id"]), place, path, ground))
        except (KeyError, TypeError, ValueError):
            continue
    return found


def _entries(directory: Path) -> list[dict]:
    path = directory / MANIFEST
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["pictures"]


def _write(directory: Path, entries: list[dict]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / MANIFEST).write_text(
        json.dumps({"pictures": entries}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def add_draft(
    directory: Path,
    picture_id: str,
    place: str,
    png: bytes,
    *,
    ground_y: float,
    provenance: Mapping[str, object],
) -> None:
    """Keep a newly painted picture as a draft, which the engine does not use."""

    keep_draft(directory, picture_id, png, provenance, place=place, ground_y=ground_y)


def keep_draft(
    directory: Path,
    picture_id: str,
    png: bytes,
    provenance: Mapping[str, object],
    **about: object,
) -> None:
    """A picture kept with its hash and origin, waiting for a person; ``about`` says what it is."""

    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{picture_id}.png").write_bytes(png)
    entry = {
        "id": picture_id, **about, "file": f"{picture_id}.png", "status": "DRAFT",
        "sha256": hashlib.sha256(png).hexdigest(), "provenance": dict(provenance),
    }
    _write(directory, [e for e in _entries(directory) if e["id"] != picture_id] + [entry])


def approve(
    generated: Path, product: Path, ids: Sequence[str], *, approved_by: str, on: str
) -> None:
    """Copy the named drafts into the product set, recorded as approved. Only a person decides."""

    drafts = {entry["id"]: entry for entry in _entries(generated)}
    kept = {entry["id"]: entry for entry in _entries(product)}
    chosen = [drafts[picture_id] for picture_id in ids]
    product.mkdir(parents=True, exist_ok=True)
    for entry in chosen:
        (product / entry["file"]).write_bytes((generated / entry["file"]).read_bytes())
        kept[entry["id"]] = {
            **entry, "status": "APPROVED", "approval": {"by": approved_by, "on": on}
        }
    _write(product, list(kept.values()))


def backdrop_for(
    place: str,
    size: tuple[int, int],
    key: str,
    pictures: Mapping[str, Sequence[Picture]] | None = None,
) -> Backdrop:
    """An approved picture of the place, the same one for the same ``key``; else a drawn one."""

    choices = (pictures or {}).get(place)
    if choices:
        number = int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest()[:4], "big")
        return choices[number % len(choices)].backdrop(size)
    return drawn_backdrop(place, size)


__all__ = [
    "GROUND_HIGHEST", "GROUND_LOWEST", "Backdrop", "Layer", "Picture", "add_draft", "approve",
    "approved_entries", "backdrop_for", "drawn_backdrop", "keep_draft", "load_reviewed",
    "painted_backdrop",
]
