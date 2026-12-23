"""The small children at the side of a story picture: on a boat's deck or on its pier, and the two
who climb a plane's steps. Each is drawn in crayon like the rest of the story (a big head with
hair, a coloured top or a dress, arms and legs with an ink outline) over a little skeleton posed
with every frame, so it walks with its feet planted, swings its arms against its legs, and stands
with a small sway when it stays.

The walk is tied to the way gone: ``travelled`` (in pixels) sets the stride, so the feet do not
slide over the planks and a person who stops stands still.
"""

from __future__ import annotations

import math
from typing import Final

from PIL import Image, ImageDraw

# Proportions, in head diameters (the head is one unit across).
_HEAD: Final = 1.0
_NECK: Final = 0.0
_TORSO: Final = 0.95
_THIGH: Final = 0.55
_SHIN: Final = 0.55
_UPPER_ARM: Final = 0.42
_FOREARM: Final = 0.4
_TOTAL: Final = _HEAD + _NECK + _TORSO + _THIGH + _SHIN  # the whole height, in units

_STRIDE: Final = 0.42  # of the figure's height: the way one full gait cycle (two steps) covers
_REACH: Final = 0.13  # of the figure's height: how far a foot lands ahead of the hip
_LIFT: Final = 0.07  # of the figure's height: how high the swinging foot clears the ground
_SWING: Final = 0.5  # radians: how far the arms swing at a walk
_SWAY: Final = 0.04  # of the figure's height: the standing body's drift
_LIMB: Final = 0.2  # of the head's diameter: an arm's or a leg's thickness
_EDGE: Final = 0.055  # ... and its ink outline's
_SUPER: Final = 3  # drawn this much larger and brought down, so the edges are smooth

_INK: Final = (62, 48, 44, 255)  # a pressed brown crayon
_TOPS: Final = (
    (214, 64, 70, 255),  # red
    (60, 112, 196, 255),  # blue
    (232, 168, 40, 255),  # yellow
)

_SKIN: Final = (252, 214, 184, 255)
_CHEEK: Final = (244, 160, 146, 255)
_TROUSERS: Final = (70, 86, 128, 255)
_SHOES: Final = (74, 58, 54, 255)
_HAIR: Final = ((94, 58, 38, 255), (58, 44, 42, 255), (132, 84, 46, 255))

Point = tuple[float, float]
Colour = tuple[int, int, int, int]


def _bend(top: Point, foot: Point, first: float, second: float, ahead: float) -> Point:
    """The joint of a two-bone limb whose ends are ``top`` and ``foot`` (bone lengths ``first``
    and ``second``); the joint lies to the side ``ahead`` (+1 or -1) of the line between them."""

    dx, dy = foot[0] - top[0], foot[1] - top[1]
    reach = min(max(math.hypot(dx, dy), abs(first - second) + 1e-3), first + second - 1e-3)
    along = (first * first - second * second + reach * reach) / (2 * reach)
    off = math.sqrt(max(first * first - along * along, 0.0))
    ux, uy = dx / max(math.hypot(dx, dy), 1e-6), dy / max(math.hypot(dx, dy), 1e-6)
    return (top[0] + ux * along - uy * off * ahead, top[1] + uy * along + ux * off * ahead)


def _blend(colour: Colour, to: int, share: float) -> Colour:
    red, green, blue = (round(c + (to - c) * share) for c in colour[:3])
    return red, green, blue, 255


def _lighter(colour: Colour) -> Colour:
    return _blend(colour, 255, 0.35)


def _deeper(colour: Colour) -> Colour:
    return _blend(colour, 0, 0.18)


def _limb(draw: ImageDraw.ImageDraw, points: list[Point], colour: Colour, width: float,
          edge: float) -> None:
    """A limb through ``points`` with round joints and ends and an ink outline."""

    for wide, fill in ((width + 2 * edge, _INK), (width, colour)):
        draw.line(points, fill=fill, width=max(1, round(wide)), joint="curve")
        for x, y in points:
            draw.ellipse((x - wide / 2, y - wide / 2, x + wide / 2, y + wide / 2), fill=fill)


def stick_person(
    picture: Image.Image, feet: Point, tall: float, *, ahead: int, travelled: float,
    moving: bool, seconds: float, who: int = 0, climbing: bool = False,
    crying: bool = False,
) -> None:
    """One small person standing with its feet at ``feet``, ``tall`` pixels high, facing the way
    ``ahead`` says (+1 right, -1 left). ``travelled`` is the way it has gone (in pixels, the
    gait follows it) and ``moving`` says whether it goes now; ``who`` picks its colour and its
    looks (0: a dress and tied hair, 1: a top and trousers);
    ``crying`` turns its mouth down and lets tears fall."""

    unit = tall / _TOTAL
    grow = _SUPER
    pad = round(2 * unit)
    width = round(5 * unit) + 2 * pad
    height = round(tall + 3 * unit) + 2 * pad
    sheet = Image.new("RGBA", (width * grow, height * grow), (0, 0, 0, 0))
    draw = ImageDraw.Draw(sheet)
    limb, edge = _LIMB * unit * grow, max(_EDGE * unit * grow, 1.6 * grow)
    # the sheet's y of the feet: the soles rest on the ground
    ground = (pad + tall) * grow - limb / 2 - edge
    middle = width / 2 * grow
    big = unit * grow

    phase = math.tau * travelled / (_STRIDE * tall) if moving else 0.0
    breath = math.sin(seconds * 2.1 + 1.7 * who)
    sway = 0.0 if moving else _SWAY * tall * grow * breath * 0.3
    bob = (0.012 * tall * grow * abs(math.sin(phase / 2 * 2)) * (1 if moving else 0))
    hip: Point = (middle + sway, ground - (_THIGH + _SHIN) * big * 0.97 + bob)
    lean = 0.07 if moving else 0.0
    spine = _TORSO * big
    shoulder = (hip[0] + math.sin(lean) * spine * ahead, hip[1] - math.cos(lean) * spine)
    neck = (shoulder[0] + math.sin(lean) * _NECK * big * ahead, shoulder[1] - _NECK * big)
    centre = (neck[0] + 0.06 * big * ahead, neck[1] - 0.5 * _HEAD * big)

    # Legs: each foot goes round a loop; on the ground it is planted, in the air it swings on.
    skirt = who % 2 == 0
    top = _TOPS[who % len(_TOPS)]
    for index in (1, 0):  # the far leg first, so the near one lies over it
        turn = phase + math.pi * index
        if moving:
            forward = math.sin(turn)  # +1: furthest ahead
            lift = max(0.0, math.cos(turn)) * _LIFT * tall * grow
            foot: Point = (hip[0] + ahead * forward * _REACH * tall * grow, ground - lift)
            if climbing:
                foot = (foot[0], foot[1] - 0.05 * tall * grow * (1 + forward))
        else:
            spread = (0.045 if index == 0 else -0.045) * tall * grow
            foot = (hip[0] + ahead * spread, ground)
        knee = _bend(hip, foot, _THIGH * big, _SHIN * big, -ahead)
        _limb(draw, [hip, knee, foot], _SKIN if skirt else _TROUSERS, limb, edge)
        toe = (foot[0] + ahead * 0.16 * big, foot[1])
        _limb(draw, [foot, toe], _SHOES, limb, edge)

    def arm(index: int) -> None:
        if moving:
            angle = _SWING * math.sin(phase + math.pi * (1 - index))
            bend = 0.35 + 0.25 * max(0.0, math.sin(phase + math.pi * (1 - index)))
        else:
            angle = (0.1 + 0.05 * breath) * (1 if index == 0 else -1)
            bend = 0.18
        start = (shoulder[0], shoulder[1] + 0.16 * big)
        elbow = (start[0] + math.sin(angle) * _UPPER_ARM * big * ahead,
                 start[1] + math.cos(angle) * _UPPER_ARM * big)
        hand = (elbow[0] + math.sin(angle + bend) * _FOREARM * big * ahead,
                elbow[1] + math.cos(angle + bend) * _FOREARM * big)
        _limb(draw, [elbow, hand], _SKIN, 0.75 * limb, edge)
        _limb(draw, [start, elbow], top, 0.95 * limb, edge)

    # The body in its coloured top (a dress for the first), between the far arm and the near one.
    arm(1)
    hem = hip[1] + (0.3 if skirt else 0.06) * big
    low = (0.46 if skirt else 0.31) * big
    high = 0.24 * big
    trunk = [(shoulder[0] - high, shoulder[1]), (shoulder[0] + high, shoulder[1]),
             (hip[0] + low, hem), (hip[0] - low, hem)]
    draw.polygon(trunk, fill=top)
    for k in range(1, 6):  # crayon strokes, slanting down the cloth
        share = k / 6
        x0 = trunk[0][0] + (trunk[1][0] - trunk[0][0]) * share
        x1 = trunk[3][0] + (trunk[2][0] - trunk[3][0]) * min(share + 0.12, 0.97)
        draw.line([(x0, shoulder[1] + 0.05 * big), (x1, hem - 0.04 * big)],
                  fill=_lighter(top) if k % 2 else _deeper(top), width=max(1, round(0.045 * big)))
    draw.line([*trunk, trunk[0], trunk[1]], fill=_INK, width=max(1, round(edge)), joint="curve")
    arm(0)

    # The head: hair behind, a pale face looking ahead, a fringe over it.
    radius = 0.5 * _HEAD * big
    hair = _HAIR[who % len(_HAIR)]

    def disc(x: float, y: float, r: float, fill: Colour, line: float = 0.0) -> None:
        draw.ellipse((x - r, y - r, x + r, y + r), fill=fill, outline=_INK if line else None,
                     width=max(1, round(line)) if line else 0)

    if skirt:  # a tail of hair behind
        disc(centre[0] - ahead * 0.52 * big, centre[1] + 0.12 * big, 0.24 * big, hair, edge)
    disc(centre[0], centre[1], radius, hair, edge)
    disc(centre[0] + ahead * 0.09 * big, centre[1] + 0.08 * big, 0.38 * big, _SKIN)
    draw.pieslice((centre[0] - 0.46 * big, centre[1] - 0.46 * big, centre[0] + 0.46 * big,
                   centre[1] + 0.3 * big), start=185 if ahead > 0 else 200,
                  end=340 if ahead > 0 else 355, fill=hair)
    for side in (0.02, 0.3):
        disc(centre[0] + ahead * side * big, centre[1] + 0.07 * big, 0.055 * big, _INK)
    disc(centre[0] + ahead * 0.03 * big, centre[1] + 0.22 * big, 0.07 * big, _CHEEK)
    mouth = (centre[0] + ahead * 0.2 * big, centre[1] + 0.24 * big)
    thin = max(1, round(0.06 * big))
    if crying:
        draw.arc((mouth[0] - 0.12 * big, mouth[1] - 0.02 * big, mouth[0] + 0.12 * big,
                  mouth[1] + 0.16 * big), start=190, end=350, fill=_INK, width=thin)
        for drop in range(2):
            fall = (seconds * 0.8 + drop / 2) % 1
            at = (centre[0] + ahead * 0.3 * big, centre[1] + (0.15 + 0.55 * fall) * big)
            size = 0.08 * big
            draw.ellipse((at[0] - size, at[1] - 1.4 * size, at[0] + size, at[1] + 1.4 * size),
                         fill=(96, 170, 232, round(220 * (1 - fall * fall))))
    else:
        draw.arc((mouth[0] - 0.12 * big, mouth[1] - 0.12 * big, mouth[0] + 0.12 * big,
                  mouth[1] + 0.08 * big), start=15, end=165, fill=_INK, width=thin)

    done = sheet.resize((width, height), Image.Resampling.LANCZOS)
    corner = (round(feet[0] - width / 2), round(feet[1] - pad - tall))
    inside = (corner[0] >= 0 and corner[1] >= 0 and corner[0] + width <= picture.width
              and corner[1] + height <= picture.height)
    if picture.mode == "RGBA" and inside:
        picture.alpha_composite(done, corner)
    else:
        picture.paste(done, corner, done)
