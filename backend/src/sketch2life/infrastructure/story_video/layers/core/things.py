"""The things a story names (FEAT-099 Rev 9): painted ones a person approved, or drawn here in
crayon-like shapes until then.

A drawn thing is the same for the same call. A painted one is a picture on plain paper, cut from it
when loaded; only entries marked ``APPROVED`` whose file is unchanged are used.
"""

from __future__ import annotations

import functools
import hashlib
import math
import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final, cast

from PIL import Image, ImageChops, ImageDraw

from sketch2life.domain.layer_stage import THINGS
from sketch2life.domain.story_video.approved_catalogue import PROPS
from sketch2life.infrastructure.story_video.layers.core.art import cut_subject, paper_mask
from sketch2life.infrastructure.story_video.layers.core.backdrop import (
    _crayon_texture,
    _textured,
    approved_entries,
    keep_draft,
)

Colour = tuple[int, int, int]
_SCALE: Final = 2  # drawn larger and reduced, for a soft edge
# Hung in the air; the others stand on the ground.
HANGING: Final = ("hive", "branch")


class _Crayon:
    def __init__(self, width: int, height: int, seed: str) -> None:
        self.width, self.height = width, height
        self.image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.image)
        self.jitter = random.Random(seed)
        self.line = max(3, height // 45)

    def shape(self, points: list[tuple[float, float]], fill: Colour) -> None:
        """A filled, outlined shape given in shares of the picture, its edge a little uneven."""

        placed = [(x * self.width + self.jitter.uniform(-1.5, 1.5),
                   y * self.height + self.jitter.uniform(-1.5, 1.5)) for x, y in points]
        self.draw.polygon(placed, fill=(*fill, 255))
        mask = Image.new("L", self.image.size)
        ImageDraw.Draw(mask).polygon(placed, fill=255)
        wax = Image.new("RGBA", self.image.size)
        strokes = ImageDraw.Draw(wax)
        for _ in range(max(12, round(self.width * self.height / 450))):
            x = self.jitter.randrange(self.width)
            y = self.jitter.randrange(self.height)
            tone = self.jitter.randint(-22, 38)
            colour = tuple(max(0, min(255, c + tone)) for c in fill)
            strokes.line((x, y, x + self.jitter.uniform(3, self.width * .12),
                          y + self.jitter.uniform(-3, 3)), fill=(*colour, 150),
                         width=max(1, self.line // 2))
        wax.putalpha(ImageChops.darker(wax.getchannel("A"), mask))
        self.image.alpha_composite(wax)

    def blob(self, x: float, y: float, across: float, down: float, fill: Colour) -> None:
        self.shape(
            [
                (
                    x + across * math.cos(turn) * (1 + self.jitter.uniform(-0.06, 0.06)),
                    y + down * math.sin(turn) * (1 + self.jitter.uniform(-0.06, 0.06)),
                )
                for turn in (2 * math.pi * step / 22 for step in range(22))
            ],
            fill,
        )

    def stem(self, points: list[tuple[float, float]], colour: Colour, thick: float) -> None:
        self.draw.line(
            [(x * self.width, y * self.height) for x, y in points],
            fill=(*colour, 255), width=max(2, round(thick * self.height)), joint="curve",
        )


def _flower(pen: _Crayon) -> None:
    pen.stem([(0.5, 0.97), (0.47, 0.7), (0.5, 0.45)], (86, 140, 70), 0.04)
    pen.blob(0.34, 0.72, 0.16, 0.06, (112, 168, 82))
    pen.blob(0.66, 0.66, 0.16, 0.06, (112, 168, 82))
    for step in range(6):
        turn = 2 * math.pi * step / 6
        pen.blob(0.5 + 0.22 * math.cos(turn), 0.3 + 0.18 * math.sin(turn), 0.17, 0.13,
                 (238, 112, 150))
    pen.blob(0.5, 0.3, 0.14, 0.11, (250, 204, 72))


def _yellow_flower(pen: _Crayon) -> None:
    pen.stem([(0.5, 0.97), (0.47, 0.7), (0.5, 0.45)], (86, 140, 70), 0.04)
    pen.blob(0.34, 0.72, 0.16, 0.06, (112, 168, 82))
    pen.blob(0.66, 0.66, 0.16, 0.06, (112, 168, 82))
    for step in range(8):
        turn = 2 * math.pi * step / 8
        pen.blob(0.5 + 0.23 * math.cos(turn), 0.3 + 0.19 * math.sin(turn), 0.14, 0.11,
                 (250, 210, 60))
    pen.blob(0.5, 0.3, 0.12, 0.1, (232, 150, 40))


def _hive(pen: _Crayon) -> None:
    pen.stem([(0.98, 0.04), (0.55, 0.12), (0.5, 0.2)], (128, 90, 58), 0.07)
    for x, y in ((0.72, 0.08), (0.33, 0.12), (0.88, 0.17)):
        pen.blob(x, y, 0.15, 0.07, (104, 156, 80))
    for index, half in enumerate((0.2, 0.3, 0.34, 0.29, 0.18)):
        pen.blob(0.5, 0.28 + index * 0.14, half, 0.09, (226, 168, 66))
    pen.blob(0.5, 0.68, 0.09, 0.08, (84, 52, 24))


def _branch(pen: _Crayon) -> None:
    pen.stem([(0.99, 0.45), (0.55, 0.55), (0.06, 0.6)], (134, 96, 62), 0.12)
    pen.stem([(0.6, 0.55), (0.42, 0.28)], (134, 96, 62), 0.07)
    for x, y in ((0.4, 0.22), (0.2, 0.45), (0.7, 0.34), (0.5, 0.74), (0.82, 0.68), (0.12, 0.76)):
        pen.blob(x, y, 0.12, 0.13, (110, 166, 84))


@functools.lru_cache(maxsize=24)
def perch_picture(width: int, height: int) -> Image.Image:
    pen = _Crayon(width * _SCALE, height * _SCALE, "perch")
    wood = (141, 99, 61)
    for twig, leaves in (
        ([(.24, .47), (.17, .64), (.12, .76)],
         [((.17, .64), (.07, .63)), ((.12, .76), (.05, .88)), ((.12, .76), (.23, .87))]),
        ([(.83, .55), (.72, .74), (.61, .86)],
         [((.72, .74), (.62, .73)), ((.61, .86), (.50, .94)), ((.64, .83), (.74, .96))]),
        ([(.96, .57), (.89, .73), (.84, .83)],
         [((.89, .73), (.96, .83)), ((.84, .83), (.84, .97))]),
    ):
        pen.stem(twig, wood, .052)
        for base, tip in leaves:
            x, y = base
            dx, dy = tip[0] - x, tip[1] - y
            # A pointed leaf follows the twig, with two unequal curves and a central vein.
            pen.shape([
                base, (x + .38 * dx - .17 * dy, y + .38 * dy + .55 * dx),
                (x + .72 * dx - .13 * dy, y + .72 * dy + .45 * dx), tip,
                (x + .62 * dx + .18 * dy, y + .62 * dy - .6 * dx),
                (x + .26 * dx + .14 * dy, y + .26 * dy - .48 * dx),
            ], pen.jitter.choice(((119, 151, 63), (144, 167, 76), (104, 141, 65))))
            pen.stem([base, (x + .82 * dx, y + .82 * dy)], (78, 109, 48), .013)
    pen.shape([
        (.025, .52), (.11, .49), (.22, .44), (.82, .44), (.92, .39), (1.02, .22),
        (1.02, .77), (.93, .71), (.77, .64), (.58, .59), (.34, .57), (.15, .55),
    ], wood)
    # Interleaved light and dark wax strokes follow the grain and break up the wash.
    grain = pen.image.copy()
    foliage = Image.new("RGBA", grain.size)
    wood_strokes = ImageDraw.Draw(grain)
    leaf_strokes = ImageDraw.Draw(foliage)
    radius = max(1, round(pen.height / 120))
    for _ in range(max(140, width * height // 38)):
        x = pen.jitter.randrange(pen.width)
        y = pen.jitter.randrange(pen.height)
        r, g, b, a = cast(tuple[int, int, int, int], pen.image.getpixel((x, y)))
        if a < 128:
            continue
        tone = pen.jitter.randint(-42, 75)
        pigment = tuple(max(0, min(255, channel + tone)) for channel in (r, g, b))
        reach = pen.jitter.uniform(.015, .11) * pen.width
        tilt = pen.jitter.uniform(-.13, .13) if r > g else pen.jitter.uniform(-1.1, 1.1)
        strokes = wood_strokes if r > g else leaf_strokes
        strokes.line((x, y, x + reach, y + reach * tilt), fill=(*pigment, a), width=radius)
    red, green, _, alpha = pen.image.split()
    leaf_mask = ImageChops.subtract(green, red).point([0] + [255] * 255)
    grain.paste(pen.image, (0, 0), leaf_mask)
    grain.paste(foliage, (0, 0), ImageChops.darker(leaf_mask, foliage.getchannel("A")))
    grain.putalpha(alpha)
    pen.image = grain
    picture = pen.image.resize((width, height), Image.Resampling.LANCZOS)
    return _textured(picture, _crayon_texture(picture.size, "perch", horizontal=True))


def _tree(pen: _Crayon) -> None:
    pen.shape([(0.43, 0.98), (0.45, 0.55), (0.55, 0.55), (0.58, 0.98)], (140, 100, 66))
    for x, y, across in ((0.32, 0.42, 0.26), (0.68, 0.42, 0.26), (0.5, 0.24, 0.3),
                         (0.5, 0.46, 0.28)):
        pen.blob(x, y, across, 0.19, (96, 158, 82))


def _nest(pen: _Crayon) -> None:
    pen.shape([(0.04, 0.45), (0.96, 0.45), (0.82, 0.86), (0.5, 0.96), (0.18, 0.86)],
              (170, 122, 70))
    for _ in range(26):
        y = pen.jitter.uniform(0.46, 0.82)
        x = pen.jitter.uniform(0.12, 0.7)
        pen.stem([(x, y), (x + pen.jitter.uniform(0.1, 0.26), y + pen.jitter.uniform(-0.08, 0.08))],
                 (120, 82, 44), 0.018)
    for x in (0.36, 0.52, 0.66):
        pen.blob(x, 0.42, 0.08, 0.1, (228, 238, 240))


def _house(pen: _Crayon) -> None:
    pen.shape([(0.14, 0.97), (0.14, 0.46), (0.86, 0.46), (0.86, 0.97)], (240, 214, 170))
    pen.shape([(0.05, 0.48), (0.5, 0.08), (0.95, 0.48)], (206, 96, 78))
    pen.shape([(0.42, 0.97), (0.42, 0.68), (0.58, 0.68), (0.58, 0.97)], (150, 104, 70))
    for left in (0.21, 0.65):
        pen.shape([(left, 0.58), (left + 0.14, 0.58), (left + 0.14, 0.72), (left, 0.72)],
                  (164, 208, 238))


def _rock(pen: _Crayon) -> None:
    pen.shape([(0.04, 0.96), (0.1, 0.62), (0.3, 0.4), (0.62, 0.34), (0.86, 0.56), (0.97, 0.96)],
              (158, 156, 152))
    pen.stem([(0.34, 0.52), (0.45, 0.66), (0.42, 0.78)], (112, 110, 108), 0.02)


def _bush(pen: _Crayon) -> None:
    for x, y, across, down in ((0.24, 0.72, 0.22, 0.24), (0.74, 0.72, 0.23, 0.24),
                               (0.5, 0.52, 0.28, 0.34), (0.5, 0.76, 0.34, 0.22)):
        pen.blob(x, y, across, down, (100, 160, 84))
    for x, y in ((0.34, 0.5), (0.62, 0.44), (0.72, 0.68), (0.42, 0.72)):
        pen.blob(x, y, 0.035, 0.04, (230, 90, 100))


def _ball(pen: _Crayon) -> None:
    pen.blob(.5, .5, .47, .47, (222, 68, 63))
    pen.blob(.36, .26, .13, .08, (255, 165, 136))
    # A pale band round it, as on a play ball: a dark line across made it a ball of yarn.
    pen.stem([(.14, .40), (.3, .49), (.5, .53), (.7, .49), (.86, .40)], (250, 246, 236), .08)


# name -> (drawer, width as a share of the height)
_DRAWN: Final = {
    "flower": (_flower, 0.75), "yellow flower": (_yellow_flower, 0.75),
    "hive": (_hive, 0.95), "branch": (_branch, 1.5),
    "tree": (_tree, 0.85), "nest": (_nest, 1.45), "house": (_house, 1.05),
    "rock": (_rock, 1.4), "bush": (_bush, 1.35), "ball": (_ball, 1.0),
}


@functools.lru_cache(maxsize=64)
def _drawn(name: str, height: int) -> Image.Image:
    drawer, wide = _DRAWN[name]
    pen = _Crayon(round(height * wide) * _SCALE, height * _SCALE, f"thing/{name}")
    drawer(pen)
    picture = pen.image.resize((round(height * wide), height), Image.Resampling.LANCZOS)
    texture = _crayon_texture(picture.size, f"thing/{name}/paper", horizontal=False)
    return _textured(picture, texture)


def thing_picture(name: str, height: int) -> Image.Image:
    """The thing, ``height`` pixels tall (RGBA)."""

    return _drawn(name, height).copy()


# --- The approved prop codes (owner decision G3): each drawn here, never asked of the painter. ---


def _fill(pen: _Crayon, box: tuple[float, float, float, float], colour: Colour) -> None:
    """A plain oval with no edge, in shares of the picture: light on water, inside a cloud."""

    left, top, right, bottom = box
    pen.draw.ellipse(
        (left * pen.width, top * pen.height, right * pen.width, bottom * pen.height),
        fill=(*colour, 255),
    )


def _leaf(
    pen: _Crayon, x: float, y: float, long: float, wide: float, turn: float, fill: Colour,
) -> None:
    """A pointed leaf, ``long`` from tip to tip (a share of the width), turned by ``turn``."""

    across, down = math.cos(turn), math.sin(turn)
    squash = pen.width / pen.height  # shares are of a picture that is not square
    points = []
    for along, side in ((-1, 0), (-.5, .8), (0, 1), (.5, .8), (1, 0), (.5, -.8), (0, -1),
                        (-.5, -.8)):
        dx, dy = along * long / 2, side * wide / 2
        points.append((x + dx * across - dy * down, y + (dx * down + dy * across) * squash))
    pen.shape(points, fill)
    vein = (max(0, fill[0] - 60), max(0, fill[1] - 60), max(0, fill[2] - 60))
    pen.stem(
        [(x - .4 * long * across, y - .4 * long * down * squash),
         (x + .4 * long * across, y + .4 * long * down * squash)], vein, .012,
    )


def _puddle(pen: _Crayon) -> None:
    water = (118, 184, 232)
    pen.blob(.5, .52, .46, .40, water)
    pen.blob(.2, .42, .15, .22, water)
    pen.blob(.8, .6, .16, .24, water)
    # The joins of the three pools are painted over, so it is one piece of water.
    _fill(pen, (.1, .2, .9, .86), water)
    _fill(pen, (.08, .27, .33, .58), water)
    _fill(pen, (.67, .43, .93, .78), water)
    _fill(pen, (.2, .3, .62, .5), (168, 214, 244))  # the sky in it
    for left, top, long in ((.3, .62, .26), (.52, .72, .2), (.56, .36, .16)):
        pen.stem([(left, top), (left + long / 2, top + .035), (left + long, top)],
                 (226, 242, 252), .035)


def _dry_branch(pen: _Crayon) -> None:
    wood = (150, 108, 70)
    pen.stem([(.5, .62), (.36, .3), (.26, .12)], wood, .12)
    pen.stem([(.36, .3), (.46, .1)], wood, .08)
    pen.stem([(.68, .56), (.8, .26), (.9, .14)], wood, .1)
    pen.stem([(.24, .7), (.12, .42)], wood, .08)
    pen.shape([(.02, .7), (.2, .56), (.5, .52), (.8, .5), (.98, .58), (.97, .74), (.8, .72),
               (.5, .78), (.22, .84), (.04, .86)], wood)
    for left, top in ((.2, .7), (.42, .66), (.62, .64), (.8, .62)):
        pen.stem([(left, top), (left + .1, top - .02)], (104, 72, 44), .03)


def _round(pen: _Crayon, x: float, y: float, across: float, down: float, fill: Colour) -> None:
    """A smooth round shape: a pebble or a ball, not a lump."""

    pen.shape(
        [(x + across * math.cos(turn), y + down * math.sin(turn))
         for turn in (2 * math.pi * step / 56 for step in range(56))],
        fill,
    )


def _white_pebble(pen: _Crayon) -> None:
    _round(pen, .5, .56, .46, .4, (240, 238, 230))
    _fill(pen, (.2, .24, .6, .5), (252, 251, 247))
    pen.stem([(.56, .76), (.72, .8), (.84, .7)], (198, 196, 190), .035)


def _play_ball(pen: _Crayon) -> None:
    _round(pen, .5, .5, .46, .46, (224, 70, 64))
    pen.stem([(.14, .36), (.3, .46), (.5, .5), (.7, .46), (.86, .36)], (250, 246, 236), .08)
    _fill(pen, (.26, .16, .42, .28), (255, 176, 150))


def _seaweed(pen: _Crayon) -> None:
    for foot, top, sway, fill in ((.26, .2, .1, (70, 150, 84)), (.74, .3, -.1, (88, 164, 92)),
                                  (.5, .04, .12, (56, 136, 76))):
        left, right = [], []
        for step in range(9):
            share = step / 8
            y = .98 - share * (.98 - top)
            x = foot + sway * math.sin(share * 2.6 * math.pi)
            half = .1 * (1 - share) + .02
            left.append((x - half, y))
            right.append((x + half, y))
        pen.shape([*left, *right[::-1]], fill)


def _fallen_leaves(pen: _Crayon) -> None:
    colours: tuple[Colour, ...] = ((226, 142, 52), (204, 65, 48), (236, 186, 66), (178, 104, 56))
    for number, (x, y, turn) in enumerate((
        (.2, .7, .3), (.5, .76, -.2), (.8, .7, .5), (.33, .5, -.5), (.66, .5, .2), (.5, .3, .9),
        (.14, .48, 1.2), (.86, .46, -.9), (.4, .68, 1.6), (.62, .7, -1.3),
    )):
        _leaf(pen, x, y, .3, .15, turn, colours[number % len(colours)])


def _rainbow(pen: _Crayon) -> None:
    bands = ((226, 100, 92), (235, 158, 92), (237, 211, 112), (127, 185, 119),
             (113, 161, 215), (158, 129, 202))
    thick = .075 * pen.width
    for number, colour in enumerate(bands):
        inset = number * thick * .98
        for _ in range(5):
            radius_x = .46 * pen.width - inset
            radius_y = .86 * pen.height - inset
            points = []
            for step in range(81):
                angle = math.pi + math.pi * step / 80
                jitter = pen.jitter.uniform(-.08, .08) * thick
                points.append((.5 * pen.width + (radius_x + jitter) * math.cos(angle),
                               .92 * pen.height + (radius_y + jitter) * math.sin(angle)))
            pen.draw.line(points, fill=(*colour, 255), joint="curve",
                          width=round(thick * pen.jitter.uniform(1.02, 1.10)) + 2)
    for x in (.11, .89):
        for dx, dy, across in ((-.06, .0, .06), (.05, .01, .06), (0, -.06, .07)):
            pen.blob(x + dx, .9 + dy, across, .1, (226, 230, 238))
        _fill(pen, (x - .09, .82, x + .09, .98), (226, 230, 238))


def _cloud(pen: _Crayon) -> None:
    grey = (226, 230, 238)
    for x, y, across, down in ((.24, .62, .2, .26), (.46, .42, .24, .34), (.7, .5, .22, .3),
                               (.82, .68, .15, .2), (.5, .7, .36, .22)):
        pen.blob(x, y, across, down, grey)
    for box in ((.1, .46, .9, .86), (.26, .16, .66, .8), (.52, .28, .88, .8)):
        _fill(pen, box, grey)
    _fill(pen, (.3, .24, .58, .5), (244, 246, 250))


def _raindrops(pen: _Crayon) -> None:
    for x, y in ((.13, .13), (.39, .11), (.65, .14), (.9, .12),
                 (.25, .39), (.51, .37), (.77, .4),
                 (.13, .65), (.39, .63), (.65, .66), (.9, .64),
                 (.25, .88), (.51, .87), (.77, .89)):
        pen.blob(x, y, .022, .065, (65, 130, 190))


def _market_stall(pen: _Crayon) -> None:
    wood = (164, 118, 74)
    for left in (.1, .84):
        pen.shape([(left, .98), (left, .3), (left + .06, .3), (left + .06, .98)], wood)
    pen.shape([(.06, .98), (.06, .62), (.94, .62), (.94, .98)], (196, 150, 98))
    pen.shape([(.03, .56), (.97, .56), (.97, .66), (.03, .66)], wood)
    stripes = 6
    for number in range(stripes):
        left, right = .02 + number * .96 / stripes, .02 + (number + 1) * .96 / stripes
        pen.shape([(left + .04 * (1 - 2 * left), .08), (right + .04 * (1 - 2 * right), .08),
                   (right, .3), ((left + right) / 2, .37), (left, .3)],
                  (222, 70, 62) if number % 2 == 0 else (250, 246, 236))
    fruit: tuple[Colour, ...] = ((236, 150, 50), (226, 76, 66), (250, 206, 70))
    for number, x in enumerate((.2, .32, .44, .56, .68, .8)):
        pen.blob(x, .51, .055, .06, fruit[number % 3])


def _flower_bush(pen: _Crayon) -> None:
    for x, y, across, down in ((.22, .72, .2, .24), (.78, .72, .2, .24), (.5, .5, .3, .36),
                               (.5, .78, .38, .2)):
        pen.blob(x, y, across, down, (98, 158, 82))
    _fill(pen, (.16, .34, .84, .9), (98, 158, 82))
    petals: tuple[Colour, ...] = ((240, 120, 156), (250, 212, 70))
    for number, (x, y) in enumerate(((.3, .42), (.56, .3), (.74, .52), (.42, .64), (.2, .68),
                                     (.64, .76))):
        for step in range(5):
            turn = 2 * math.pi * step / 5
            _fill(pen, (x + .05 * math.cos(turn) - .035, y + .06 * math.sin(turn) - .045,
                        x + .05 * math.cos(turn) + .035, y + .06 * math.sin(turn) + .045),
                  petals[number % 2])
        _fill(pen, (x - .025, y - .032, x + .025, y + .032), (236, 150, 40))


def _yarn_ball(pen: _Crayon) -> None:
    red = (214, 70, 66)
    pen.blob(.46, .52, .36, .45, red)
    for bend in (-.2, -.07, .07, .2):
        pen.stem([(.18, .52 + bend), (.46, .36 + bend), (.74, .52 + bend)], (246, 150, 138), .03)
    pen.stem([(.7, .82), (.82, .94), (.9, .86), (.99, .93)], red, .045)


def _chair(pen: _Crayon) -> None:
    wood = (164, 118, 74)
    for left in (.14, .76):
        pen.shape([(left, .98), (left, .55), (left + .1, .55), (left + .1, .98)], wood)
    pen.shape([(.14, .58), (.14, .04), (.24, .04), (.24, .58)], wood)
    for top in (.08, .26):
        pen.shape([(.2, top), (.6, top), (.6, top + .09), (.2, top + .09)], (196, 150, 98))
    pen.shape([(.08, .5), (.92, .5), (.92, .62), (.08, .62)], (196, 150, 98))


def _fence(pen: _Crayon) -> None:
    board = (226, 196, 150)
    for rail in (.4, .72):
        pen.shape([(.01, rail), (.99, rail), (.99, rail + .1), (.01, rail + .1)], (164, 118, 74))
    for number in range(8):
        left = .03 + number * .124
        pen.shape([(left, .98), (left, .2), (left + .035, .06), (left + .07, .2),
                   (left + .07, .98)],
                  board)


def _vegetables(pen: _Crayon) -> None:
    for x, y, across, down in ((.3, .36, .16, .24), (.52, .26, .18, .24), (.72, .38, .15, .22)):
        pen.blob(x, y, across, down, (98, 158, 82))
    pen.blob(.6, .46, .08, .14, (236, 140, 46))
    pen.shape([(.08, .52), (.92, .52), (.8, .98), (.2, .98)], (196, 150, 98))
    pen.stem([(.14, .68), (.5, .72), (.86, .68)], (150, 108, 70), .05)


# code -> (drawer, width as a share of the height)
_PROPS: Final = {
    "flower": (_yellow_flower, 0.75), "flower_bush": (_flower_bush, 1.35),
    "puddle": (_puddle, 2.6), "dry_branch": (_dry_branch, 2.4),
    "white_pebble": (_white_pebble, 1.5), "perch_branch": (_branch, 1.5),
    "seaweed": (_seaweed, 0.62), "fallen_leaves": (_fallen_leaves, 2.4),
    "rainbow": (_rainbow, 2.0), "cloud": (_cloud, 1.7), "raindrops": (_raindrops, 1.25),
    "market_stall": (_market_stall, 1.15), "ball": (_play_ball, 1.0),
    "yarn_ball": (_yarn_ball, 1.25), "chair": (_chair, 0.85), "fence": (_fence, 2.4),
    "vegetables": (_vegetables, 1.4),
}
PROP_CODES: Final = PROPS
PROP_ART: Final = Path(__file__).parents[1] / "prop_art"

# code -> (height as a share of the frame's in a medium view, where it belongs): standing on the
# ground, lying on it, on the ground line (a ball), hung over the way, or in the sky.
PROP_PLACE: Final = {
    "flower": (0.36, "stand"), "flower_bush": (0.30, "stand"), "puddle": (0.13, "lie"),
    "dry_branch": (0.14, "lie"), "white_pebble": (0.12, "stand"), "perch_branch": (0.26, "hang"),
    "seaweed": (0.38, "stand"), "fallen_leaves": (0.13, "lie"), "rainbow": (0.34, "sky"),
    "cloud": (0.22, "sky"), "raindrops": (0.32, "sky"), "market_stall": (0.44, "stand"),
    "ball": (0.10, "line"), "yarn_ball": (0.12, "line"), "chair": (0.40, "stand"),
    "fence": (0.26, "stand"), "vegetables": (0.16, "stand"),
}


def _pencil_leaf(
    pen: _Crayon, x: float, y: float, long: float, wide: float, turn: float, fill: Colour,
) -> None:
    """A leaf as a coloured pencil makes it: a pale wash, slanted strokes that leave the paper
    showing and a soft darker edge, never a flat fill. ``x``, ``y`` and ``long`` are pixels."""

    across, down = math.cos(turn), math.sin(turn)
    edge = []
    for side, steps in ((1, range(13)), (-1, range(12, -1, -1))):
        for step in steps:
            share = step / 12
            along = (share - .5) * long
            out = side * math.sin(math.pi * share) ** .75 * wide / 2
            edge.append((x + along * across - out * down + pen.jitter.uniform(-1.5, 1.5),
                         y + along * down + out * across + pen.jitter.uniform(-1.5, 1.5)))
    mask = Image.new("L", pen.image.size)
    ImageDraw.Draw(mask).polygon(edge, fill=255)
    box = mask.getbbox()
    if not box:
        return
    pale = tuple(min(255, c + 58) for c in fill)
    wash = Image.new("RGBA", pen.image.size, (*pale, 0))
    wash.putalpha(mask.point(lambda v: v * 190 // 255))
    pen.image.alpha_composite(wash)
    strokes = Image.new("RGBA", pen.image.size)
    draw = ImageDraw.Draw(strokes)
    slant_x, slant_y = math.cos(turn + .9), math.sin(turn + .9)
    for _ in range(round((box[2] - box[0] + box[3] - box[1]) / max(3, pen.line) * 1.3)):
        cx, cy = pen.jitter.uniform(box[0], box[2]), pen.jitter.uniform(box[1], box[3])
        half = long * .35 * pen.jitter.uniform(.4, 1)
        tone = pen.jitter.randint(-26, 30)
        colour = tuple(max(0, min(255, c + tone)) for c in fill)
        draw.line((cx - half * slant_x, cy - half * slant_y, cx + half * slant_x,
                   cy + half * slant_y), fill=(*colour, pen.jitter.randint(120, 200)),
                  width=max(2, pen.line // 2))
    strokes.putalpha(ImageChops.darker(strokes.getchannel("A"), mask))
    pen.image.alpha_composite(strokes)
    dark = tuple(max(0, c - 62) for c in fill)
    rim = Image.new("RGBA", pen.image.size)
    pencil = ImageDraw.Draw(rim)
    pencil.line([*edge, edge[0]], fill=(*dark, 185), width=max(2, pen.line // 2), joint="curve")
    pencil.line((x - .42 * long * across, y - .42 * long * down, x + .42 * long * across,
                 y + .42 * long * down), fill=(*dark, 140), width=max(1, pen.line // 3))
    pen.image.alpha_composite(rim)


@functools.lru_cache(maxsize=4)
def _leaf_sprig(height: int) -> Image.Image:
    width = round(height * 1.1)
    pen = _Crayon(width * _SCALE, height * _SCALE, "prop/green_leaves")
    w, h = pen.width, pen.height
    greens = ((120, 176, 84), (150, 192, 96), (98, 160, 90))
    stalk = Image.new("RGBA", pen.image.size)
    line = ImageDraw.Draw(stalk)
    leaves = []
    for stem in (
        [(.5, .99), (.45, .72), (.33, .44), (.2, .16)],
        [(.5, .99), (.53, .68), (.56, .38), (.54, .08)],
        [(.5, .99), (.61, .76), (.73, .56), (.85, .34)],
    ):
        points = [(x * w, y * h) for x, y in stem]
        line.line(points, fill=(96, 140, 70, 215), width=max(2, round(.016 * h)), joint="curve")
        # Leaves in turn on either side of the stalk, smaller towards its tip.
        for number, (first, second) in enumerate(zip(points, points[1:], strict=False)):
            heading = math.atan2(second[1] - first[1], second[0] - first[0])
            for place, side in ((.45, 1), (.95, -1)):
                side = side if number % 2 == 0 else -side
                long = w * (.25 - .04 * number - .03 * (place > .5))
                turn = heading + side * .95
                base = (first[0] + (second[0] - first[0]) * place,
                        first[1] + (second[1] - first[1]) * place)
                leaves.append((base[0] + math.cos(turn) * long / 2,
                               base[1] + math.sin(turn) * long / 2, long, turn))
        tip = math.atan2(points[-1][1] - points[-2][1], points[-1][0] - points[-2][0])
        leaves.append((points[-1][0] + math.cos(tip) * .07 * w,
                       points[-1][1] + math.sin(tip) * .07 * w, .15 * w, tip))
    pen.image.alpha_composite(stalk)
    for number, (x, y, long, turn) in enumerate(leaves):
        _pencil_leaf(pen, x, y, long, long * .46, turn, greens[number % 3])
    picture = pen.image.resize((width, height), Image.Resampling.LANCZOS)
    return _textured(picture, _crayon_texture(picture.size, "prop/green_leaves/paper",
                                              horizontal=False))


def leaf_sprig(height: int) -> Image.Image:
    """Stalks of green leaves for a story that names them. Not an approved prop code: no
    painter or prompt ever sees it, the engine only draws it (RGBA).
    """

    return _leaf_sprig(height).copy()


def prop_code(name: str) -> str | None:
    """The approved code a prop name is, written with spaces or underscores; else nothing. A
    free name ("yellow flower") is no code: only the painter can make that picture.
    """

    code = "_".join(name.casefold().replace("_", " ").split())
    return code if code in _PROPS else None


def _painted_prop(code: str, size: tuple[int, int]) -> Image.Image | None:
    """The crayon picture kept for ``code`` (``PROP_ART/<code>.png``, transparent around the
    thing), fitted into ``size`` and standing on its bottom edge; nothing when there is none.
    """

    path = PROP_ART / f"{code}.png"
    if not path.is_file():
        return None
    with Image.open(path) as opened:
        art = opened.convert("RGBA")
    art = art.crop(art.getchannel("A").getbbox() or (0, 0, *art.size))
    scale = min(size[0] / art.width, size[1] / art.height)
    art = art.resize(
        (max(1, round(art.width * scale)), max(1, round(art.height * scale))),
        Image.Resampling.LANCZOS,
    )
    picture = Image.new("RGBA", size, (0, 0, 0, 0))
    picture.paste(art, ((size[0] - art.width) // 2, size[1] - art.height))
    return picture


@functools.lru_cache(maxsize=32)
def _prop(code: str, height: int) -> Image.Image:
    drawer, wide = _PROPS[code]
    painted = _painted_prop(code, (round(height * wide), height))
    if painted is not None:
        return painted
    pen = _Crayon(round(height * wide) * _SCALE, height * _SCALE, f"prop/{code}")
    drawer(pen)
    picture = pen.image.resize((round(height * wide), height), Image.Resampling.LANCZOS)
    texture = _crayon_texture(picture.size, f"prop/{code}/paper", horizontal=wide > 1.5)
    return _textured(picture, texture)


def prop_picture(code: str, height: int) -> Image.Image:
    """The approved prop ``code`` as the engine draws it, ``height`` pixels tall (RGBA)."""

    return _prop(code, height).copy()


def add_thing_draft(
    directory: Path, picture_id: str, thing: str, png: bytes, *, provenance: Mapping[str, object]
) -> None:
    """Keep a newly painted thing as a draft, which the engine does not use."""

    keep_draft(directory, picture_id, png, provenance, thing=thing)


def load_reviewed_things(directory: Path) -> dict[str, list[Image.Image]]:
    """The approved painted things of a set, cut from their paper; anything doubtful is left out."""

    found: dict[str, list[Image.Image]] = {}
    for entry, path in approved_entries(directory):
        thing = entry.get("thing")
        if thing not in THINGS:
            continue
        try:
            with Image.open(path) as opened:
                picture = opened.convert("RGB")
        except (OSError, ValueError):
            continue
        art = cut_subject(picture, paper_mask(picture))
        if not art.whole_card:  # nothing to cut out would cover the scene with paper
            found.setdefault(thing, []).append(art.image.convert("RGBA"))
    return found


def things_for(
    found: Mapping[str, Sequence[Image.Image]], key: str
) -> dict[str, Image.Image]:
    """One picture of each thing, the same one for the same ``key``."""

    chosen = {}
    for thing, pictures in found.items():
        if pictures:
            digest = hashlib.sha256(f"{key}/{thing}".encode()).digest()
            chosen[thing] = pictures[int.from_bytes(digest[:4], "big") % len(pictures)]
    return chosen


__all__ = [
    "HANGING", "PROP_CODES", "PROP_PLACE", "add_thing_draft", "load_reviewed_things",
    "leaf_sprig", "prop_code", "prop_picture", "thing_picture", "things_for",
]
