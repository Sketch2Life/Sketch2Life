"""Bends the child's drawn parts about the places where they join (FEAT-099 P3).

Each moving part is its own layer, cut by its mask. A frame warps that layer: nothing moves at the
joint, so nothing opens there; a standing foot keeps its place exactly; knees bend, tails wave along
their length, wings fold towards the body and wheels turn. No pixel is repainted. A part that fails
its check stays still, and the drawing is then moved as a whole. Legs are checked on the poses
themselves: if a step would break a stroke off the drawing, a shorter one is tried.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from sketch2life.domain.layer_rig import SWING, Walk, facing_of
from sketch2life.infrastructure.story_video.layers.core.cutout import (
    Colour,
    binary,
    claim_strokes,
    clean_masks,
    components,
    fill_hidden,
    fill_with_torso_texture,
    filled_in,
    ink_of,
    pieces_of,
    round_of,
)
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask, part_boxes_from_masks

_MOVING: Final = {"legs": ("leg",), "wheels": ("wheel",), "swim": ("tail", "fin"),
                  "wings": ("wing",), "person": ("leg", "arm")}
BIRD_WALK: Final = "bird_walk"
WALKING_RIGS: Final = ("legs", BIRD_WALK)
_SMALLEST: Final = 0.0015  # a part holds at least this share of the drawn pixels
_LARGEST: Final = 0.6  # and at most this share of the subject
_GROW: Final = 3  # soft stroke edges go along with their part
_NEAR: Final = 4  # still ink this close to a part holds it
_SHADOW: Final = 6  # bare paper this close to a moved part goes with it
_GIVE: Final = 4.5  # how far (pixels) a holding place may move before the part counts as coming off
_THROUGH: Final = 0.08  # unclaimed ink this large (share of the part) running into it stops it
_GROUND_SLACK: Final = 0.12
_ROUND: Final = (0.7, 1.4)
_SLACK: Final = 0.04  # how far (share of the wheel) a hand-drawn tyre may leave its round
_OUTSIDE: Final = 0.05  # and the share of its pixels that may lie further out
_FOOT: Final = 0.9  # below this share of a leg everything moves with the foot
_LIFT: Final = 0.09  # how much a stepping leg shortens
_KNEE: Final = 0.10  # how far the knee comes forward at the top of a step (share of the leg)
_BIRD_ROCK: Final = math.radians(6)
_TAIL: Final = math.radians(14)
_FIN: Final = math.radians(10)
_WAVE_LAG: Final = 1.6  # radians the tip is behind the root
_TAIL_SECONDS: Final = 1.1
_LIE_FOLD: Final = math.radians(72)  # lying down, a leg is laid this far forward from its hip
_LIE_KNEE: Final = 0.45  # of the leg: over this much below the hip the fold comes on
_FLAP: Final = math.radians(15)
_FOLD: Final = 0.3
_WING_RISE: Final = 0.08  # how far a folding wing tip rises (share of its height)
_WING_SECONDS: Final = 0.7
WING_SECONDS: Final = _WING_SECONDS
_UPSTROKE: Final = 0.62  # share of a wing beat spent rising; the stroke down is quicker
_TIP_LAG: Final = 0.16  # share of a beat the wing tip is behind the shoulder
_TUCK_BACK: Final = 0.30  # a flying bird's feet trail this far behind (share of the leg)
_TUCK_UP: Final = 2.0  # and are drawn up this much (as a full step lift)
_DANGLE: Final = 0.08
TAIL_SECONDS: Final = _TAIL_SECONDS
_STEP_SECONDS: Final = 0.85  # one left and one right step of a person
_ARM_SWING: Final = 0.20  # radians an arm dips and lifts with the steps
_ARM_IDLE: Final = 0.035  # the arm that does not wave still breathes a little
_ARM_RAISE: Final = 1.2  # radians the waving arm is raised: the hand comes above the shoulder
_HAND_SHAKE: Final = 0.4  # radians the waving hand goes to either side
_HAIL_SECONDS: Final = 0.5
_LEG_CELL: Final = 4
_STEP: Final = 16  # the size of a warped cell
_ELSEWHERE: Final = (180, 90, 270, 45, 135, 225, 315)  # degrees
_REACH: Final = 0.05  # how far (share of the width) an outline is followed from a leg's mask
_TOUCHING: Final = 0.25  # legs sharing this much of the shorter one's height step together
_STRIDES: Final = (1.0, 0.6)  # the whole step, else a shorter one
_PIECE: Final = (30, 0.002)  # a broken-off piece holds these many pixels, or this share of the ink
# Ink left on the body where the legs were, against the ink cut away with them, above which the
# cut is not clean enough to bend.
_LEFT_BEHIND: Final = 0.03
_WHOLE_BOB: Final = 0.09  # of the shortest leg: how high the whole drawing rises with a step
_WHOLE_SWAY: Final = 1.8  # degrees it leans from one step to the other

Source = Callable[[float, float], tuple[float, float]]  # a frame position back to the drawing
Point = tuple[float, float]


@dataclass(frozen=True, slots=True)
class Bend:
    kind: str  # leg, wheel, tail, fin, wing
    image: Image.Image  # premultiplied, cropped from the drawing
    origin: tuple[int, int]
    pivot: Point
    length: float = 0.0  # legs: hip to foot; others: pivot to the furthest drawn pixel
    radii: tuple[float, float] = (0.0, 0.0)  # wheels
    folds: bool = False  # a wing held along an upright edge folds towards it
    height: float = 0.0
    foreground_wing: bool = False
    foot_share: float = _FOOT  # the part below this level moves with the sole


def _ease(value: float) -> float:
    value = min(max(value, 0.0), 1.0)
    return value * value * (3 - 2 * value)


# ----------------------------------------------------------------- the movements, backwards
def _leg(piece: Bend, across: float, lift: float, forward: float, rise: float = 0.0) -> Source:
    """The foot ``across`` pixels further, ``lift`` (0 to 1) off the ground, the knee leading."""

    # The cut can meet the torso below the estimated hip. Keep the upper collar
    # fixed and start the deformation smoothly below it.
    level = max(piece.pivot[1], piece.origin[1]) + min(6.0, 0.10 * piece.length)
    whole = max(1.0, piece.pivot[1] + piece.length * piece.foot_share - level)
    raised = _LIFT * lift * piece.length - rise
    knee = forward * _KNEE * lift * piece.length

    def source(x: float, y: float) -> tuple[float, float]:
        down = y
        for _ in range(4):
            share = min(max((down - level) / whole, 0.0), 1.0)
            down = y + raised * share * share
        share = min(max((down - level) / whole, 0.0), 1.0)
        started = _ease(share / 0.22)
        return x - started * (across * share + knee * math.sin(math.pi * share)), down

    return source


def _waddle_leg(piece: Bend, torso: Source, across: float, drop: float) -> Source:
    """Follow the torso at the collar and translate the whole sole with the step."""

    collar = piece.pivot[1] + min(3.0, .16 * piece.length)
    sole = piece.pivot[1] + .58 * piece.length

    def source(x: float, y: float) -> Point:
        top_x, top_y = torso(x, y)
        along = top_y - collar
        if along <= 0:
            return top_x, top_y
        foot_x, foot_y = x - across, y - drop
        remaining = sole - foot_y
        if remaining <= 0:
            return foot_x, foot_y
        share = _ease(along / (along + remaining))
        return top_x + share * (foot_x - top_x), top_y + share * (foot_y - top_y)

    return source


def _lowered(source: Source | None, down: float) -> Source:
    """``source`` for a piece that rides ``down`` pixels lower with the body."""

    def lowered(x: float, y: float) -> Point:
        return (x, y - down) if source is None else source(x, y - down)

    return lowered


def _tucked(piece: Bend, angle: float) -> Source:
    """The leg laid forward from its hip by ``angle`` (the sign says which way), bending in
    below the collar so that it stays joined to the body.
    """

    level = max(piece.pivot[1], piece.origin[1]) + min(6.0, 0.10 * piece.length)
    whole = max(1.0, _LIE_KNEE * (piece.pivot[1] + piece.length - level))
    px = piece.pivot[0]

    def source(x: float, y: float) -> Point:
        u, v = x - px, y - level
        turn = angle * _ease(math.hypot(u, v) / whole) if v > 0 else 0.0
        us, vs = u, v
        for _ in range(6):
            cos, sin = math.cos(turn), math.sin(turn)
            us, vs = u * cos - v * sin, u * sin + v * cos
            turn = angle * _ease(vs / whole)
        return px + us, level + vs

    return source


def _turn(piece: Bend, angle: float) -> Source:
    cos, sin = math.cos(angle), math.sin(angle)
    squash = piece.radii[1] / piece.radii[0] if piece.kind == "wheel" else 1.0
    px, py = piece.pivot

    def source(x: float, y: float) -> tuple[float, float]:
        u, v = x - px, y - py
        return px + cos * u + sin / squash * v, py - sin * squash * u + cos * v

    return source


def _swing(piece: Bend, degrees: float, phase: float, lag: float) -> Source:
    """Turned about the pivot, more the further out, the tip following the root."""

    px, py = piece.pivot
    reach = max(piece.length, 1.0)

    def source(x: float, y: float) -> tuple[float, float]:
        u, v = x - px, y - py
        share = min(math.hypot(u, v) / reach, 1.0)
        angle = degrees * _ease(share) * math.sin(phase - lag * share)
        cos, sin = math.cos(angle), math.sin(angle)
        return px + cos * u + sin * v, py - sin * u + cos * v

    return source


def _hail(piece: Bend, lift: float, shake: float, phase: float) -> Source:
    """An arm raised from the shoulder by ``lift``, its hand shaking by ``shake``."""

    px, py = piece.pivot
    reach = max(piece.length, 1.0)

    def source(x: float, y: float) -> tuple[float, float]:
        u, v = x - px, y - py
        share = min(math.hypot(u, v) / reach, 1.0)
        angle = lift * _ease(share / .3) + shake * _ease(share) * math.sin(phase - .8 * share)
        cos, sin = math.cos(angle), math.sin(angle)
        return px + cos * u + sin * v, py - sin * u + cos * v

    return source


def wing_beat(turns: float) -> float:
    """How far a wing is open (0 to 1) through one beat: a slow rise, then a quick stroke down."""

    part = turns % 1.0
    if part < _UPSTROKE:
        return _ease(part / _UPSTROKE)
    return 1 - _ease((part - _UPSTROKE) / (1 - _UPSTROKE))


def _flap(piece: Bend, sweep: float, turns: float) -> Source:
    """Opened about the shoulder by up to ``sweep``, the tip a little behind the shoulder."""

    px, py = piece.pivot
    reach = max(piece.length, 1.0)

    def source(x: float, y: float) -> tuple[float, float]:
        u, v = x - px, y - py
        share = min(math.hypot(u, v) / reach, 1.0)
        angle = sweep * wing_beat(turns - _TIP_LAG * share * share)
        cos, sin = math.cos(angle), math.sin(angle)
        return px + cos * u + sin * v, py - sin * u + cos * v

    return source


def _fold(piece: Bend, share: float) -> Source:
    """Narrowed towards the axis, the tip rising; ``share`` 0 is the drawing."""

    axis, span = piece.pivot[0], max(piece.length, 1.0)
    fold = _FOLD * share
    rise = _WING_RISE * share * piece.height

    def source(x: float, y: float) -> tuple[float, float]:
        away = abs(x - axis)
        if fold < 1e-6:
            before = away
        elif away >= (1 - fold) * span:
            before = away / (1 - fold)
        else:
            before = span / (2 * fold) * (1 - math.sqrt(1 - 4 * fold * away / span))
        out = min(before / span, 1.0)
        return axis + math.copysign(before, x - axis), y + rise * out * out

    return source


def _warp(canvas: Image.Image, piece: Bend, source: Source, pad: int) -> None:
    ox, oy = piece.origin
    left = max(-pad, ox - pad)
    top = max(-pad, oy - pad)
    right = min(canvas.width - pad, ox + piece.image.width + pad)
    bottom = min(canvas.height - pad, oy + piece.image.height + pad)
    if right <= left or bottom <= top:
        return
    step = _LEG_CELL if piece.kind == "leg" else _STEP
    columns = [*range(left, right, _STEP), right]
    rows = [*range(top, bottom, step), bottom]
    corners = {}
    for y in rows:
        for x in columns:
            sx, sy = source(x, y)
            corners[x, y] = (sx - ox, sy - oy)
    mesh = [
        (
            (x0 - left, y0 - top, x1 - left, y1 - top),
            (*corners[x0, y0], *corners[x0, y1], *corners[x1, y1], *corners[x1, y0]),
        )
        for y0, y1 in zip(rows, rows[1:], strict=False)
        for x0, x1 in zip(columns, columns[1:], strict=False)
    ]
    turned = piece.image.transform(
        (right - left, bottom - top), Image.Transform.MESH, mesh, Image.Resampling.BILINEAR
    )
    box = turned.getbbox()
    if box is not None:
        canvas.alpha_composite(turned.crop(box).convert("RGBA"),
                               (left + pad + box[0], top + pad + box[1]))


@dataclass(frozen=True)
class BendingRig:
    family: str
    size: tuple[int, int]  # the subject
    base: Image.Image  # what stays still, hidden places filled
    pieces: tuple[Bend, ...]  # from the back to the front
    facing: str | None
    pad: int
    front: Image.Image | None = None  # strokes that lie over a wheel and stay still
    gait: tuple[int, ...] = ()  # legs from left to right: whose steps each one takes
    stride: float = 1.0  # share of the full step
    held: bool = False  # its legs are not bent: the whole drawing moves (``_whole``)

    @property
    def leg_count(self) -> int:
        return sum(piece.kind == "leg" for piece in self.pieces)

    @property
    def leg_length(self) -> float:
        """What a walk is planned for: the shortest leg, less when its steps are shortened."""

        shortest = min((piece.length for piece in self.pieces if piece.kind == "leg"), default=0.0)
        return shortest * self.stride

    @property
    def short_legged_bird(self) -> bool:
        return self.family == BIRD_WALK and self.leg_length < .16 * self.size[1]

    @property
    def waddle_side_room(self) -> int:
        width, height = self.size
        return math.ceil(height * math.sin(_BIRD_ROCK) + width * (1 - math.cos(_BIRD_ROCK))) + 1

    def walking(
        self, walk: Walk | None, seconds: float, *, rise: float = 0.0,
        tail_seconds: float = 0.0, tail_amount: float = 0.0,
        bent: list[tuple[Bend, Source]] | None = None, centre_x: float = 0.0,
    ) -> Image.Image:
        if walk is not None and self.short_legged_bird:
            return self._waddling(walk, seconds, rise, centre_x, bent)
        if self.held and walk is not None:
            return self._whole(walk, seconds, rise, tail_seconds, tail_amount, bent)
        forward = -1.0 if self.facing == "left" else 1.0
        poses: list[Source | None] = []
        legs = sorted(
            (piece.pivot[0], index)
            for index, piece in enumerate(self.pieces) if piece.kind == "leg"
        )
        number = {
            index: self.gait[position] if self.gait else position
            for position, (_x, index) in enumerate(legs)
        }
        units = self._units(number)
        for index, piece in enumerate(self.pieces):
            if piece.kind == "tail" and tail_amount > 1e-4:
                phase = 2 * math.pi * tail_seconds / _TAIL_SECONDS
                poses.append(_swing(piece, _TAIL * tail_amount, phase, _WAVE_LAG))
            elif piece.kind == "leg" and walk is not None:
                piece = units.get(index, piece)
                offset, lift = walk.foot(number[index], seconds)
                # The fixed crossing clock can ask for more reach than the cut can bend.
                reach = math.tan(SWING) * piece.length * self.stride
                across = forward * min(max(offset - walk.body(seconds), -reach), reach)
                still = abs(across) < 1e-3 and lift == 0.0 and rise == 0.0
                lift_scale = 1.6 if self.family == BIRD_WALK else 1.0
                pose = None if still else _leg(
                    piece, across, lift * self.stride * lift_scale, forward, rise,
                )
                poses.append(pose)
            else:
                poses.append(None)
        return self._compose(poses, bent)

    def _whole(
        self, walk: Walk, seconds: float, rise: float, tail_seconds: float,
        tail_amount: float, bent: list[tuple[Bend, Source]] | None,
    ) -> Image.Image:
        """A step of a drawing whose legs are not bent: all of it rises with each step and
        leans to one side and then the other, about the middle of its soles.
        """

        still = self.walking(
            None, seconds, tail_seconds=tail_seconds, tail_amount=tail_amount, bent=bent,
        )
        lifts = [walk.foot(number, seconds)[1] for number in sorted(set(self.gait))[:2]]
        bob = _WHOLE_BOB * self.leg_length * max(lifts) + rise
        lean = _WHOLE_SWAY * (lifts[0] - lifts[-1])
        bounds = still.getbbox()
        if bounds is None or (bob < 1e-3 and abs(lean) < 1e-3):
            return still
        return still.convert("RGBa").rotate(
            lean, Image.Resampling.BICUBIC,
            center=((bounds[0] + bounds[2]) / 2, bounds[3]), translate=(0, -bob),
        ).convert("RGBA")

    def _units(self, number: dict[int, int]) -> dict[int, Bend]:
        """Legs that are drawn over each other and take the same steps bend as one leg: one
        hip, one length, so no gap opens between them as they step. Each keeps its own image.
        """

        units: dict[int, Bend] = {}
        legs = [(index, piece) for index, piece in enumerate(self.pieces) if piece.kind == "leg"]
        for index, piece in legs:
            group = [
                other for other_index, other in legs
                if number[other_index] == number[index]
                and other.origin[0] < piece.origin[0] + piece.image.width
                and piece.origin[0] < other.origin[0] + other.image.width
            ]
            if len(group) < 2:
                continue
            top = min(other.origin[1] for other in group)
            hip = min(other.pivot[1] for other in group)
            foot = max(other.pivot[1] + other.length for other in group)
            units[index] = replace(
                piece, origin=(piece.origin[0], top), pivot=(piece.pivot[0], hip),
                length=foot - hip,
            )
        return units

    def _waddling(
        self, walk: Walk, seconds: float, rise: float, centre_x: float,
        bent: list[tuple[Bend, Source]] | None,
    ) -> Image.Image:
        left, right = self.pieces
        feet = [walk.foot(index, seconds) for index in self.gait]
        travelled = walk.body(seconds)
        if not rise and all(offset == travelled and lift == 0 for offset, lift in feet):
            return self._compose((None, None), bent)
        forward = -1 if self.facing == "left" else 1
        angle = _BIRD_ROCK * (feet[0][1] - feet[1][1])
        px = (left.pivot[0] + right.pivot[0]) / 2
        py = (left.pivot[1] + right.pivot[1]) / 2
        cos, sin = math.cos(angle), math.sin(angle)

        def torso(x: float, y: float) -> Point:
            u, v = x - px, y - py
            return px + cos * u + sin * v, py - sin * u + cos * v

        pad = self.pad
        width, height = self.size
        legs = Image.new("RGBA", (width + 2 * pad, height + 2 * pad))
        origin = centre_x - legs.width / 2
        for piece, (offset, lift) in zip(self.pieces, feet, strict=True):
            # Round in scene coordinates so a stance always lands on the same raster column.
            across = forward * (offset - travelled)
            across = round(origin + across) - round(origin)
            drop = round(rise) - _LIFT * 1.6 * self.stride * piece.length * lift
            pose = _waddle_leg(piece, torso, across, drop)
            # The transparent border lets the sampler interpolate across the cut row.
            x, y = piece.origin
            bordered = replace(
                piece, image=ImageOps.expand(piece.image, border=1), origin=(x - 1, y - 1),
            )
            _warp(legs, bordered, pose, pad)
            if bent is not None:
                bent.append((piece, pose))

        start_x, start_y = torso(-pad, -pad)
        body = ImageOps.expand(self.base.convert("RGBa"), border=1).transform(
            legs.size, Image.Transform.AFFINE, (cos, sin, start_x + 1, -sin, cos, start_y + 1),
            Image.Resampling.BILINEAR,
        )
        # The two transparent edges at the collar are complementary samples of the original.
        return ImageChops.add(body, legs.convert("RGBa")).convert("RGBA")

    def wagging(
        self, seconds: float, amount: float, *, bent: list[tuple[Bend, Source]] | None = None,
    ) -> Image.Image:
        return self._roomy(amount).walking(
            None, 0.0, tail_seconds=seconds, tail_amount=amount, bent=bent,
        )

    def _roomy(self, amount: float) -> BendingRig:
        """This rig with room around it for a part that reaches further than a step does. The
        picture grows by the same margin on every side, so its middle stays where it was.
        """

        if amount <= 1.0:
            return self
        reach = max(max(piece.image.size) for piece in self.pieces)
        return replace(self, pad=max(self.pad, math.ceil(min(amount, 3.0) * 0.4 * reach)))

    def lying(
        self, amount: float, *, tail_seconds: float = 0.0, tail_amount: float = 0.0,
        bent: list[tuple[Bend, Source]] | None = None,
    ) -> Image.Image:
        """Lain down by ``amount`` (0 stands, 1 lies): every leg is laid forward along the ground
        from its hip and the body comes down onto them. Each leg keeps its whole length and
        stays joined at the hip; nothing is squashed or cut off at the ground.
        """

        legs = [piece for piece in self.pieces if piece.kind == "leg"]
        if amount <= 1e-3 or not legs or self.held:  # held legs are not folded either
            return self.wagging(tail_seconds, tail_amount, bent=bent)
        forward = -1.0 if self.facing == "left" else 1.0
        angle = _LIE_FOLD * min(amount, 1.0)

        def lowered(piece: Bend) -> float:
            level = max(piece.pivot[1], piece.origin[1]) + min(6.0, 0.10 * piece.length)
            foot = piece.pivot[1] + piece.length - level
            return foot * (1 - math.cos(angle)) - 0.5 * piece.image.width * math.sin(angle)

        down = max(0.0, min(lowered(piece) for piece in legs))
        poses: list[Source | None] = []
        for piece in self.pieces:
            if piece.kind == "leg":
                poses.append(_lowered(_tucked(piece, forward * angle), down))
            elif piece.kind == "tail" and tail_amount > 1e-4:
                phase = 2 * math.pi * tail_seconds / _TAIL_SECONDS
                poses.append(_lowered(_swing(piece, _TAIL * tail_amount, phase, _WAVE_LAG), down))
            else:
                poses.append(_lowered(None, down))
        longest = max(piece.length + max(piece.image.size) for piece in legs)
        roomy = replace(self, pad=max(self.pad, math.ceil(longest)))
        return roomy._compose(poses, bent, sprung=(-down, 0.0))

    def rolling(self, distance: float, *, lift: float = 0.0, pitch: float = 0.0) -> Image.Image:
        """Wheels turned by the way travelled: rolling, never slipping (positive: to the right).

        The body rides on its springs: ``lift`` pixels up and tipped by ``pitch`` (rise per pixel
        across), while the wheels stay on the road.
        """

        poses: list[Source | None] = []
        for piece in self.pieces:
            angle = distance / (sum(piece.radii) / 2)
            poses.append(_turn(piece, angle) if abs(angle) > 1e-6 else None)
        return self._compose(poses, sprung=(lift, pitch))

    def waving(
        self, seconds: float, amount: float, *, bent: list[tuple[Bend, Source]] | None = None,
    ) -> Image.Image:
        """Tail and fins beating, or wings flapping. ``amount`` 0 is the drawing as it is."""

        poses: list[Source | None] = []
        for index, piece in enumerate(self.pieces):
            if amount <= 1e-4:
                poses.append(None)
            elif piece.kind == "wing":
                turn = 2 * math.pi * seconds / _WING_SECONDS
                if piece.foreground_wing:
                    # A side-view wing opens above the back about its shoulder.
                    side = 1 if piece.pivot[0] > piece.origin[0] + piece.image.width / 2 else -1
                    sweep = side * math.radians(68) * amount
                    poses.append(_flap(piece, sweep, seconds / _WING_SECONDS))
                elif piece.folds:
                    poses.append(_fold(piece, amount * (0.5 - 0.5 * math.cos(turn))))
                else:
                    poses.append(_swing(piece, _FLAP * amount, turn, 0.0))
            elif piece.kind == "leg":
                # In the air the feet are drawn up and trail behind; they only dangle a little.
                phase = 2 * math.pi * seconds / (2 * _WING_SECONDS) + index * math.pi / 2
                forward = -1 if self.facing == "left" else 1
                dangle = 1 + _DANGLE * math.sin(phase)
                poses.append(_leg(
                    piece, -forward * _TUCK_BACK * piece.length * amount * dangle,
                    _TUCK_UP * amount, forward,
                ))
            else:
                turn = 2 * math.pi * seconds / _TAIL_SECONDS + index * math.pi / 3
                degrees = _TAIL if piece.kind == "tail" else _FIN
                poses.append(_swing(piece, degrees * amount, turn, _WAVE_LAG))
        return self._compose(poses, bent)

    def person_motion(
        self, seconds: float, step: float, wave: float,
        *, bent: list[tuple[Bend, Source]] | None = None,
    ) -> Image.Image:
        """Steps with the arms balancing them; a wave raises one hand and shakes it."""

        poses: list[Source | None] = []
        stride = 2 * math.pi * seconds / _STEP_SECONDS
        arms = [piece for piece in self.pieces if piece.kind != "leg"]
        hailing = max(arms, key=lambda piece: piece.pivot[0], default=None) if wave else None
        for piece in self.pieces:
            side = -1 if piece.pivot[0] < self.size[0] / 2 else 1
            if piece.kind == "leg":
                phase = side * math.sin(stride)
                poses.append(_leg(piece, .16 * piece.length * phase * step,
                                  max(0.0, phase) * step * 1.7, side) if step else None)
            elif piece is hailing:
                shake = 2 * math.pi * seconds / _HAIL_SECONDS
                poses.append(_hail(piece, -side * _ARM_RAISE * wave, _HAND_SHAKE * wave, shake))
            elif step or wave:
                # One hand dips as the other lifts, against the lean of the step.
                reach = _ARM_SWING * step if step else _ARM_IDLE * wave
                poses.append(_swing(piece, reach, stride, .45))
            else:
                poses.append(None)
        return self._compose(poses, bent)

    def _compose(
        self, poses: Sequence[Source | None], bent: list[tuple[Bend, Source]] | None = None,
        *, sprung: tuple[float, float] = (0.0, 0.0),
    ) -> Image.Image:
        width, height = self.size
        canvas = Image.new("RGBA", (width + 2 * self.pad, height + 2 * self.pad), (0, 0, 0, 0))
        lift, pitch = sprung
        riding = abs(lift) > 1e-3 or abs(pitch) > 1e-6

        def body(picture: Image.Image) -> None:
            if not riding:
                canvas.alpha_composite(picture, (self.pad, self.pad))
                return
            canvas.alpha_composite(picture.transform(
                canvas.size, Image.Transform.AFFINE,
                (1, 0, -self.pad, pitch, 1, lift - self.pad - pitch * (self.pad + width / 2)),
                Image.Resampling.BICUBIC,
            ))

        body(self.base)
        for piece, pose in zip(self.pieces, poses, strict=True):
            if pose is None:
                ox, oy = piece.origin
                canvas.alpha_composite(piece.image.convert("RGBA"), (ox + self.pad, oy + self.pad))
            else:
                _warp(canvas, piece, pose, self.pad)
                if bent is not None:
                    bent.append((piece, pose))
        if self.front is not None:
            body(self.front)
        return canvas


# ----------------------------------------------------------------- building
def _left_behind(base: Image.Image, legs: Sequence[Image.Image]) -> float:
    """The drawn pixels of ``base`` in the lower half of where ``legs`` were, against the
    pixels of the legs there. A cleanly cut leg leaves nothing behind.
    """

    boxes = [box for box in (mask.getbbox() for mask in legs) if box is not None]
    if not boxes:
        return 0.0
    top = max(box[1] + (box[3] - box[1]) // 2 for box in boxes)
    side = max(box[2] - box[0] for box in boxes) // 2
    zone = (
        min(box[0] for box in boxes) - side, top,
        max(box[2] for box in boxes) + side, max(box[3] for box in boxes),
    )
    left = _count(base.getchannel("A").crop(zone).point(lambda value: 255 if value > 64 else 0))
    return left / max(sum(_count(mask.crop(zone)) for mask in legs), 1)


def _count(mask: Image.Image) -> int:
    return mask.histogram()[255]


def _wider(mask: Image.Image, reach: int) -> Image.Image:
    box = mask.getbbox()
    if box is None:
        return mask
    window = (max(0, box[0] - reach), max(0, box[1] - reach),
              min(mask.width, box[2] + reach), min(mask.height, box[3] + reach))
    part = mask.crop(window)
    for _ in range(reach):
        part = part.filter(ImageFilter.MaxFilter(3))
    wide = Image.new("L", mask.size, 0)
    wide.paste(part, window[:2])
    return wide


def _leg_silhouettes(ink: Image.Image, found: Sequence[PartMask]) -> list[PartMask]:
    """Use the drawn outline where the legs form separate branches below the trunk."""
    width, height = ink.size
    masks = [binary(part.mask).resize(ink.size, Image.Resampling.NEAREST) for part in found]
    legs = sorted(
        ((box, index) for index, (part, mask) in enumerate(zip(found, masks, strict=True))
         if part.concept == "leg" and (box := mask.getbbox()) is not None),
        key=lambda leg: leg[0][0] + leg[0][2],
    )
    if len(legs) not in (2, 4):
        return list(found)

    solid = filled_in(ink)
    stop = min((box[1] + box[3]) // 2 for box, _ in legs)
    roots = [box[1] + (box[3] - box[1]) // 12 for box, _ in legs]
    # An eroded hint can start well down its limb. Begin near the lowest root
    # still above the shared foot region.
    start = max((root for root in roots if root <= stop), default=stop)
    for y in range(start, stop + 1, 2):
        branches = sorted(
            ((box, part) for part in pieces_of(solid.crop((0, y, width, height)), .15)
             if (box := part.getbbox()) is not None),
            key=lambda branch: branch[0][0],
        )
        if len(branches) != len(legs):
            continue
        assignments = list(zip(legs, branches, strict=True))
        if all(_matches_leg(box, bounds, y) for (box, _), (bounds, _) in assignments):
            break
    else:
        return list(found)

    for (_, index), ((left, top, right, bottom), branch) in assignments:
        widths = [
            row[2] - row[0] for level in range(top, bottom)
            if (row := branch.crop((left, level, right, level + 1)).getbbox()) is not None
        ]
        if not widths:
            continue
        usual = sorted(widths)[len(widths) // 2]
        taper = 3 * len(widths) // 4
        step = max(3, usual // 4)
        if max(widths) > 1.5 * usual or any(
            b - a > step or (row < taper and a - b > step)
            for row, (a, b) in enumerate(zip(widths, widths[1:], strict=False))
        ):
            continue  # a side branch joins the foot or enters from the body
        for other in masks:
            other.paste(0, (0, y), branch)
        masks[index].paste(255, (0, y, width, height), branch)
    return [PartMask(part.concept, mask, part.hidden)
            for part, mask in zip(found, masks, strict=True)]


def _matches_leg(
    box: tuple[int, int, int, int], branch: tuple[int, int, int, int], y: int,
) -> bool:
    left, top, right, bottom = branch
    x0, y0, x1, y1 = box
    return (
        top <= 1 and bottom - top >= (y1 - y0) / 2
        and abs(y + bottom - y1) <= max(y1 - y0, bottom - top) / 2
        and abs(left + right - x0 - x1) <= 1.5 * max(right - left, x1 - x0)
    )


def _ink_distances(
    pixels: set[tuple[int, int]], seeds: set[tuple[int, int]]
) -> dict[tuple[int, int], int]:
    """Eight-connected distances through the original ink, with no path over paper."""
    queue = deque(seeds)
    distances = dict.fromkeys(seeds, 0)
    while queue:
        x, y = queue.popleft()
        distance = distances[x, y] + 1
        for row in range(y - 1, y + 2):
            for column in range(x - 1, x + 2):
                point = column, row
                if point in pixels and point not in distances:
                    distances[point] = distance
                    queue.append(point)
    return distances


def _shared_leg_outline(
    fragment: Image.Image, leg: Image.Image, solid: Image.Image,
    leg_contact: Image.Image, body_contact: Image.Image,
) -> Image.Image | None:
    """Recover the leg side of a missed contour that runs from the torso back into a leg."""
    left, top, right, bottom = leg.getbbox()
    length = bottom - top
    midpoint = top + length / 2
    joint_end = top + max(4, length // 4)
    if body_contact.getbbox()[3] > joint_end or leg_contact.getbbox()[3] <= midpoint:
        return None

    # Follow the local side of the limb, allowing a short gap in its cut edge.
    # A contour that runs outside this band may be another object or a body line.
    reach = (right - left) // 2
    band = max(2, length // 16)
    x0, y0, x1, y1 = fragment.getbbox()
    if y0 < top or y1 > bottom:
        return None
    for y in range(y0, y1):
        row = fragment.crop((x0, y, x1, y + 1)).getbbox()
        if row is None:
            continue
        start, end = x0 + row[0], x0 + row[2]
        local = (left, max(top, y - band), right, min(bottom, y + band + 1))
        edge = leg.crop(local).getbbox()
        if edge is None or start < left + edge[0] - reach or end > left + edge[2] + reach:
            return None
        cross_section = leg.crop((left, y, right, y + 1)).getbbox()
        if cross_section is None:
            return None
        # The original silhouette must connect the outline to the leg in each row.
        # A mark that only touches near the foot has rows separated by paper.
        span_left = min(start, left + cross_section[2] - 1)
        span_right = max(end, left + cross_section[0] + 1)
        if solid.crop((span_left, y, span_right, y + 1)).getextrema()[0] == 0:
            return None

    def points(mask: Image.Image) -> set[tuple[int, int]]:
        area = mask.crop((x0, y0, x1, y1))
        return {
            (i % area.width + x0, i // area.width + y0)
            for i, value in enumerate(area.tobytes()) if value
        }

    pixels = points(fragment)
    distal = {point for point in pixels if point[1] >= joint_end}
    from_leg = _ink_distances(distal, points(leg_contact) & distal)
    from_body = _ink_distances(pixels, points(body_contact))
    recovered = Image.new("L", fragment.size)
    for point, distance in from_leg.items():
        if distance < from_body[point]:
            recovered.putpixel(point, 255)
    return recovered


def _points(mask: Image.Image, most: int = 400) -> list[Point]:
    box = mask.getbbox()
    if box is None:
        return []
    cut = mask.crop(box)
    found = [
        (box[0] + index % cut.width, box[1] + index // cut.width)
        for index, value in enumerate(cut.tobytes()) if value
    ]
    return found[:: max(1, len(found) // most)]


def _middle(points: Sequence[Point]) -> Point:
    return (sum(x for x, _y in points) / len(points), sum(y for _x, y in points) / len(points))


def _from_around(
    cut: Image.Image, seen: Image.Image, hidden: Image.Image, centre: Point
) -> Image.Image:
    """``cut`` with its hidden pixels taken from the same distance to the middle, further round."""

    result, waiting = cut.copy(), hidden
    for degrees in _ELSEWHERE:
        if waiting.getbbox() is None:
            return result
        turn = {"center": centre, "resample": Image.Resampling.NEAREST}
        there = ImageChops.darker(waiting, seen.rotate(degrees, **turn))
        result.paste(cut.rotate(degrees, **turn), (0, 0), there)
        waiting = ImageChops.subtract(waiting, there)
    return fill_hidden(result, waiting)


def _wheel_disc(size: tuple[int, int], middle: Point, radius: float) -> Image.Image:
    disc = Image.new("L", size, 0)
    ImageDraw.Draw(disc).ellipse(
        (middle[0] - radius, middle[1] - radius, middle[0] + radius, middle[1] + radius), fill=255
    )
    return disc


def _shaped(
    subject: Image.Image,
    kind: str,
    mask: Image.Image,
    contact: Image.Image,
    centre: Point,
    hidden: Image.Image | None = None,
    paper: Colour | None = None,
) -> Bend:
    """The layer of one part and where it turns."""

    left, top, right, bottom = mask.getbbox()
    cut = subject.copy()
    if kind == "wheel":
        # A scribbled tyre is neither round nor whole. What turns is the round inside it, filled
        # from the wheel's own strokes, so that no turn opens a hole or bends its outline; the
        # ends of a wide scribble stay where they are drawn.
        radius = min(right - left, bottom - top) / 2
        middle = ((left + right - 1) / 2, bottom - radius - 0.5)  # it stands on the road
        disc = _wheel_disc(subject.size, middle, radius)
        # The paper between its strokes and its hub are the wheel's too, also where the cut-out
        # let the paper inside it go.
        seen = ImageChops.darker(filled_in(mask), disc)
        if paper is not None:
            bare = ImageChops.darker(seen, subject.getchannel("A").point([255] * 129 + [0] * 127))
            subject = subject.copy()
            subject.paste((*paper, 255), (0, 0), bare)
            cut = subject.copy()
        seen = ImageChops.darker(seen, subject.getchannel("A").point([0] * 128 + [255] * 128))
        if hidden is not None:
            seen = ImageChops.subtract(seen, hidden)
        cut.putalpha(ImageChops.darker(subject.getchannel("A"), seen))
        cut = _from_around(cut, seen, ImageChops.subtract(disc, seen), middle)
        cut.putalpha(ImageChops.darker(cut.getchannel("A"), disc))
        left, top, right, bottom = disc.getbbox() or (left, top, right, bottom)
    elif hidden is None or hidden.getbbox() is None:
        cut.putalpha(ImageChops.darker(subject.getchannel("A"), mask))
    else:  # what a stroke hides of a wheel looks like the rest of it, a turn further round
        seen = ImageChops.subtract(mask, hidden)
        cut.putalpha(ImageChops.darker(subject.getchannel("A"), seen))
        cut = _from_around(cut, seen, hidden, round_of(mask)[0])
    image = cut.crop((left, top, right, bottom)).convert("RGBa")
    held = _points(contact)
    values: dict = {"height": float(bottom - top)}
    if kind == "wheel":
        pivot = middle
        values["radii"] = (radius, radius)
    elif kind == "leg":
        band = mask.crop((left, top, right, top + max(3, (bottom - top) * 15 // 100))).getbbox()
        across = left + (band[0] + band[2]) / 2 if band else (left + right) / 2
        level = _middle(held)[1] if held else float(top)
        pivot = (across, level)
        values["length"] = max(1.0, bottom - level)
    else:
        if held:
            pivot = _middle(held)
        else:
            pivot = (min(max(centre[0], left), right), min(max(centre[1], top), bottom))
        drawn = _points(mask)
        if kind == "wing" and held:
            wide = max(x for x, _y in held) - min(x for x, _y in held)
            high = max(y for _x, y in held) - min(y for _x, y in held)
            values["folds"] = high > 1.2 * wide
        if values.get("folds"):
            values["length"] = max(abs(x - pivot[0]) for x, _y in drawn)
        else:
            values["length"] = max(math.dist(pivot, point) for point in drawn)
    return Bend(kind, image, (left, top), pivot, **values)


def _furthest(
    piece: Bend, forward: float, stride: float = 1.0, *, walking_bird: bool = False,
) -> list[Source]:
    """The poses furthest from the drawing that a part is ever put in."""

    if piece.kind == "leg":
        reach = math.tan(SWING) * piece.length * stride
        lift_scale = 1.6 if walking_bird else 1.0
        rise = 0.05 * piece.length if walking_bird else 0.0
        return [
            _leg(piece, side * reach, lift * stride * lift_scale, forward, bob)
            for side in (-1, 1) for lift in (0.0, 1.0)
            for bob in ((0.0, rise) if walking_bird else (0.0,))
        ]
    if piece.kind == "wing" and piece.folds:
        return [_fold(piece, 1.0)]
    degrees = {"wing": _FLAP, "tail": _TAIL, "fin": _FIN, "arm": .40}[piece.kind]
    return [_swing(piece, side * degrees, math.pi / 2, 0.0) for side in (-1, 1)]


def _comes_off(piece: Bend, contact: Image.Image, forward: float) -> bool:
    held = _points(contact, 200)
    if not held:
        return False
    for source in _furthest(piece, forward):
        moved = sorted(math.dist(point, source(*point)) for point in held)
        if moved[int(0.95 * (len(moved) - 1))] > _GIVE:
            return True
    return False


def _gait(masks: Sequence[Image.Image]) -> tuple[int, ...]:
    """Whose steps each leg takes, for legs given from left to right: a near and a far leg that
    touch move together, or they would come apart where they cross.
    """

    bounds = [mask.getbbox() or (0, 0, 0, 0) for mask in masks]
    groups = [[0]]
    for index in range(1, len(masks)):
        one, other = masks[index - 1], masks[index]
        shorter = min(bounds[index - 1][3] - bounds[index - 1][1],
                      bounds[index][3] - bounds[index][1])
        if _count(ImageChops.darker(_wider(one, 2), other)) >= _TOUCHING * shorter:
            groups[-1].append(index)
        else:
            groups.append([index])
    if len(groups) == 4:
        feet = [box[3] for box in bounds]
        front_order, rear_order = feet[0] - feet[1], feet[2] - feet[3]
        if abs(front_order) >= 2 and abs(rear_order) >= 2 and front_order * rear_order > 0:
            return (0, 1, 3, 2)
    # A touching group steps as a unit, opposite the next group.
    if len(groups) != len(masks):
        return tuple(index % 2 for index, group in enumerate(groups) for _leg_of in group)
    return tuple(range(len(masks)))


def _loose(picture: Image.Image, paper: Colour, least: int) -> int:
    """How many separate drawn things a frame shows."""

    flat = Image.new("RGBA", picture.size, (*paper, 255))
    flat.alpha_composite(picture)
    ink = ink_of(flat.convert("RGB"), paper).filter(ImageFilter.MaxFilter(3))
    return sum(piece.area >= least for piece in components(ink))


def _breaks(rig: BendingRig, subject: Image.Image, paper: Colour) -> bool:
    """Does a step, as far as it goes, leave a piece of the drawing on its own?"""

    walking_bird = rig.family == BIRD_WALK
    least = 1 if walking_bird else max(_PIECE[0], round(_PIECE[1] * _count(ink_of(subject, paper))))
    rest = _loose(rig.walking(None, 0.0), paper, least)
    forward = -1.0 if rig.facing == "left" else 1.0
    legs = [
        index for _x, index in sorted(
            (piece.pivot[0], index)
            for index, piece in enumerate(rig.pieces) if piece.kind == "leg"
        )
    ]
    together: dict[int, list[int]] = {}
    for position, index in enumerate(legs):
        together.setdefault(rig.gait[position], []).append(index)
    for group in together.values():
        furthest = {
            index: _furthest(rig.pieces[index], forward, rig.stride, walking_bird=walking_bird)
            for index in group
        }
        for choice in range(len(next(iter(furthest.values())))):
            poses = [
                furthest[index][choice] if index in furthest else None
                for index in range(len(rig.pieces))
            ]
            if _loose(rig._compose(poses), paper, least) > rest:
                return True
    for index, piece in enumerate(rig.pieces):
        if piece.kind != "tail":
            continue
        for pose in _furthest(piece, forward):
            poses = [pose if i == index else None for i in range(len(rig.pieces))]
            if _loose(rig._compose(poses), paper, least) > rest:
                return True
    return False


def _round_and_alone(mask: Image.Image) -> str | None:
    """A wheel is as wide as it is high, and what turns with it stays inside its round."""

    left, top, right, bottom = mask.getbbox()
    width, height = right - left, bottom - top
    if min(width, height) < 12 or not _ROUND[0] <= width / height <= _ROUND[1]:
        return "WHEEL_NOT_ROUND"
    around = Image.new("L", mask.size, 0)
    slack = _SLACK * (width + height) / 2
    ImageDraw.Draw(around).ellipse(
        (left - slack, top - slack, right - 1 + slack, bottom - 1 + slack), fill=255
    )
    if _count(ImageChops.subtract(mask, around)) > _OUTSIDE * _count(mask):
        return "WHEEL_HOLDS_OTHER_LINES"
    return None


def _bird_leg_masks(subject: Image.Image, found: Sequence[PartMask]) -> list[Image.Image]:
    """Cut both complete legs along a row that leaves independent, attached branches."""

    hints = [binary(part.mask).resize(subject.size, Image.Resampling.NEAREST)
             for part in found if part.concept == "leg"]
    if len(hints) != 2 or any(hint.getbbox() is None for hint in hints):
        return []
    width, height = subject.size
    alpha = subject.getchannel("A")
    # Keep meaningful soft ink in the topology check. Lanczos can leave isolated
    # almost-transparent pixels around otherwise separate strokes.
    solid = alpha.point([0] * 32 + [255] * 224)
    hints.sort(key=lambda hint: hint.getbbox()[0])
    boxes = [hint.getbbox() for hint in hints]
    start = max(1, min(box[1] for box in boxes))
    stop = min(box[1] + (box[3] - box[1]) // 2 for box in boxes)
    for y in range(start, stop + 1):
        lower = (0, y, width, height)
        branches = sorted(pieces_of(solid.crop(lower), 0.0), key=lambda mask: mask.getbbox()[0])
        if len(branches) != 2:
            continue
        collar = solid.crop((0, y - 1, width, y))
        left_edge, right_edge = (branch.getbbox() for branch in branches)
        if left_edge[2] >= right_edge[0] or not all(
            _matches_leg(hint, branch.getbbox(), y)
            and ImageChops.darker(collar, branch.crop((0, 0, width, 1))).getbbox()
            for hint, branch in zip(boxes, branches, strict=True)
        ):
            continue
        if any(_count(ImageChops.darker(branch, hint.crop(lower))) < .2 * _count(branch)
               for hint, branch in zip(hints, branches, strict=True)):
            continue
        # Assign the remaining faint fringe along the clear space between the legs.
        split = (left_edge[2] + right_edge[0]) // 2
        masks = []
        for left, right in ((0, split), (split, width)):
            mask = Image.new("L", subject.size)
            edge = alpha.crop((left, y, right, height)).point([0] + [255] * 255)
            mask.paste(edge, (left, y))
            masks.append(mask)
        return masks
    return []


def _build_bird_walk(
    subject: Image.Image, found: Sequence[PartMask], paper: Colour, facing: str | None,
) -> tuple[BendingRig | None, str]:
    if facing not in ("left", "right"):
        return None, "NO_FACING"
    masks = _bird_leg_masks(subject, found)
    if not masks:
        return None, "UNSAFE_BIRD_LEGS"
    bounds = [mask.getbbox() for mask in masks]
    feet = [box[3] for box in bounds]
    height = min(box[3] - box[1] for box in bounds)
    if height < 5 or max(feet) - min(feet) > max(2, height * .15):
        return None, "LEG_OFF_GROUND"
    base = subject.copy()
    removed = ImageChops.lighter(*masks)
    base.putalpha(ImageChops.subtract(subject.getchannel("A"), removed))
    empty = Image.new("L", subject.size)
    legs = tuple(
        replace(_shaped(subject, "leg", mask, empty, (0.0, 0.0)), foot_share=.70)
        for mask in masks
    )
    pad = max(8, math.ceil(.35 * max(max(leg.image.size) for leg in legs)))
    rig = BendingRig(BIRD_WALK, subject.size, base, legs, facing, pad, gait=(0, 1))
    for stride in _STRIDES:
        stepping = replace(rig, stride=stride)
        if not _breaks(stepping, subject, paper):
            if stepping.short_legged_bird:
                # Allow for the tilted body and the bilinear fringe inside the padded layer.
                sweep = math.sin(_BIRD_ROCK) + (1 - math.cos(_BIRD_ROCK))
                room = math.ceil(max(subject.size) * sweep) + 2
                return replace(stepping, pad=max(pad, room)), "ok"
            return stepping, "ok"
    return None, "PART_BREAKS"


def build_bending_rig(
    subject: Image.Image,
    family: str | None,
    found: Sequence[PartMask],
    paper: Colour,
    facing: str | None = None,
    *,
    bird: bool = False,
) -> tuple[BendingRig | None, str]:
    """``(rig, "ok")``, or ``(None, why the parts stay still)``.

    ``subject`` is the RGBA layer at the size it is drawn; ``found`` are masks over that layer
    (any size of the same shape). ``facing`` is what a model said; without it the head decides.
    Legs move all together or not at all, because one still leg would be dragged along the ground;
    so do wings, because one wing flapping alone looks broken.
    """

    if family == BIRD_WALK:
        return _build_bird_walk(subject.convert("RGBA"), found, paper, facing)
    if family not in _MOVING:
        return None, "NO_FAMILY"
    subject = subject.convert("RGBA")
    ink = ink_of(subject, paper)
    if family == "legs":
        found = _leg_silhouettes(ink, found)
        found = claim_strokes(subject, found, paper, max(4, round(_REACH * subject.width)))
    elif family == "person":
        found = claim_strokes(subject, found, paper, 2)
    cleaned = clean_masks(subject, found, paper)
    concepts = ("wing", "leg") if bird and family == "wings" else _MOVING[family]
    moving = [part for part in cleaned if part.concept in concepts]
    if not moving:
        return None, "NO_PARTS"
    if family == "person":
        facing = "front"
    elif facing == "front":
        facing = None
    elif facing not in ("left", "right"):
        facing = facing_of(part_boxes_from_masks(cleaned, (0, 0, *subject.size), grow=0))
    if family == "legs":
        if facing is None:
            return None, "NO_FACING"
        if len(moving) not in (2, 4):
            return None, "LEG_COUNT"
        feet = [part.mask.getbbox()[3] for part in moving]
        if min(feet) < max(feet) - _GROUND_SLACK * subject.height:
            return None, "LEG_OFF_GROUND"
    solid = subject.getchannel("A").point([0] * 128 + [255] * 128)
    any_there = subject.getchannel("A").point([0] + [255] * 255)  # also the faintest edge
    interior = solid.filter(ImageFilter.MinFilter(13)) if bird else None
    if interior is not None:
        # A slightly shifted segmentation can leave a doubled black wing outline at rest.
        red, green, blue = subject.convert("RGB").split()
        dark = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(
            [255] * 110 + [0] * 146
        )
        for index, part in enumerate(moving):
            if part.concept != "wing":
                continue
            overlap = ImageChops.darker(part.mask, interior)
            if _count(overlap) <= .85 * _count(part.mask):
                continue
            nearby = _wider(part.mask, max(3, round(subject.width * .02)))
            outline = ImageChops.darker(ImageChops.darker(dark, nearby), interior)
            moving[index] = PartMask(
                part.concept, ImageChops.lighter(part.mask, _wider(outline, 1)), part.hidden
            )
    claimed = Image.new("L", subject.size, 0)
    for part in (*cleaned, *moving):
        claimed = ImageChops.lighter(claimed, part.mask)
    protected = None
    if family == "legs":
        protected = Image.new("L", subject.size)
        # Bounded stroke growth can leave the far edge of a leg in the base.
        neighbours = [_wider(ImageChops.darker(part.mask, ink), 1) for part in cleaned]
        leg_indices = {id(part): index for index, part in enumerate(moving)}
        for fragment in pieces_of(ImageChops.subtract(ink, claimed), 0.0):
            touching = [
                (index, contact)
                for index, near in enumerate(neighbours)
                if (contact := ImageChops.darker(fragment, near)).getbbox() is not None
            ]
            legs_touched = [(i, contact) for i, contact in touching if cleaned[i].concept == "leg"]
            if legs_touched and len(touching) > 1:
                # The paper-fringe pass must leave disputed original ink alone.
                protected = ImageChops.lighter(protected, fragment)
            if len(legs_touched) != 1:
                continue
            index, leg_contact = legs_touched[0]
            owner = cleaned[index]
            match = leg_indices.get(id(owner))
            if match is None:
                continue
            if len(touching) == 1:
                bounds = owner.mask.getbbox()
                if (fragment.getbbox()[1] < (bounds[1] + bounds[3]) / 2
                        or _count(fragment) > 0.15 * _count(owner.mask)):
                    continue
                recovered = fragment
            else:
                body_contacts = [contact for i, contact in touching if cleaned[i].concept == "body"]
                if len(touching) != 2 or not body_contacts:
                    continue
                recovered = _shared_leg_outline(
                    fragment, owner.mask, solid, leg_contact, body_contacts[0]
                )
                if recovered is None:
                    continue
            moving[match] = PartMask("leg", ImageChops.lighter(moving[match].mask, recovered))
            claimed = ImageChops.lighter(claimed, recovered)
    if family != "wheels":
        for index, part in enumerate(moving):
            # the soft edge of the strokes and the rim of paper around them travel with the part
            fringe = ImageChops.darker(_wider(part.mask, _GROW), any_there)
            fringe = ImageChops.subtract(fringe, claimed)
            if protected is not None:
                fringe = ImageChops.subtract(fringe, protected)
            claimed = ImageChops.lighter(claimed, fringe)
            moving[index] = PartMask(part.concept, ImageChops.lighter(part.mask, fringe))
    every = Image.new("L", subject.size, 0)
    for part in moving:
        every = ImageChops.lighter(every, part.mask)
    still = ImageChops.subtract(ink, every)
    # What no part claims, piece by piece: a stroke that runs into a moving part would be torn.
    loose = pieces_of(ImageChops.subtract(ink, claimed), 0.0)
    body = Image.new("L", subject.size, 0)
    for part in cleaned:
        if part.concept == "body":
            body = ImageChops.lighter(body, part.mask)
    box = body.getbbox() or (0, 0, *subject.size)
    centre = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
    forward = -1.0 if facing == "left" else 1.0
    drawn = _count(ink)
    pieces: list[Bend] = []
    legs: list[tuple[float, Image.Image]] = []  # where each leg turns, and its mask
    removed = Image.new("L", subject.size, 0)
    failures: list[str] = []
    for part in moving:
        mask = part.mask
        required = family != "wings" or part.concept == "wing"
        if _count(mask) < max(20, _SMALLEST * drawn):
            if required:
                failures.append("PART_TOO_SMALL")
            continue
        if _count(mask) > _LARGEST * _count(solid):
            if required:
                failures.append("PART_TOO_BIG")
            continue
        contact = ImageChops.darker(_wider(mask, _NEAR), still)
        # A leg, and a person's arm, is held at its upper end only (hip, shoulder): a sleeve drawn
        # along the body would otherwise count as coming off when the arm swings.
        if part.concept == "leg" or (family == "person" and part.concept == "arm"):
            left, top, right, bottom = mask.getbbox()
            upper = Image.new("L", subject.size, 0)
            upper.paste(255, (0, 0, subject.width, top + max(4, (bottom - top) // 4)))
            contact = ImageChops.darker(contact, upper)
        if part.concept == "wheel":
            failed = _round_and_alone(mask)
        elif part.concept == "leg" or (family == "person" and part.concept == "arm"):
            failed = None  # thin attached limbs meet the main drawing at their joints
        else:
            edge = _wider(mask, 2)
            least = _THROUGH * _count(mask)
            torn = any(
                _count(other) >= least and ImageChops.darker(other, edge).getbbox() is not None
                for other in loose
            )
            failed = "PART_CUT_THROUGH" if torn else None
        if failed:
            if required:
                failures.append(failed)
            continue
        # A wing drawn over the trunk is attached near the shoulder only.
        foreground_wing = (
            part.concept == "wing" and interior is not None
            and _count(ImageChops.darker(mask, interior)) > .85 * _count(mask)
        )
        piece = _shaped(subject, part.concept, mask, contact, centre, part.hidden, paper)
        if foreground_wing and (bounds := mask.getbbox()) is not None:
            left, top, right, bottom = bounds
            inset = .18 if facing == "left" else .82
            root = round(left + (right - left) * inset)
            collar = mask.crop((root, top, root + 1, bottom)).getbbox()
            if collar:
                level = top + (collar[1] + collar[3]) / 2
                piece = replace(piece, pivot=(root, level), foreground_wing=True)
        if (
            part.concept not in ("wheel", "leg") and not piece.foreground_wing
            and _comes_off(piece, contact, forward)
        ):
            if required:
                failures.append("PART_COMES_OFF")
            continue
        if part.concept == "leg":
            legs.append((piece.pivot[0], mask))
        pieces.append(piece)
        if part.concept == "wheel":  # only the round inside the tyre leaves the body
            mask = ImageChops.darker(
                any_there, _wheel_disc(subject.size, piece.pivot, piece.radii[0])
            )
        removed = ImageChops.lighter(removed, mask)
    if not pieces or (family in ("legs", "wings") and failures):
        return None, failures[0] if failures else "NO_PARTS"
    if family == "legs":
        for part in cleaned:
            if part.concept != "tail":
                continue
            others = ImageChops.subtract(still, part.mask)
            contact = ImageChops.darker(_wider(part.mask, _NEAR), others)
            if contact.getbbox() is None:
                continue
            tail = _shaped(subject, "tail", part.mask, contact, centre)
            if not _comes_off(tail, contact, forward):
                pieces.append(tail)
                removed = ImageChops.lighter(removed, part.mask)
    gone = removed
    if family != "wheels":
        # Paper left around a part's old place would show as its shadow on a background.
        kept = ImageChops.subtract(ink, removed)
        kept = ImageChops.lighter(_wider(kept, _NEAR // 2), filled_in(body))
        bare = ImageChops.subtract(any_there, kept)
        shadow = ImageChops.darker(_wider(removed, _SHADOW), bare)
        gone = ImageChops.lighter(removed, shadow)
    base = subject.copy()
    base.putalpha(ImageChops.subtract(subject.getchannel("A"), gone))
    # Behind a moved part the body goes on; a wheel leaves the paper inside it.
    behind = removed if family == "wheels" else ImageChops.darker(removed, filled_in(body))
    wing_hole = Image.new("L", subject.size)
    if interior is not None:
        for piece in pieces:
            if piece.kind != "wing":
                continue
            # Restore torso color under the wing, using the full opaque footprint
            # for a foreground wing that can swing clear of its original position.
            wing = Image.new("L", subject.size)
            wing.paste(piece.image.getchannel("a"), piece.origin)
            silhouette = solid if piece.foreground_wing else interior
            wing_hole = ImageChops.lighter(wing_hole, ImageChops.darker(binary(wing), silhouette))
    if interior is not None and wing_hole.getbbox() is not None:
        # Sample the actual body, even when the part reader has missed or overclaimed it.
        torso = ImageChops.darker(interior, binary(base.getchannel("A")))
        body_torso = ImageChops.darker(torso, body)
        if _count(body_torso) > .50 * _count(torso):
            torso = body_torso
        base = fill_with_torso_texture(base, wing_hole, torso)
        behind = ImageChops.subtract(behind, wing_hole)
    base = fill_hidden(base, behind)
    front = None
    if family == "wheels":
        over = _strokes_over(ink, moving, pieces)
        if over.getbbox() is not None:
            front = subject.copy()
            front.putalpha(ImageChops.darker(subject.getchannel("A"), over))
    reach = max(max(piece.image.size) for piece in pieces)
    margin = .85 if any(piece.foreground_wing for piece in pieces) else .35
    pad = max(8, math.ceil(margin * reach))
    rig = BendingRig(family, subject.size, base, tuple(pieces), facing, pad, front)
    if family != "legs":
        return rig, "ok"
    gait = _gait([mask for _x, mask in sorted(legs, key=lambda leg: leg[0])])
    if _left_behind(base, [mask for _x, mask in legs]) > _LEFT_BEHIND:
        # The cut left strands of the legs on the body: bent, the legs would come apart from
        # them. The drawing then moves as one piece (``BendingRig._whole``).
        return replace(rig, gait=gait, held=True), "ok"
    for stride in _STRIDES:
        stepping = replace(rig, gait=gait, stride=stride)
        if not _breaks(stepping, subject, paper):
            return stepping, "ok"
    return None, "PART_BREAKS"


def _strokes_over(
    ink: Image.Image, moving: Sequence[PartMask], pieces: Sequence[Bend]
) -> Image.Image:
    """Ink within a turning wheel that is not the wheel's own, soft stroke edges excepted."""

    own = Image.new("L", ink.size, 0)
    hidden = Image.new("L", ink.size, 0)
    for part in moving:
        seen = part.mask if part.hidden is None else ImageChops.subtract(part.mask, part.hidden)
        own = ImageChops.lighter(own, seen)
        if part.hidden is not None:
            hidden = ImageChops.lighter(hidden, part.hidden)
    discs = Image.new("L", ink.size, 0)
    for piece in pieces:
        (x, y), (a, b) = piece.pivot, piece.radii
        ImageDraw.Draw(discs).ellipse((x - a, y - b, x + a, y + b), fill=255)
    beside = ImageChops.subtract(ImageChops.darker(ink, discs), _wider(own, _GROW - 1))
    return ImageChops.lighter(beside, ImageChops.darker(hidden, ink))


__all__ = ["Bend", "BendingRig", "build_bending_rig"]
