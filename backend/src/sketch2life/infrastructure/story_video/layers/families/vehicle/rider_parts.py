"""A rider put together from crayon parts: a head and body, one arm, one leg (used twice) and one
pedal, each drawn once on a sheet, cut apart here and moved by the rig.

The body sits on the saddle, its arm reaches the grip, and each leg is a thigh and a shin that a
two-bone reach bends from the hip to its foot, the foot flat on its pedal. The crank turns with the
wheel; the child drew one pedal, the other is the same picture half a turn apart. The near leg and
pedal go in front of the vehicle, the far leg and pedal behind it, a little greyer.
"""

from __future__ import annotations

import math
import os
import random
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.families.vehicle import bell
from sketch2life.infrastructure.story_video.layers.families.vehicle.landing_gear import GearStyle
from sketch2life.infrastructure.story_video.layers.families.vehicle.rider import (
    _CHAINRING,
    Rider,
    _crayon,
    _knee,
)

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.families.vehicle.rig_vehicle import (
        VehicleRig,
    )

FOLDER_ENV: Final = "SKETCH2LIFE_RIDER_PARTS"
_DEFAULT: Final = Path(__file__).with_name("rider_parts")
_NAMES: Final = ("part_body", "part_leg", "part_pedal")

# Where things are on the parts as drawn (pixels of the sheet's cut-outs): the body faces left.
_HEAD_FROM: Final = 198  # the head's circle starts at this column
_HEAD_ROWS: Final = 169  # the head and its neck's start: rows above this
_NECK: Final = (294.0, 166.0)  # where the head sits on the body's line
_HIP: Final = (325.0, 345.0)  # the body's lower end
_SHOULDER: Final = (300.0, 198.0)  # where the arm leaves the body's line
_ELBOW: Final = (183.0, 232.0)
_HAND: Final = (35.0, 172.0)  # the middle of the fist
_UPPER_FROM: Final = 176  # the upper arm's cut: columns from here to the body's line
_LINE_FROM: Final = 288  # the body's line is cut from this column
_THIGH_ROWS: Final = (6, 198)
_SHIN_ROWS: Final = (186, 463)
_ANKLE: Final = (72.0, 461.0)
_SOLE_ROW: Final = 488.0
_SOLE_MIDDLE: Final = 42.0
_FOOT_LONG: Final = 75.0  # the shoe's length on the sheet
_CRANK_TOP: Final = (95.0, 20.0)  # the crank arm's end at the hub
_CRANK_END: Final = (75.0, 106.0)  # ...and where it meets the plate
_PLATE_ROWS: Final = 106  # the plate is cut from this row
_PLATE_TOP: Final = 108.0
_PLATE_CENTRE: Final = 134.0  # the row through the plate's middle: the pedal turns about it
_PLATE_MIDDLE: Final = 60.0
_PLATE_WIDE: Final = 111.0

_HEAD_OF_LEG: Final = 0.45  # the head's diameter, of the whole leg
_LINE_OF_LEG: Final = 0.62  # the body's line from the neck to the hip, of the whole leg
_SHOULDER_AT: Final = 0.18  # the shoulder, this far down the body's line
_ARM_FOLD: Final = 0.9  # the arm's reach to the grip, of its length: the elbow stays bent
_FAR_GREY: Final = (0.35, 0.82)  # the far leg and pedal: this much towards grey, this dark
_PLATE_OF_SHOE: Final = 0.95  # a pedal plate's width, of the shoe's
_PLATE_AREA: Final = 2.2  # the drawn plate is looked for within this many crank arms of the hub
_PLATE_BELOW: Final = 0.3  # ...and lower than this many crank arms under it (the frame's tubes
# leave the hub level)
_WOOD_NEAR: Final = 45.0  # a colour this near the crank's is the pedal's crayon
_FRINGE: Final = 5  # the plate's pale edge goes with it (pixels)
_CRANK_STROKE: Final = 0.018  # the thinnest crank arm, of the vehicle drawing's height
_HEAD_WIDE: Final = 165.0  # the head's diameter on the sheet
# Standing with a foot down it breathes, rocks a little and looks about: how far the neck moves (of
# the body's line), how far the head tilts (degrees), and the seconds each takes there and back.
_BREATH: Final = (0.012, 2.4)
_ROCK: Final = (0.022, 3.7)
_NOD: Final = (5.0, 2.9)
_BELL: Final = 0.13  # the bell's radius, of the head's diameter
_BELL_AT: Final = (0.36, 0.13)  # where its foot is: ahead of the grip and above it, of the same
_FACE: Final = (255, 255, 255, 255)


@dataclass(frozen=True)
class Piece:
    """A part of the sheet: its picture and the two joints its axis runs between."""

    image: Image.Image
    start: tuple[float, float]
    end: tuple[float, float]


def _bit(sheet: Image.Image, box: tuple[int, int, int, int], start: tuple[float, float],
         end: tuple[float, float]) -> Piece:
    left, top, right, bottom = box
    return Piece(sheet.crop(box), (start[0] - left, start[1] - top), (end[0] - left, end[1] - top))


def _middle(sheet: Image.Image, rows: tuple[int, int]) -> float:
    alpha = np.asarray(sheet.getchannel("A")) > 128
    xs = np.nonzero(alpha[rows[0]:rows[1]])[1]
    return float(xs.mean()) if xs.size else sheet.width / 2


def _faced(sheet: Image.Image) -> Image.Image:
    """The head with a white face: what its ring encloses is paper, not the scene behind."""

    inked = sheet.getchannel("A").point(lambda value: 255 if value > 64 else 0)
    outside = Image.new("L", (sheet.width + 2, sheet.height + 2))
    outside.paste(inked, (1, 1))
    ImageDraw.floodfill(outside, (0, 0), 128)
    inside = outside.crop((1, 1, sheet.width + 1, sheet.height + 1))
    face = Image.new("RGBA", sheet.size)
    face.paste(_FACE, (0, 0), inside.point(lambda value: 255 if value == 0 else 0))
    face.alpha_composite(sheet)
    return face


class Parts:
    """The cut parts of one sheet, facing left as drawn."""

    def __init__(self, body: Image.Image, leg: Image.Image, pedal: Image.Image) -> None:
        body, leg, pedal = (one.convert("RGBA") for one in (body, leg, pedal))
        skull = body.copy()
        skull.paste((0, 0, 0, 0), (0, 0, _HEAD_FROM, body.height))  # the fist's top reaches here
        skull = _faced(skull)
        self.head = _bit(skull, (_HEAD_FROM, 0, body.width, _HEAD_ROWS), _NECK,
                         (_NECK[0], _NECK[1] + 1))
        line = body.copy()
        line.paste((0, 0, 0, 0), (0, 0, _LINE_FROM, body.height))
        self.line = _bit(line, (_LINE_FROM - 4, 164, body.width, body.height),
                         _NECK, _HIP)
        upper = body.copy()
        upper.paste((0, 0, 0, 0), (0, 0, upper.width, 170))
        upper.paste((0, 0, 0, 0), (_LINE_FROM, 0, upper.width, upper.height))
        self.upper = _bit(
            upper, (_UPPER_FROM, 170, _LINE_FROM, 250), (_LINE_FROM - 1.0, 201.0), _ELBOW)
        self.fore = _bit(body, (0, 130, _UPPER_FROM + 8, 250), _ELBOW, _HAND)
        top = _middle(leg, _THIGH_ROWS)
        knee_x = _middle(leg, (190, 196))
        self.thigh = _bit(leg, (30, 0, 120, _THIGH_ROWS[1] + 6), (top, 8.0), (knee_x, 194.0))
        self.shin = _bit(leg, (30, _SHIN_ROWS[0], 120, _SHIN_ROWS[1]), (knee_x, 194.0),
                         (_ANKLE[0], _ANKLE[1] - 2))
        self.foot = _bit(leg, (0, _SHIN_ROWS[1] - 2, 120, leg.height), _ANKLE,
                         (_ANKLE[0], _ANKLE[1] + 1))
        self.arm = _bit(pedal, (50, 8, pedal.width, _PLATE_ROWS + 4), _CRANK_TOP, _CRANK_END)
        self.plate = _bit(pedal, (0, _PLATE_ROWS, pedal.width, pedal.height),
                          (_PLATE_MIDDLE, _PLATE_TOP), (_PLATE_MIDDLE, _PLATE_TOP + 1))
        self.ink = _ink_of(leg)
        self.wood = _ink_of(pedal)


def _ink_of(sheet: Image.Image) -> tuple[int, int, int]:
    data = np.asarray(sheet)
    solid = data[..., 3] > 200
    if solid.sum() < 10:
        return (40, 40, 45)
    rgb = np.median(data[solid][:, :3], axis=0)
    return (round(rgb[0]), round(rgb[1]), round(rgb[2]))


_held: dict[str, Parts | None] = {}


def parts() -> Parts | None:
    """The cut parts from the folder in ``SKETCH2LIFE_RIDER_PARTS`` (else the bundled one), or
    ``None`` when no sheet is there (or the variable says ``none``: the stick rider rides)."""

    named = os.environ.get(FOLDER_ENV)
    if named == "none":
        return None
    folder = Path(named or _DEFAULT)
    key = str(folder)
    if key not in _held:
        files = [folder / f"{name}.png" for name in _NAMES]
        _held[key] = Parts(*(Image.open(f) for f in files)) if all(f.exists() for f in files) \
            else None
    return _held[key]


def _mirrored(piece: Piece) -> Piece:
    width = piece.image.width
    return Piece(piece.image.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
                 (width - 1 - piece.start[0], piece.start[1]),
                 (width - 1 - piece.end[0], piece.end[1]))


def _tinted(image: Image.Image, grey: float, dark: float) -> Image.Image:
    data = np.asarray(image).astype(np.float32)
    rgb = data[..., :3] * dark * (1 - grey) + 150.0 * grey
    data[..., :3] = rgb
    return Image.fromarray(np.clip(data, 0, 255).astype(np.uint8), "RGBA")


_Placed = tuple[Image.Image, float, float]  # a picture and where its corner lies


def place(piece: Piece, start: np.ndarray, end: np.ndarray, thick: float,
          tint: tuple[float, float] | None = None) -> tuple[Image.Image, float, float]:
    """``piece`` with its two joints moved onto ``start`` and ``end`` (stretched along its axis
    to fit, ``thick`` times as wide), as a picture and where its corner lies."""

    image = piece.image if tint is None else _tinted(piece.image, *tint)
    a = np.array(piece.start, dtype=np.float64)
    b = np.array(piece.end, dtype=np.float64)
    along = b - a
    length = max(float(np.hypot(*along)), 1e-6)
    across = np.array([-along[1], along[0]]) / length
    along = along / length
    want = end - start
    reach = max(float(np.hypot(*want)), 1e-6)
    t_along = want / reach
    t_across = np.array([-t_along[1], t_along[0]])
    k_along, k_across = reach / length, thick
    w, h = image.size
    corners = [np.array(c, dtype=np.float64) for c in ((0, 0), (w, 0), (0, h), (w, h))]
    moved = [start + t_along * k_along * float(np.dot(c - a, along))
             + t_across * k_across * float(np.dot(c - a, across)) for c in corners]
    left = math.floor(min(m[0] for m in moved)) - 2
    top = math.floor(min(m[1] for m in moved)) - 2
    size = (math.ceil(max(m[0] for m in moved)) + 2 - left,
            math.ceil(max(m[1] for m in moved)) + 2 - top)
    # Output pixel (x, y) takes the source point a + along * (u / k_along) + across * (v / k_across)
    # where (u, v) are its coordinates along and across the new axis from ``start``.
    ox, oy = left - start[0], top - start[1]
    ua = along / k_along
    va = across / k_across
    coef = (
        ua[0] * t_along[0] + va[0] * t_across[0], ua[0] * t_along[1] + va[0] * t_across[1],
        a[0] + ua[0] * (t_along[0] * ox + t_along[1] * oy)
        + va[0] * (t_across[0] * ox + t_across[1] * oy),
        ua[1] * t_along[0] + va[1] * t_across[0], ua[1] * t_along[1] + va[1] * t_across[1],
        a[1] + ua[1] * (t_along[0] * ox + t_along[1] * oy)
        + va[1] * (t_across[0] * ox + t_across[1] * oy),
    )
    premultiplied = image.convert("RGBa")
    cut = premultiplied.transform(size, Image.Transform.AFFINE, coef, Image.Resampling.BICUBIC)
    return cut.convert("RGBA"), float(left), float(top)


class PartsRider(Rider):
    """The rider on ``rig`` made of the sheet's parts."""

    CRANK_OF_DRAWN = 1.1 * _CHAINRING  # the pedals go round just outside the drawn crank circle
    STRETCH = 0.92  # a leg nearly, never quite, straight at the far end of the stroke

    def __init__(self, rig: VehicleRig, style: GearStyle, cut: Parts) -> None:
        super().__init__(rig, style)
        self.cut = cut
        self.mirror = not self.faces_left
        self._cache: tuple[tuple[float, ...], list[_Placed], list[_Placed]] | None = None
        drawn = rig.skin.picture.height
        self.thick = self._thick(drawn)
        self.sole = _SOLE_ROW - _ANKLE[1]
        shoe = _FOOT_LONG * self.thick
        self.plate_thick = _PLATE_OF_SHOE * shoe / _PLATE_WIDE
        self.seat_drop = 0.01 * drawn
        self._clear_plate()

    def _clear_plate(self) -> None:
        """Take the drawn pedal plate that stayed on the body (apart from the crank arm) off it:
        the sheet's own two pedals turn instead."""

        layer = self.rig.skin.layers.get("body")
        if layer is None or self.drawn_pedal is None:
            return
        margin = self.rig.skin.margin
        hub = self.pedal - margin
        reach = max(float(np.hypot(*(self.drawn_pedal - hub))), 1.0)
        rgb = np.asarray(self.rig.skin.picture.convert("RGB")).astype(np.float32)
        ys, xs = np.mgrid[0:rgb.shape[0], 0:rgb.shape[1]]
        near = (np.hypot(xs - hub[0], ys - hub[1]) <= _PLATE_AREA * reach) \
            & (ys > hub[1] + _PLATE_BELOW * reach)
        wood = np.linalg.norm(rgb - np.array(self.crank_colour, dtype=np.float32), axis=2) \
            < _WOOD_NEAR
        mask = near & wood
        if not mask.any():
            return
        grown = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(
            ImageFilter.MaxFilter(_FRINGE))) > 0
        data = np.asarray(layer).copy()
        data[grown & near] = 0
        self.rig.skin.layers["body"] = Image.fromarray(data, layer.mode)

    def _thick(self, drawn: float) -> float:
        return _HEAD_OF_LEG * self.leg / _HEAD_WIDE

    def _piece(self, piece: Piece) -> Piece:
        return _mirrored(piece) if self.mirror else piece

    # the pose ------------------------------------------------------------------------------

    def _pose(self) -> tuple[list[_Placed], list[_Placed]]:
        """The pictures (with their corners) behind the vehicle and in front of it, now."""

        planted = float(getattr(self.rig, "planted", 0.0))
        rung = self.rig.rung
        seconds = self.rig.seconds if planted > 0.0 or rung is not None else 0.0
        key = (*self.rig.last, planted, seconds, -1.0 if rung is None else rung)
        if self._cache is not None and self._cache[0] == key:
            return self._cache[1], self._cache[2]
        cut, forward, size = self.cut, self.forward, self.thick
        hip = self.seat()
        line_long = _LINE_OF_LEG * self.leg
        lean = np.array([_NECK[0] - _HIP[0], _NECK[1] - _HIP[1]])
        lean = lean / float(np.hypot(*lean)) * np.array([-forward, 1.0])
        neck = hip + lean * line_long
        neck = neck + planted * line_long * np.array([
            _ROCK[0] * math.sin(math.tau * seconds / _ROCK[1]),
            -_BREATH[0] * math.sin(math.tau * seconds / _BREATH[1]),
        ])
        nod = math.radians(_NOD[0]) * planted * math.sin(math.tau * seconds / _NOD[1])
        shoulder = hip + (neck - hip) * (1 - _SHOULDER_AT)
        grip = self.grip()
        head = _HEAD_WIDE * size
        belled = grip + np.array([forward * _BELL_AT[0], -_BELL_AT[1]]) * head
        over = belled + np.array([-forward * 0.05, -0.2]) * head
        grip = grip + (over - grip) * bell.pressed(rung)
        near_foot, far_foot = self.feet()
        behind: list[_Placed] = []
        front: list[_Placed] = []

        def add(into: list[_Placed], piece: Piece, start: np.ndarray, end: np.ndarray, thick: float,
                tint: tuple[float, float] | None = None) -> None:
            into.append(place(self._piece(piece), start, end, thick, tint))

        def uniform(into: list[_Placed], piece: Piece, at: np.ndarray, scale: float,
                    tint: tuple[float, float] | None = None) -> None:
            one = self._piece(piece)
            into.append(place(one, at, at + np.array([0.0, scale]), scale, tint))

        # the body: the line from hip to neck, the head on its end
        add(front, cut.line, hip, neck, size)
        one = self._piece(cut.head)
        front.append(place(one, neck, neck + size * np.array([math.sin(nod), math.cos(nod)]), size))
        chime, across, down = bell.drawn(_BELL * head, rung)
        front.append((chime, float(belled[0]) - across, float(belled[1]) - down))
        # the arm: shoulder, elbow bent below the line, the fist on the grip
        reach = float(np.hypot(*(grip - shoulder)))
        natural = (math.hypot(_SHOULDER[0] - _ELBOW[0], _SHOULDER[1] - _ELBOW[1]),
                   math.hypot(_ELBOW[0] - _HAND[0], _ELBOW[1] - _HAND[1]))
        total = max(reach / _ARM_FOLD, reach * 1.02)
        upper = total * natural[0] / sum(natural)
        lower = total - upper
        elbow = max((_knee(shoulder, grip, upper, side, lower) for side in (1.0, -1.0)),
                    key=lambda e: float(e[1]))
        add(front, cut.upper, shoulder, elbow, size)
        add(front, cut.fore, elbow, grip, size)
        # the legs
        stand = self._stand(hip, near_foot, planted)
        for foot, into, tint in ((far_foot, behind, _FAR_GREY), (near_foot, front, None)):
            ahead = np.array([forward * 0.04 * self.leg, 0.0])
            self._leg(into, hip + (ahead if tint else 0.0 * ahead), foot, tint,
                      stand=None if tint else stand)
        self._cache = (key, behind, front)
        return behind, front

    def seat(self) -> np.ndarray:
        """Where the hip is now: on the saddle, rising with the vehicle's spring."""

        lift = np.array([0.0, self.rig.last[1]])
        at: np.ndarray = self.saddle + np.array([0.0, -self.seat_drop]) - lift
        return at

    def plate_rise(self) -> float:
        """How far the pedal plate's top, where the sole stands, lies over its middle."""

        return (_PLATE_CENTRE - _PLATE_TOP) * self.plate_thick

    def joints(self, hip: np.ndarray, plate: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The knee and the ankle of the leg from ``hip`` to a pedal plate whose middle is at
        ``plate``: the foot stands flat on the plate, the knee points forward."""

        rise = self.plate_rise()
        back = (_ANKLE[0] - _SOLE_MIDDLE) * self.thick * (-1.0 if self.mirror else 1.0)
        ankle = plate - np.array([0.0, rise]) + np.array([back, -self.sole * self.thick])
        return _knee(hip, ankle, self.length, self.forward, self.shin), ankle

    def _stand(self, hip: np.ndarray, pedal: np.ndarray, planted: float) -> np.ndarray | None:
        """Where the near foot stands once the rider has stopped and put it down: on the ground a
        little ahead of the hip (as far down as the leg reaches). ``None`` while it rides."""

        if planted <= 0.0:
            return None
        ground = self.rig.at.get("ground")
        margin = self.rig.skin.margin
        floor = float(ground[1]) + margin if ground is not None else pedal[1] + self.crank
        down = min(floor, float(hip[1]) + 0.96 * self.leg) + self.plate_rise()  # sole down
        target = np.array([float(hip[0]) + self.forward * 0.12 * self.leg, down])
        stood: np.ndarray = pedal + (target - pedal) * min(planted, 1.0)
        return stood

    def _leg(self, into: list[_Placed], hip: np.ndarray, plate: np.ndarray,
             tint: tuple[float, float] | None, stand: np.ndarray | None = None) -> None:
        """The leg (thigh, shin, flat foot) from ``hip`` to the pedal plate whose middle is at
        ``plate``, and the pedal itself."""

        cut, size = self.cut, self.thick
        hub = self.hub()
        rise = self.plate_rise()
        top = plate - np.array([0.0, rise])
        # the crank arm from the hub to the plate's middle, the plate upright over its end
        into.append(self._crank_arm(hub, plate, tint))
        one = self._piece(cut.plate)
        into.append(place(one, top, top + np.array([0.0, self.plate_thick]), self.plate_thick,
                          tint))
        # the foot stands on the plate: the ankle is behind the ball of the foot
        knee, ankle = self.joints(hip, plate if stand is None else stand)
        foot = self._piece(cut.foot)
        into.append(place(foot, ankle, ankle + np.array([0.0, size]), size, tint))
        into.append(place(self._piece(cut.thigh), hip, knee, size, tint))
        into.append(place(self._piece(cut.shin), knee, ankle, size, tint))
        joint = cut.ink if tint is None else tuple(
            round(v * (1 - tint[0]) * tint[1] + 150 * tint[0]) for v in cut.ink)
        for at in (knee, ankle) if tint else (knee, hip, ankle):
            into.append(self._dot(at, size * 7.0, (joint[0], joint[1], joint[2], 255)))

    def _crank_arm(self, hub: np.ndarray, end: np.ndarray,
                   tint: tuple[float, float] | None) -> _Placed:
        """The crank from the hub to its pedal, a line of the drawing's own colour and width, on
        a round axle: without it the pedal floats beside the chain ring."""

        wide = max(self.style.width, _CRANK_STROKE * self.rig.skin.picture.height, 2.0)
        pad = math.ceil(2 * wide) + 2
        left = math.floor(min(hub[0], end[0])) - pad
        top = math.floor(min(hub[1], end[1])) - pad
        image = Image.new("RGBA", (math.ceil(max(hub[0], end[0])) + pad - left,
                                   math.ceil(max(hub[1], end[1])) + pad - top))
        points = [(float(hub[0] + (end[0] - hub[0]) * i / 8) - left,
                   float(hub[1] + (end[1] - hub[1]) * i / 8) - top) for i in range(9)]
        _crayon(image, points, self.style.outline, wide, random.Random(self.style.seed),
                self.style.wobble * 0.5)
        ImageDraw.Draw(image).ellipse(
            (points[0][0] - wide, points[0][1] - wide, points[0][0] + wide, points[0][1] + wide),
            fill=(*self.style.outline, 255))
        if tint is not None:
            image = _tinted(image, *tint)
        return image, float(left), float(top)

    @staticmethod
    def _dot(at: np.ndarray, radius: float, colour: tuple[int, int, int, int]
             ) -> tuple[Image.Image, float, float]:
        side = math.ceil(2 * radius) + 4
        image = Image.new("RGBA", (side, side))
        ImageDraw.Draw(image).ellipse((2, 2, side - 3, side - 3), fill=colour)
        return image, float(at[0]) - side / 2, float(at[1]) - side / 2

    # the Rider interface ---------------------------------------------------------------------

    def bounds(self) -> tuple[float, float, float, float]:
        behind, front = self._pose()
        boxes = [(x, y, x + im.width, y + im.height) for im, x, y in (*behind, *front)]
        return (min(b[0] for b in boxes), min(b[1] for b in boxes),
                max(b[2] for b in boxes), max(b[3] for b in boxes))

    def draw(self, picture: Image.Image, corner: tuple[float, float], behind: bool) -> None:
        far, near = self._pose()
        for image, x, y in (far if behind else near):
            _clipped(picture, image, round(x + corner[0]), round(y + corner[1]))


def _clipped(picture: Image.Image, image: Image.Image, x: int, y: int) -> None:
    left, top = max(0, -x), max(0, -y)
    if left >= image.width or top >= image.height:
        return
    picture.alpha_composite(image.crop((left, top, image.width, image.height)),
                            (x + left, y + top))
