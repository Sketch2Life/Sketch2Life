"""A rider on a vehicle that is pedalled: a stick child drawn in the vehicle's own crayon, seated
at the saddle, hands on the handlebar, its two legs following the turning pedals.

The stroke colour, width and wobble are read from the vehicle's drawing (as the landing gear reads
them). A head circle, a body line from the hip up to the shoulder, an arm to the handlebar and two
legs, each a thigh and a shin from the hip to its pedal (a two-bone reach), with a short stroke for
a shoe. The far leg and arm go behind the vehicle; the body, the near leg and the near arm go in
front of it. Any rig with a saddle, a handlebar and a pedal gets one.
"""

from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING, Final

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.cutout import _labelled
from sketch2life.infrastructure.story_video.layers.families.vehicle.landing_gear import (
    GearStyle,
    _circle,
    _grained,
    _wobbly,
    plain,
    style_of,
)

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.families.vehicle.rig_vehicle import (
        VehicleRig,
    )

JOINTS: Final = ("saddle", "handlebar", "pedal")
_CRANK_ARM: Final = 0.32  # a pedal's reach from the crank, of the largest wheel's radius
_CRANK_RATE: Final = 1.5  # crank turns for each wheel turn (as the rig turns it)
_CRANK_MOST: Final = 1.0  # the longest crank, a share of the wheel radius
_STRETCH: Final = 0.95  # the farthest a leg reaches, of thigh and shin: the knee never locks
# The stick child's proportions, in head diameters (the head is one unit across).
_NECK: Final = 0.3
_TORSO: Final = 1.8  # shoulder to hip
_UPPER_ARM: Final = 1.1
_FOREARM: Final = 1.0
_THIGH: Final = 1.6
_SHIN: Final = 1.6
_SHOE: Final = 0.5
_UNIT: Final = 0.14  # the least head diameter, of the vehicle drawing's height; larger where the
# legs must be longer to reach the pedals (the whole child grows, its proportions stay)
_LEANS: Final = (5.0, 50.0)  # the body leans this far towards the handlebar (degrees): the
# least lean from which the grip lies at a comfortable reach (a low, far bar bends the child over)
_ARM_FIT: Final = (0.85, 0.97)  # the comfortable reach, of the arm's whole length
_UPRIGHT: Final = (28.0, 35.0)  # sitting up to a close bar, the body leans at least this far,
# and as near the second as the arm allows (degrees): a natural, hunched riding lean
_HUNCH_FIT: Final = (0.55, 0.9)  # ...and the elbows bend so that the grip lies this far, of the
# arm: a close bar folds them more, a far one asks for more lean
# The hunched upright child, in head diameters: one smooth back from the hip to the neck's base,
# its chord leaning this far forward (degrees) and this long; the lower back leaves the hip this
# far forward (degrees), never behind the saddle, and the hunch bows the upper back out behind.
_SPINE_LEAN: Final = 24.0
_SPINE: Final = 1.4
_LOW_BACK: Final = 5.0
_SPINE_BOW: Final = 0.2  # the upper back's bow behind the chord (the curve rounds it to ~0.15)
_SHOULDER_AT: Final = (0.85, 0.12)  # the shoulder: this far up the back, this far ahead of it
_SHORT_NECK: Final = (0.15, 28.0)  # a short neck, leaning this far forward (degrees)
_BIG_HEAD: Final = 1.15  # ...under a head this much larger: a child's
_SEAT_AHEAD: Final = (0.15, 0.1)  # the hip sits this far ahead of the saddle joint, on its
# front, and this far up on its top (head diameters): the thighs slope down, the knees open
_ARM_HANG: Final = 30.0  # the upper arm reaches forward and down, this far from straight down
_ARM_BEND: Final = 125.0  # ...and the elbow opens this far (degrees): its arms are sized to it
_ARMS: Final = (0.55, 1.3)  # ...within this upper arm's length, in head diameters
_FOREARM_SHARE: Final = 0.95  # the forearm's length, of the upper arm's
_FAR_LEG: Final = (0.1, 0.75)  # the far leg sits this far back (head diameters), this thin
_HEAD_TILT: Final = 0.4  # bent over, the head leans this share of the body's lean: it looks up
_HEAD_TILTS: Final = {"reach": 10.0}  # ...else this far (degrees) ahead
_POSTURE_LEAN: Final = 30.0  # a body leaning further than this rides bent over ("lean")
_POSTURE_REACH: Final = 35.0  # an upright body whose arms point forward, less than this far
# down (degrees), reaches for a high bar ("reach")
_SWAY: Final = 0.02  # how far the lean rocks with each push (radians)
_HAND: Final = 0.022  # a round hand's radius, of the vehicle drawing's height
_BAR_AROUND: Final = 0.4  # the handlebar's stroke is looked for this near its joint, of the height
_TO_SADDLE: Final = 0.6  # ...and no further towards the saddle than this, of the way to it
_BAR_BELOW: Final = 0.1  # ...and no further below the joint than this (the head tube goes on)
_BAR_CLOSE: Final = 0.03  # crayon gaps and grain this wide (of the height) are shut first
_SPUR: Final = 0.03  # a side twig of the thinned stroke shorter than this (of the height) is grain
_HOLD: Final = 0.3  # the hand holds the bar this far in from its end, of a head diameter
_HOLD_UPRIGHT: Final = 0.6  # ...sitting up the fist wraps the grip with its end showing behind
_LEG: Final = 0.85  # the legs are this thick, of the body's stick
_TOE: Final = (4.0, 8.0)  # a foot's heel is down this far at mid-stroke, and this much more at
# the bottom of the stroke, less at the top (degrees)
_ON_INK: Final = 0.03  # a handlebar joint must lie this near the drawn ink, of the height
_BREATH: Final = 0.015  # how far the chest and head rise and sink with the pedals, of the torso
_PLATE: Final = 0.07  # a pedal plate's stroke, of the vehicle drawing's height
_CRANK_ROOM: Final = 0.55  # the longest crank, of the hub's height over the ground
_CRANK_LEAST: Final = 0.35  # ...and the shortest
_CHAINRING: Final = 0.42  # the drawn chain ring's reach, of the drawn pedal's: the drawn crank
# arm and pedal past it give way to the rider's own crank arms and plates
_SEAT_BACK: Final = 0.05  # the hip sits this far back from the saddle joint, of the height
_ELBOW: Final = 0.04  # how much the elbows give with each push, of a forearm
_FAR_ARM: Final = 0.02  # the far arm's offset back and up, of the height, so both arms show
_WOBBLE: Final = 1.15  # the rider's line wobbles this much more than the vehicle's
_BOB: Final = 0.03  # how far the hip rises and sinks with each push, of a thigh
_STROKE: Final = 0.028  # the thinnest stick, of the vehicle drawing's height
_STEP: Final = 0.7  # a crayon line wobbles at every this many strokes along it
_INK: Final = 0.7  # the stick child is the vehicle's crayon pressed harder: a darker shade,
# so that its legs read across a frame drawn in the same colour
_FAR: Final = 0.3  # the far limbs fade this much towards the paper
_PAPER: Final = (246, 240, 226)
_PASSES: Final = 3


def _knee(hip: np.ndarray, foot: np.ndarray, length: float, forward: float,
          lower: float | None = None) -> np.ndarray:
    """Where the knee is for a thigh of ``length`` and a shin of ``lower`` (``length`` too when
    not given) from ``hip`` to ``foot``: on the side the rider faces (``forward`` +1 right, -1
    left)."""

    shin = length if lower is None else lower
    span = foot - hip
    reach = float(np.hypot(*span))
    if reach < 1e-6:
        ahead: np.ndarray = hip + np.array([forward * length, 0.0])
        return ahead
    reach = min(max(reach, abs(length - shin) * 1.001), (length + shin) * 0.999)
    along = (length * length - shin * shin + reach * reach) / (2 * reach)
    middle = hip + span / float(np.hypot(*span)) * along
    side = math.sqrt(max(length * length - along * along, 0.0))
    normal = np.array([-span[1], span[0]]) / float(np.hypot(*span))
    if normal[0] * forward < 0:
        normal = -normal
    knee: np.ndarray = middle + normal * side
    return knee


def _drawn_pedal(rig: VehicleRig, hub: np.ndarray) -> np.ndarray | None:
    """The drawn pedal (the crank's ink farthest from its hub), in the drawing's pixels."""

    layer = rig.skin.layers.get("crank") if rig.crank else None
    if layer is None:
        return None
    alpha = np.asarray(layer)[..., 3] > 100
    ys, xs = np.nonzero(alpha)
    if len(xs) < 10:
        return None
    far = np.hypot(xs - hub[0], ys - hub[1])
    # A crank is shorter than the wheels and its drawn pedal hangs below the hub; the frame
    # tubes the crank layer took along run up and away from it.
    keep = (far <= _CRANK_MOST * max(rig.radii.values())) & (ys >= hub[1])
    if keep.sum() < 10:
        return None
    xs, ys, far = xs[keep], ys[keep], far[keep]
    # The ink round the farthest point only: the chain ring's far side must not pull it back.
    tip = int(np.argmax(far))
    near_tip = np.hypot(xs - xs[tip], ys - ys[tip]) <= 0.25 * far[tip]
    point: np.ndarray = np.array([xs[near_tip].mean(), ys[near_tip].mean()])
    return point


def _dense(points: list[tuple[float, float]], step: float) -> list[tuple[float, float]]:
    """``points`` with more points between them, ``step`` apart: a crayon wobbles all along a
    line, not only at its ends."""

    if len(points) < 2:
        return points
    dense = [points[0]]
    for (ax, ay), (bx, by) in zip(points, points[1:], strict=False):
        count = max(1, math.ceil(math.hypot(bx - ax, by - ay) / max(step, 1.0)))
        dense.extend((ax + (bx - ax) * k / count, ay + (by - ay) * k / count)
                     for k in range(1, count + 1))
    return dense


def _ink(picture: Image.Image) -> np.ndarray:
    alpha: np.ndarray = np.asarray(picture.convert("RGBA"))[..., 3] > 100
    return alpha


def _thinned(mask: np.ndarray) -> np.ndarray:
    """``mask`` thinned to lines one pixel wide (Zhang and Suen's thinning)."""

    image = np.pad(mask.astype(np.uint8), 1)
    while True:
        changed = False
        for step in (0, 1):
            p2, p3, p4 = image[:-2, 1:-1], image[:-2, 2:], image[1:-1, 2:]
            p5, p6, p7 = image[2:, 2:], image[2:, 1:-1], image[2:, :-2]
            p8, p9 = image[1:-1, :-2], image[:-2, :-2]
            ring = [p2, p3, p4, p5, p6, p7, p8, p9, p2]
            count = sum(ring[:8])
            turns = sum(((a == 0) & (b == 1)).astype(np.uint8)
                        for a, b in zip(ring[:-1], ring[1:], strict=True))
            if step == 0:
                away = (p2 * p4 * p6 == 0) & (p4 * p6 * p8 == 0)
            else:
                away = (p2 * p4 * p8 == 0) & (p2 * p6 * p8 == 0)
            core = image[1:-1, 1:-1]
            drop = (core == 1) & (count >= 2) & (count <= 6) & (turns == 1) & away
            if drop.any():
                core[drop] = 0
                changed = True
        if not changed:
            thin: np.ndarray = image[1:-1, 1:-1] > 0
            return thin


def _neighbours(line: np.ndarray) -> np.ndarray:
    padded = np.pad(line, 1).astype(np.uint8)
    count = np.zeros_like(padded)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy or dx:
                count += np.roll(np.roll(padded, dy, 0), dx, 1)
    inner: np.ndarray = count[1:-1, 1:-1]
    return inner


def _one_wide(line: np.ndarray) -> np.ndarray:
    """``line`` without the corner pixels a thinning leaves at its steps (a pixel whose two
    neighbours touch each other): one pixel wide, so that each free end has one neighbour."""

    kept = line.copy()
    for y, x in zip(*np.nonzero(line), strict=True):
        box = kept[max(y - 1, 0):y + 2, max(x - 1, 0):x + 2].copy()
        box[y - max(y - 1, 0), x - max(x - 1, 0)] = False
        others = np.argwhere(box)
        if len(others) == 2 and np.abs(others[0] - others[1]).max() <= 1:
            kept[y, x] = False
    return kept


def _pruned(line: np.ndarray, length: int) -> np.ndarray:
    """``line`` without the twigs shorter than ``length`` that branch off it: every end is cut
    back by ``length``, then the ends left grow back along the line as far."""

    kept = line.copy()
    for _ in range(length):
        ends = kept & (_neighbours(kept) <= 1)
        if not ends.any():
            break
        kept &= ~ends
    for _ in range(length):
        ends = kept & (_neighbours(kept) == 1)
        grown = line & ~kept & (_neighbours(ends) > 0)
        if not grown.any():
            break
        kept |= grown
    return kept


def bar_stroke(picture: Image.Image, bar: tuple[float, float], saddle: np.ndarray
               ) -> tuple[np.ndarray, np.ndarray] | None:
    """The handlebar's stroke thinned to a line round the ``bar`` joint (moved onto the nearest
    ink when it lies a little beside it): its points and its free ends, as ``(x, y)`` rows. The
    stroke is the ink joined to the joint near it, cut short below it (the head tube goes on)
    and short of the ``saddle`` (the top tube goes on); an end made by a cut is no end of the
    bar."""

    solid = _ink(picture)
    height = picture.height
    ys, xs = np.nonzero(solid)
    if len(xs) == 0:
        return None
    gap = np.hypot(xs - bar[0], ys - bar[1])
    if gap.min() > _ON_INK * height:
        return None
    seed = (int(xs[int(np.argmin(gap))]), int(ys[int(np.argmin(gap))]))
    reach = min(_BAR_AROUND * height, _TO_SADDLE * float(np.hypot(*(saddle - np.array(bar)))))
    floor = bar[1] + _BAR_BELOW * height
    rows, cols = np.mgrid[0:solid.shape[0], 0:solid.shape[1]]
    window = (np.hypot(cols - bar[0], rows - bar[1]) <= reach) & (rows <= floor)
    close = max(3, round(_BAR_CLOSE * height)) | 1
    # A crayon stroke is grainy and broken: shut its gaps, so that it thins to one line.
    shut = Image.fromarray(np.where(solid, 255, 0).astype(np.uint8), "L").filter(
        ImageFilter.MaxFilter(close)).filter(ImageFilter.MinFilter(close))
    near = Image.fromarray(np.where((np.asarray(shut) > 0) & window, 255, 0).astype(np.uint8),
                           "L")
    joined = next((runs for runs in _labelled(near)
                   if any(row == seed[1] and start <= seed[0] < end for row, start, end in runs)),
                  None)
    if joined is None:
        return None
    stroke = np.zeros(solid.shape, dtype=bool)
    for row, start, end in joined:
        stroke[row, start:end] = True
    line = _one_wide(_pruned(_one_wide(_thinned(stroke)), max(2, round(_SPUR * height))))
    neighbours = _neighbours(line)
    rim = 3.0
    inside = (np.hypot(cols - bar[0], rows - bar[1]) <= reach - rim) & (rows <= floor - rim)
    ends = line & (neighbours == 1) & inside
    ly, lx = np.nonzero(line)
    ey, ex = np.nonzero(ends)
    return np.column_stack([lx, ly]).astype(np.float64), np.column_stack([ex, ey]).astype(
        np.float64)


def grip_of(picture: Image.Image, bar: tuple[float, float], saddle: np.ndarray, forward: float,
            shoulder: np.ndarray, reach: float, hold: float,
            found: tuple[np.ndarray, np.ndarray] | None | bool = True) -> np.ndarray | None:
    """Where a hand from ``shoulder`` (an arm ``reach`` long) holds the drawn handlebar: on its
    stroke, ``hold`` in from the free end nearest the rider that the hand reaches, else at the
    stroke's point nearest the rider within reach. ``None`` when no part of the bar is within
    reach; the joint itself when no stroke is drawn about it. ``found`` is the bar's stroke
    when already read (``True`` reads it)."""

    if isinstance(found, bool):
        found = bar_stroke(picture, bar, saddle)
    if found is None:
        point: np.ndarray = np.array(bar, dtype=np.float64)
        return point if float(np.hypot(*(point - shoulder))) <= reach else None
    line, ends = found
    within = line[np.hypot(*(line - shoulder).T) <= reach]
    if len(within) == 0:
        return None
    back = -forward
    reached = ends[np.hypot(*(ends - shoulder).T) <= reach] if len(ends) else ends
    if len(reached):
        end = reached[int(np.argmax(back * reached[:, 0]))]
        apart = np.hypot(*(within - end).T)
        held: np.ndarray = within[int(np.argmin(np.abs(apart - hold)))]
        return held
    nearest: np.ndarray = within[int(np.argmax(back * within[:, 0]))]
    return nearest


def _bent(start: np.ndarray, end: np.ndarray, upper: float, lower: float) -> np.ndarray:
    """The elbow of an ``upper`` arm and a ``lower`` arm from ``start`` to ``end``: the one of
    the two bends that hangs lower."""

    one = _knee(start, end, upper, 1.0, lower)
    other = _knee(start, end, upper, -1.0, lower)
    return one if one[1] >= other[1] else other


def _crayon(layer: Image.Image, points: list[tuple[float, float]], colour: tuple[int, int, int],
            wide: float, chance: random.Random, wobble: float, closed: bool = False) -> None:
    """A crayon line gone over a few times, each pass off the last and pressed unevenly along
    its length (thicker and thinner)."""

    draw = ImageDraw.Draw(layer)
    for _ in range(_PASSES):
        line = _wobbly(points, wobble * wide, chance)
        if closed:
            line = [*line, line[0]]
        shade = chance.randint(-14, 10)
        tone = (*(min(max(v + shade, 0), 255) for v in colour), chance.randint(215, 255))
        phase, speed = chance.uniform(0, math.tau), chance.uniform(0.25, 0.6)
        for i, (a, b) in enumerate(zip(line, line[1:], strict=False)):
            press = 0.8 + 0.25 * (0.5 + 0.5 * math.sin(phase + speed * i))
            draw.line([a, b], fill=tone, width=max(1, round(wide * press)), joint="curve")
            draw.ellipse((b[0] - wide * press / 2, b[1] - wide * press / 2,
                          b[0] + wide * press / 2, b[1] + wide * press / 2), fill=tone)


def _crank_colour(rig: VehicleRig) -> tuple[int, int, int] | None:
    layer = rig.skin.layers.get("crank")
    if layer is None:
        return None
    data = np.asarray(layer.convert("RGBA")).astype(np.float64)
    inked = data[..., 3] > 200
    if inked.sum() < 10:
        return None
    rgb = np.median(data[inked][:, :3], axis=0)
    return (round(rgb[0]), round(rgb[1]), round(rgb[2]))


def _ring_only(rig: VehicleRig, hub: np.ndarray, reach: float) -> None:
    """Keep of the drawn crank only its chain ring (within ``reach`` of ``hub``): the rider's
    own crank arms and pedal plates turn in place of the drawn ones."""

    layer = rig.skin.layers.get("crank")
    if layer is None:
        return
    data = np.asarray(layer).copy()
    ys, xs = np.mgrid[0:data.shape[0], 0:data.shape[1]]
    data[np.hypot(xs - hub[0], ys - hub[1]) > reach] = 0
    rig.skin.layers["crank"] = Image.fromarray(data, layer.mode)


class Rider:
    """A stick rider seated on one posed vehicle: drawn with every frame the vehicle's rig poses."""

    def __init__(self, rig: VehicleRig, style: GearStyle) -> None:
        self.rig = rig
        at, margin = rig.at, rig.skin.margin
        saddle, bar, pedal = (np.array(at.get(name), dtype=np.float64) + margin for name in JOINTS)
        self.faces_left = bar[0] < saddle[0]
        self.forward = -1.0 if self.faces_left else 1.0
        drawn = rig.skin.picture.height
        self.saddle = saddle - np.array([self.forward * _SEAT_BACK * drawn, 0.0])
        self.pedal = pedal
        drawn_reach = _CRANK_ARM * max(rig.radii.values())
        self.drawn_pedal = _drawn_pedal(rig, pedal - margin)
        self.down = np.array([0.0, 1.0])  # the way the crank points at rest
        if self.drawn_pedal is not None:
            offset = self.drawn_pedal - (pedal - margin)
            drawn_reach = float(np.hypot(*offset))
            self.down = offset / max(drawn_reach, 1e-6)
        ground = at.get("ground")
        floor = (float(ground[1]) + margin) if ground is not None else pedal[1] + drawn_reach
        room = max(floor - pedal[1], 1.0)
        longest = min(drawn_reach, _CRANK_ROOM * room)
        if self.CRANK_OF_DRAWN is not None:  # pedals on the drawn crank circle
            longest = self.CRANK_OF_DRAWN * drawn_reach
        self.crank = self._crank(longest, room, drawn)
        self.ring = _CHAINRING * drawn_reach
        self.crank_colour = _crank_colour(rig) or style.outline
        self.unit = self._unit(self.crank, drawn)
        unit = self.unit
        self.length, self.shin = _THIGH * unit, _SHIN * unit
        self.leg = self.length + self.shin
        self.torso, self.neck, self.radius = _TORSO * unit, _NECK * unit, unit / 2
        self.upper, self.forearm = _UPPER_ARM * unit, _FOREARM * unit
        self.hand = max(_HAND * drawn, 0.6 * max(style.width, _STROKE * drawn))
        self.style = style
        self.wide = max(style.width, _STROKE * drawn)
        self.shoe = _SHOE * unit
        self.plate = _PLATE * drawn
        self.height = self.torso + self.neck + 2 * self.radius + self.leg
        self.kind = "upright"
        self.lean, self.bar = self._grip(rig, (bar[0] - margin, bar[1] - margin))
        self.bar = self.bar + margin
        self.sit = np.zeros(2)  # where the hip sits, from the saddle point
        if self.kind == "upright":  # hunched, it sits compactly on the saddle's front
            front = saddle + np.array([self.forward * _SEAT_AHEAD[0], -_SEAT_AHEAD[1]]) * unit
            self.sit = front - self.saddle

    CRANK_OF_DRAWN: float | None = None  # the pedals' orbit, of the drawn pedal's reach
    STRETCH = _STRETCH  # the farthest a leg reaches, of thigh and shin

    def _unit(self, crank: float, drawn: float) -> float:
        """One head diameter: the whole child is as large as its legs need to reach the lowest
        pedal of a ``crank`` that long, and no smaller than its least size."""

        lowest = float(np.hypot(*(self.pedal - self.saddle))) + crank
        return max(_UNIT * drawn, lowest / (self.STRETCH * (_THIGH + _SHIN)))

    def _crank(self, longest: float, room: float, drawn: float) -> float:
        """The longest crank, to ``longest``, about which the knees never rise over the hip (a
        long crank lifts the top foot so close under the hip that the knee must fold up)."""

        turns = [np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
                 for a in np.linspace(0, math.tau, 24, endpoint=False)]
        least = _CRANK_LEAST * room
        crank = longest
        while crank > least:
            thigh = _THIGH * self._unit(crank, drawn)
            shin = _SHIN * thigh / _THIGH
            if all(_knee(self.saddle, self.pedal + turn @ self.down * crank, thigh,
                         self.forward, shin)[1] >= self.saddle[1] + _BOB * thigh
                   for turn in turns):
                return crank
            crank -= 0.01 * room
        return max(least, min(longest, crank))

    def _shoulder(self, hip: np.ndarray, lean: float) -> np.ndarray:
        at: np.ndarray = hip + self.torso * np.array([self.forward * math.sin(lean),
                                                       -math.cos(lean)])
        return at

    def _grip(self, rig: VehicleRig, bar: tuple[float, float]) -> tuple[float, np.ndarray]:
        """The body's lean (radians) and the grip (in the drawing's pixels), by one rule for any
        drawn bicycle, which also tells how the child rides it (``kind``). From the least lean
        (5 to 50 degrees) at which the shoulder lies at a comfortable reach of the grip: bent
        over a bar that needs more than 30 degrees ("lean"); sitting up, arms stretched forward
        to a bar the arms reach nearly level ("reach"); else sitting up to a close, low bar with
        the back rounded and the elbows bent ("upright"). A bar never at a comfortable reach
        takes the lean that comes nearest it."""

        margin = rig.skin.margin
        arm = self.upper + self.forearm
        hip = self.saddle - margin
        line = bar_stroke(rig.skin.picture, bar, hip)
        fallback = np.array(bar, dtype=np.float64)

        def held(lean: float) -> tuple[np.ndarray, float]:
            shoulder = self._shoulder(hip, lean)
            grip = grip_of(rig.skin.picture, bar, hip, self.forward, shoulder,
                           _ARM_FIT[1] * arm, _HOLD * self.unit, line)
            if grip is None:  # nothing within reach: the bar's point nearest the shoulder
                grip = (line[0][int(np.argmin(np.hypot(*(line[0] - shoulder).T)))]
                        if line is not None else fallback)
            return grip, float(np.hypot(*(grip - shoulder))) / arm

        leans = [math.radians(float(d)) for d in np.arange(_LEANS[0], _LEANS[1] + 0.5, 1.0)]
        tried = [(lean, *held(lean)) for lean in leans]
        fitting = [one for one in tried if _ARM_FIT[0] <= one[2] <= _ARM_FIT[1]]
        middle = sum(_ARM_FIT) / 2
        lean, grip, _ = (fitting[0] if fitting
                         else min(tried, key=lambda one: abs(one[2] - middle)))
        if math.degrees(lean) > _POSTURE_LEAN:
            self.kind = "lean"
            return lean, grip
        ahead, down = (grip - self._shoulder(hip, lean)) * np.array([self.forward, 1.0])
        if ahead > 0 and math.degrees(math.atan2(down, ahead)) < _POSTURE_REACH:
            self.kind = "reach"
            return lean, grip
        # Sitting up to a close bar: hunched at a natural lean, never less than the least, more
        # only when the grip is too far for the bent arms; the elbows bend clearly.
        self.kind = "upright"
        upright = [one for one in tried if math.degrees(one[0]) >= _UPRIGHT[0]]
        if not upright:
            return lean, grip

        def miss(one: tuple[float, np.ndarray, float]) -> tuple[float, float]:
            share = one[2]
            off = max(0.0, _HUNCH_FIT[0] - share) + max(0.0, share - _HUNCH_FIT[1])
            return round(off, 2), abs(math.degrees(one[0]) - _UPRIGHT[1])

        lean, grip, _ = min(upright, key=miss)
        wrapped = grip_of(rig.skin.picture, bar, hip, self.forward, self._shoulder(hip, lean),
                          _ARM_FIT[1] * arm, _HOLD_UPRIGHT * self.unit, line)
        return lean, (grip if wrapped is None else wrapped)

    def posture(self) -> str:
        """How the child rides this bicycle, for the log: ``"lean"`` bent over a low, far bar,
        ``"reach"`` upright with the arms stretched forward to a high, far one, else
        ``"upright"`` (sitting up, the back rounded, the arms bent down to a close bar)."""

        return self.kind

    def back(self, hip: np.ndarray, shoulder: np.ndarray) -> list[np.ndarray]:
        """The straight back from hip to shoulder, bent over or reaching (the hunched upright
        back is ``spine``)."""

        return [hip, shoulder]

    def _angle(self) -> float:
        distance = self.rig.last[0]
        return math.pi / 2 + _CRANK_RATE * self.forward * distance / max(self.rig.radii.values())

    def _hip(self, angle: float) -> np.ndarray:
        lift = self.rig.last[1] + _BOB * self.length * abs(math.sin(angle))  # sits, then rises
        hip: np.ndarray = self.saddle + self.sit - np.array([0.0, lift])
        return hip

    def feet(self) -> tuple[np.ndarray, np.ndarray]:
        """Where the near and the far pedal are in the posed picture now: on the drawn pedal as
        the crank turns it, or on a pedal circle of its own where no crank was drawn. The two
        are half a turn apart."""

        held = self.rig.worlds.get("crank")
        if held is not None and self.drawn_pedal is not None:
            margin = self.rig.skin.margin
            turn = np.asarray(held)
            centre = (turn @ np.array([*(self.pedal - margin), 1.0]))[:2] + margin
            arm = turn[:2, :2] @ self.down * self.crank
            return centre + arm, centre - arm
        angle = self._angle()
        centre = self.pedal - np.array([0.0, self.rig.last[1]])
        turn = np.array([math.cos(angle), math.sin(angle)]) * self.crank
        return centre + turn, centre - turn

    def hub(self) -> np.ndarray:
        """Where the crank turns in the posed picture now."""

        near, far = self.feet()
        centre: np.ndarray = (near + far) / 2
        return centre

    def legs(self) -> tuple[list[np.ndarray], list[np.ndarray]]:
        """The hip, knee and foot (standing on its pedal plate) of the near and the far leg."""

        hip = self._hip(self._angle())
        lift = np.array([0.0, 0.5 * self.wide])
        near, far = (foot - lift for foot in self.feet())
        back = hip + np.array([-self.forward, -0.5]) * _FAR_LEG[0] * self.unit  # set apart
        return ([hip, _knee(hip, near, self.length, self.forward, self.shin), near],
                [back, _knee(back, far, self.length, self.forward, self.shin), far])

    def spine(self, hip: np.ndarray, breath: np.ndarray) -> tuple[list[np.ndarray], np.ndarray,
                                                                np.ndarray]:
        """The hunched back: points of one smooth curve from the hip to the neck's base, the
        shoulder on it and the head's centre."""

        unit = 2 * self.radius

        def way(degrees: float) -> np.ndarray:
            turn = math.radians(degrees)
            return np.array([self.forward * math.sin(turn), -math.cos(turn)])

        lean = math.radians(_SPINE_LEAN)
        behind = np.array([-self.forward * math.cos(lean), -math.sin(lean)])
        length = _SPINE * unit
        base = hip + way(_SPINE_LEAN) * length + breath
        low = hip + way(_LOW_BACK) * length / 3  # the lower back rises nearly straight up
        high = hip + way(_SPINE_LEAN) * length * 0.75 + behind * _SPINE_BOW * unit

        def at(t: float) -> np.ndarray:
            point: np.ndarray = ((1 - t) ** 3 * hip + 3 * (1 - t) ** 2 * t * low
                                 + 3 * (1 - t) * t * t * high + t ** 3 * base)
            return point

        curve = [at(i / 10) for i in range(11)]
        shoulder = at(_SHOULDER_AT[0]) + np.array([self.forward, 0.0]) * _SHOULDER_AT[1] * unit
        head = base + way(_SHORT_NECK[1]) * (_SHORT_NECK[0] * unit + _BIG_HEAD * self.radius)
        return curve, shoulder, head

    def body(self) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
        """The hip, the shoulder, the head's centre and its radius now."""

        angle = self._angle()
        return self._upper(self._hip(angle), math.sin(2 * angle))

    def top(self) -> float:
        """How high the rider's head comes as it pedals (in the posed picture's pixels)."""

        rises = np.array([0.0, _BOB * self.length])
        _, _, head, radius = self._upper(self.saddle + self.sit - rises, 0.0)
        return float(head[1]) - radius - 2 * self.wide - self.plate

    def _upper(self, hip: np.ndarray, swing: float) -> tuple[np.ndarray, np.ndarray, np.ndarray,
                                                             float]:
        """The hip, the shoulder, the head's centre and its radius over ``hip``, the body
        ``swing`` (-1 to 1) of the way through its sway and its breath."""

        breath = np.array([0.0, -_BREATH * self.torso * swing])
        if self.kind == "upright":
            _, shoulder, head = self.spine(hip, breath)
            return hip, shoulder, head, _BIG_HEAD * self.radius
        lean = self.lean + _SWAY * swing
        up = np.array([self.forward * math.sin(lean), -math.cos(lean)])
        shoulder = hip + up * self.torso + breath
        tilt = (_HEAD_TILT * lean if self.kind == "lean"  # it looks ahead
                else math.radians(_HEAD_TILTS[self.kind]))
        ahead = np.array([self.forward * math.sin(tilt), -math.cos(tilt)])
        head = shoulder + ahead * (self.neck + self.radius)  # the neck ends on the head's rim
        return hip, shoulder, head, self.radius

    def arm(self, shoulder: np.ndarray, far: bool = False) -> list[np.ndarray]:
        """Shoulder, elbow (bent down, giving a little with each push) and hand on the grip,
        which rises with the spring. The far arm is set a little back and up, so both show."""

        hand = self.grip()
        angle = self._angle() + (math.pi / 2 if far else 0.0)
        if far:
            shift = _FAR_ARM * self.rig.skin.picture.height
            shoulder = shoulder + np.array([-self.forward * shift, -0.5 * shift])
            hand = hand + np.array([-self.forward * 0.5 * shift, -0.5 * shift])
        give = 1 - _ELBOW * (1 + math.sin(2 * angle)) / 2
        upper, lower = self.upper * give, self.forearm * give
        if self.kind != "upright":
            return [shoulder, _bent(shoulder, hand, upper, lower), hand]
        # Hunched: arms sized so the elbow opens wide, the upper arm reaching forward and down.
        reach = float(np.hypot(*(hand - shoulder)))
        bend = math.radians(_ARM_BEND)
        whole = math.sqrt(1 + _FOREARM_SHARE ** 2 - 2 * _FOREARM_SHARE * math.cos(bend))
        upper = min(max(reach / whole, _ARMS[0] * self.unit), _ARMS[1] * self.unit) * give
        lower = _FOREARM_SHARE * upper
        down = math.radians(_ARM_HANG)
        hang = np.array([self.forward * math.sin(down), math.cos(down)])
        elbow = max((_knee(shoulder, hand, upper, side, lower) for side in (1.0, -1.0)),
                    key=lambda e: float(np.dot((e - shoulder) / upper, hang)))
        return [shoulder, elbow, hand]

    def grip(self) -> np.ndarray:
        """Where the hands hold the handlebar in the posed picture now."""

        held: np.ndarray = self.bar - np.array([0.0, self.rig.last[1]])
        return held

    def _stroke(self, layer: Image.Image, points: list[np.ndarray], corner: tuple[float, float],
                chance: random.Random, shade: float, closed: bool = False) -> None:
        ink = [v * _INK for v in self.style.outline]
        colour = tuple(round(v + (paper - v) * (1 - shade)) for v, paper in zip(ink, _PAPER,
                                                                                 strict=True))
        self._line(layer, points, corner, (colour[0], colour[1], colour[2]), self.wide, chance,
                   closed)

    def _line(self, layer: Image.Image, points: list[np.ndarray], corner: tuple[float, float],
              colour: tuple[int, int, int], wide: float, chance: random.Random,
              closed: bool = False) -> None:
        line = _dense([(float(p[0] + corner[0]), float(p[1] + corner[1])) for p in points],
                      _STEP * wide)
        _crayon(layer, line, colour, wide, chance, _WOBBLE * self.style.wobble, closed)

    def _limb(self, layer: Image.Image, corner: tuple[float, float], leg: list[np.ndarray],
              chance: random.Random, shade: float, hub: np.ndarray, thin: float = 1.0) -> None:
        phase = float(np.clip((leg[2][1] - hub[1]) / max(self.crank, 1.0), -1.0, 1.0))
        # the foot rides its pedal: heel down at the bottom of the stroke, toe down at the top
        tilt = math.radians(_TOE[0] + _TOE[1] * phase)
        along = np.array([self.forward * math.cos(tilt), -math.sin(tilt)]) * self.shoe
        foot = leg[2]
        for points in (leg, [foot - 0.4 * along, foot + 0.6 * along]):
            ink = [v * _INK for v in self.style.outline]
            colour = tuple(round(v + (paper - v) * (1 - shade))
                           for v, paper in zip(ink, _PAPER, strict=True))
            self._line(layer, points, corner, (colour[0], colour[1], colour[2]),
                       thin * self.wide, chance)

    def _pedal(self, layer: Image.Image, corner: tuple[float, float], hub: np.ndarray,
               plate: np.ndarray, chance: random.Random, shade: float) -> None:
        """A crank arm from the hub to a pedal plate, in the drawn crank's colour."""

        colour = tuple(round(v + (paper - v) * (1 - shade))
                       for v, paper in zip(self.crank_colour, _PAPER, strict=True))
        tone = (colour[0], colour[1], colour[2])
        self._line(layer, [hub, plate], corner, tone, 0.8 * self.wide, chance)
        half = np.array([self.plate / 2, 0.0])
        self._line(layer, [plate - half, plate + half], corner, tone, 1.3 * self.wide, chance)

    def _hand(self, layer: Image.Image, corner: tuple[float, float], at: np.ndarray,
              chance: random.Random, shade: float) -> None:
        ring = [np.array(p) for p in _circle((float(at[0]), float(at[1])), self.hand, 14)]
        self._stroke(layer, ring, corner, chance, shade, closed=True)
        dot = [np.array(p) for p in _circle((float(at[0]), float(at[1])), self.hand / 2, 8)]
        self._stroke(layer, dot, corner, chance, shade, closed=True)  # a small closed fist

    def bounds(self) -> tuple[float, float, float, float]:
        """The box (in the posed picture's pixels) the rider reaches over now."""

        near, far = self.legs()
        hip, shoulder, head, radius = self.body()
        points = np.array([*near, *far, hip, shoulder, *self.arm(shoulder),
                           *self.arm(shoulder, far=True)])
        pad = 2 * self.wide + self.plate
        return (min(points[:, 0].min(), head[0] - radius) - pad,
                min(points[:, 1].min(), head[1] - radius) - pad,
                max(points[:, 0].max(), head[0] + radius) + pad,
                max(points[:, 1].max(), head[1] + radius) + pad)

    def on(self, layer: Image.Image, x: int, y: int) -> tuple[Image.Image, int, int]:
        """The vehicle's posed ``layer`` (laid at ``(x, y)``) with the rider drawn on it, on a
        picture grown wherever the rider reaches past it, and where that picture is laid."""

        left, top, right, _ = self.bounds()
        grow_left = max(0, math.ceil(-left))
        grow_top = max(0, math.ceil(-top))
        grow_right = max(0, math.ceil(right - layer.width))
        grown = Image.new("RGBA", (layer.width + grow_left + grow_right,
                                   layer.height + grow_top))
        corner = (float(grow_left), float(grow_top))
        self.draw(grown, corner, behind=True)
        grown.alpha_composite(layer.convert("RGBA"), (grow_left, grow_top))
        self.draw(grown, corner, behind=False)
        return grown, x - grow_left, y - grow_top

    def draw(self, picture: Image.Image, corner: tuple[float, float], behind: bool) -> None:
        """Draw the far leg and arm (``behind``, before the vehicle) or the body, the head, the
        near leg and the near arm (after it), for the vehicle laid at ``corner`` now."""

        seed = self.style.seed + round(self.rig.last[0] / 6)  # the crayon shivers as it rides
        chance = random.Random(seed * 2 + behind)
        layer = Image.new("RGBA", picture.size)
        near, far = self.legs()
        hip, shoulder, head, radius = self.body()
        arm = self.arm(shoulder)
        hub = self.hub()
        if behind:
            self._pedal(layer, corner, hub, far[2] + [0.0, 0.5 * self.wide], chance, 1 - _FAR)
            self._limb(layer, corner, far, chance, 1 - _FAR, hub, _LEG * _FAR_LEG[1])
            back = self.arm(shoulder, far=True)
            self._stroke(layer, back, corner, chance, 1 - _FAR)
            self._hand(layer, corner, back[2], chance, 1 - _FAR)
        else:
            if self.kind == "upright":
                breath_up = np.array([0.0, -_BREATH * self.torso * math.sin(2 * self._angle())])
                curve, _, _ = self.spine(hip, breath_up)
                reach = head - curve[-1]
                rim = head - reach / max(float(np.hypot(*reach)), 1e-6) * radius
                self._stroke(layer, [*curve, rim], corner, chance, 1.0)
            else:
                reach = head - shoulder
                neck = head - reach / max(float(np.hypot(*reach)), 1e-6) * radius  # on the rim
                self._stroke(layer, [*self.back(hip, shoulder), neck], corner, chance, 1.0)
            ring = [np.array(p) for p in _circle((float(head[0]), float(head[1])), radius, 28)]
            ImageDraw.Draw(layer).polygon(  # a white face, not the scene behind it
                [(float(p[0] + corner[0]), float(p[1] + corner[1])) for p in ring],
                fill=(255, 255, 255, 255))
            self._stroke(layer, ring, corner, chance, 1.0, closed=True)
            self._pedal(layer, corner, hub, near[2] + [0.0, 0.5 * self.wide], chance, 1.0)
            self._limb(layer, corner, near, chance, 1.0, hub, _LEG)
            self._stroke(layer, arm, corner, chance, 1.0)
            self._hand(layer, corner, arm[2], chance, 1.0)
        layer = _grained(layer, seed)
        picture.alpha_composite(layer)


def seat(rig: VehicleRig) -> Rider | None:
    """The stick rider seated on ``rig`` in its drawing's crayon, or ``None`` when the vehicle
    has no saddle, handlebar and pedal."""

    if any(rig.at.get(name) is None for name in JOINTS):
        return None
    picture = rig.skin.picture
    style = style_of(picture, "rider") or plain(picture, "rider")
    from sketch2life.infrastructure.story_video.layers.families.vehicle import rider_parts

    cut = rider_parts.parts()
    seated = Rider(rig, style) if cut is None else rider_parts.PartsRider(rig, style, cut)
    if seated.drawn_pedal is not None:
        _ring_only(rig, seated.pedal - rig.skin.margin, seated.ring)
    return seated
