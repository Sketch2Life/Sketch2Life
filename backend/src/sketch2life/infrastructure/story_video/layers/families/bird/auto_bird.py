"""A ground fowl (the chicken) posed from a skeleton read off its own silhouette (``auto_rig``),
the whole drawing deformed softly about the bones: every pixel follows the bones near it by smooth
weights (blurred ownership, the same idea as the fish), so no piece of the picture is cut out and
no seam shows. A chicken cannot fly: both feet are always on the ground. The legs are solved by
two-bone inverse kinematics onto the ground, so a standing foot goes back under the hip exactly as
fast as the ground goes by (no sliding) and the body dips only as far as the legs need; a swinging
foot is lifted. The head, neck, wing and tail move on their own bones; the head (comb, eye, beak) is
rigid.

All motion is worked out here from the distance walked and from what the words tell (``told``:
``peck`` and every ``strike`` of it, ``scratch``, ``look_down``, ``look_up``, ``call`` (a crow),
``flap``, ``wag``, ``listen``), never from a drawn motion sheet.

Same surface as the other automatic rigs: ``told``, ``skin.margin`` and
``frame(seconds, distance, calm)``.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Any, Final

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from sketch2life.infrastructure.story_video.layers.families.bird import wing_sprite
from sketch2life.infrastructure.story_video.layers.families.bird.auto_rig import (
    blur,
    facing_of,
    fit_bird,
)

_LOG = logging.getLogger(__name__)
_ROOM: Final = 0.3  # margin around the picture, of its height (and 0.2 of its width, at most)
_DUTY: Final = 0.62  # the share of a step cycle a foot stands on the ground
_REACH: Final = 0.21  # half a stride, of the leg's length
_STEP_UP: Final = 0.11  # how high a swinging foot is lifted, of its leg's length
_SLACK: Final = 0.985  # a leg is never stretched past this share of its length
_FULL_SPEED: Final = 0.015  # picture widths per second at which the gait is full
_CADENCE: Final = 2.6  # steps of one foot a second at the most: going faster, it strides longer
_LONGEST: Final = 2.2  # ... up to this many times its walking stride (it runs)
_PHASES: Final = (0.0, 0.5)  # front leg, back leg
_BLEND: Final = 0.024  # width of the soft join between two bones, of the bird's height
_PECK_HZ: Final = 2.0
# A peck at its lowest may be any of these: radians the body tips forward over its feet, radians
# the neck bends, and the share of its legs it sinks by. Each bird takes the one that brings its
# beak to the ground well before its feet, tipping its body no more than that is worth.
_PECKS: Final = tuple(
    (0.2 + 0.05 * i, 0.5 + 0.17 * j, 0.09 * k)
    for k in range(3) for i in range(9) for j in range(11))
_TIP_COST: Final = 0.2  # a radian more of tipping is worth this much more reach, of its height
_PECK_NEAR: Final = 0.05  # the beak is at the ground this near it, of the bird's height
_PECK_HELD: Final = 0.55  # between two pecks the head stays this far down
_BEAK_DOWN: Final = 1.6  # radians the head turns in all, at most: the beak points down, not back
_LOOK_DOWN: Final = 0.5  # looking down, it bows this share of a peck
_SCRATCH_SECONDS: Final = 0.46  # one kick of a foot through the soil
_KICKS: Final = 3  # with one foot, then with the other
_KICK_AHEAD: Final = 0.34  # of the leg's length: the foot is set down this far before its place ...
_KICK_BEHIND: Final = 0.42  # ... and drawn back this far behind it
_KICK_UP: Final = 0.32  # of the leg's length: how high it is lifted on its way forward again
_SCRATCH_BOW: Final = 0.45  # it looks down at its feet meanwhile: this share of a peck
_FLAP_HZ: Final = 4.0
_FLAP_HOLD: Final = 1.6  # seconds a told flap goes on beating
_FLAP_TURN: Final = 1.15  # radians the wing lifts at its widest flap
_FLAP_SPREAD: Final = 1.1  # how much longer the wing is when spread
_WING_LIFT: Final = math.radians(8)  # a flapping cut-out wing is held this far up
_WING_SWING: Final = math.radians(40)  # and beats this far up and down
_WING_OPEN: Final = 0.25  # a wing at the top of its beat is spread this much longer
_CROW_WINGS: Final = 0.0  # a crow keeps the wings folded: the neck and head show it
# Crowing goes in calls, one after another for as long as the words tell it: a breath in with the
# head drawn down, the stretch up, the call held trembling, and down again.
_CROW_SECONDS: Final = 1.5
_CROW_BREATH: Final = 0.24  # the share of a call that is the breath
_CROW_RISE: Final = 0.022  # of its height: it goes up on its toes with each call
# Standing with nothing to do, a fowl looks about in quick jerks and shifts its weight.
_LOOKS: Final = (0.0, 0.11, 0.11, -0.05, 0.0, 0.07, -0.08, -0.08)  # radians of the neck, in turn
_LOOK_SECONDS: Final = 0.85  # how long it looks one way
_JERK_SECONDS: Final = 0.14  # and how fast it turns to the next
# Of its height: how far it leans over one foot; and the seconds there and back.
_SHIFT: Final = (0.006, 2.9)
_FLAP_BOB: Final = 0.022  # the body dips this much on each down-beat, of the bird's height

Affine = np.ndarray  # 3x3


def _smooth(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def _crowing(seconds: float) -> float:
    """Where a crowing bird is in its call: below 0 drawn down for the breath, 1 stretched up."""

    share = (seconds / _CROW_SECONDS) % 1.0
    if share < _CROW_BREATH:
        return -0.45 * math.sin(math.pi * share / _CROW_BREATH)
    out = (share - _CROW_BREATH) / (1 - _CROW_BREATH)
    held = _smooth(out / 0.2) * _smooth((1 - out) / 0.24)
    return held * (1 + 0.05 * math.sin(2 * math.pi * 7.0 * seconds))


def _looking(seconds: float) -> float:
    """The turn of the neck of a fowl that stands and looks about, in radians."""

    at, into = divmod(seconds / _LOOK_SECONDS, 1.0)
    before, now = (_LOOKS[int(at + step) % len(_LOOKS)] for step in (0, 1))
    return before + (now - before) * _smooth(into * _LOOK_SECONDS / _JERK_SECONDS)


def _turn(angle: float, about: np.ndarray) -> Affine:
    c, s = math.cos(angle), math.sin(angle)
    out = np.eye(3)
    out[:2, :2] = [[c, -s], [s, c]]
    out[:2, 2] = about - out[:2, :2] @ about
    return out


def _shift(dx: float, dy: float) -> Affine:
    out = np.eye(3)
    out[:2, 2] = (dx, dy)
    return out


def _grow(factor: float, about: np.ndarray) -> Affine:
    out = np.eye(3)
    out[:2, :2] *= factor
    out[:2, 2] = about - factor * about
    return out


def _apply(m: Affine, p: np.ndarray) -> np.ndarray:
    out: np.ndarray = m[:2, :2] @ p + m[:2, 2]
    return out


def _angle(v: np.ndarray) -> float:
    return math.atan2(float(v[1]), float(v[0]))


def _wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def _wider(shape: np.ndarray, by: int) -> np.ndarray:
    """``shape`` (a boolean image) grown by ``by`` pixels all round."""

    drawn = Image.fromarray((shape * 255).astype(np.uint8))
    grown = drawn.filter(ImageFilter.MaxFilter(2 * by + 1))
    out: np.ndarray = np.asarray(grown) > 127
    return out


def _segment(xs: np.ndarray, ys: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ab = b - a
    t = np.clip(((xs - a[0]) * ab[0] + (ys - a[1]) * ab[1]) / max(float(ab @ ab), 1e-6), 0, 1)
    gap: np.ndarray = np.hypot(xs - (a[0] + t * ab[0]), ys - (a[1] + t * ab[1]))
    return gap


@dataclass(frozen=True)
class _Skin:
    margin: int


@dataclass(frozen=True)
class _Leg:
    hip: np.ndarray
    knee: np.ndarray
    ankle: np.ndarray
    toe: np.ndarray
    upper: float
    lower: float
    side: float  # the way the knee bends: the sign of the turn from hip-ankle to hip-knee


class AutoBirdRig:
    def __init__(
        self, picture: Image.Image, joints: dict[str, Any], mirrored: bool = False,
    ) -> None:
        self.mirrored = mirrored
        self.picture = picture.convert("RGBA")
        width, height = self.picture.size
        self.size = (width, height)
        self.skin = _Skin(margin=int(math.ceil(max(_ROOM * height, 0.15 * width))))
        self.told: dict[str, float] = {}
        self._last: tuple[float, float] | None = None
        self._walk = 0.0
        self._turns: float | None = None  # step cycles gone through, counted frame by frame
        self._stride = 1.0  # how long its stride is now, of its walking stride
        self._settling = 0.0  # how fast it is drawing its feet in under itself, 0..1
        self._flap_from: float | None = None
        left, top, right, bottom = joints["extent"]
        self._span = float(bottom - top)
        self._floor = float(joints["floor"])
        shape = joints.get("wing_shape")
        self._wing_shape = None if shape is None else _wider(shape, 1)
        self._chest = joints["chest"]
        self._read(joints)
        self._skin_all(joints)
        root, tip, half = self._wing
        self._sprite = wing_sprite.build(
            np.asarray(self.picture), root, tip, half, self._span, self._box, self._tone,
            self._wing_shape)
        # Under the cut-out wings the body keeps its own pixels, only the drawn wing's strokes
        # go to the body's plain tone, so a lifted wing leaves neither a hole nor a second wing.
        self._folded = self._colour
        if self._sprite is not None:
            cover = self._sprite.mask[self._ys.astype(int), self._xs.astype(int)]
            folded = self._colour.copy()
            folded[cover & self._wing_ink()] = self._tone
            self._folded = folded
        self._wings_now = 0.0  # how hard the cut-out wings beat in the pose last worked out
        self._wing_angle = 0.0
        self._peck = self._deepest_peck()

    # -- skeleton -----------------------------------------------------------------------------
    def _read(self, joints: dict[str, Any]) -> None:
        def pt(p: Any) -> np.ndarray:
            return np.array(p, float)

        self._legs: list[_Leg] = []
        for hip, knee, ankle, toe in joints["legs"]:
            hip_p, knee_p, ankle_p, toe_p = pt(hip), pt(knee), pt(ankle), pt(toe)
            line = ankle_p - hip_p
            cross = float(line[0] * (knee_p[1] - hip_p[1]) - line[1] * (knee_p[0] - hip_p[0]))
            side = -1.0 if cross < -1.0 else 1.0  # a flat leg bends its knee forward
            self._legs.append(_Leg(
                hip_p, knee_p, ankle_p, toe_p, float(np.hypot(*(knee_p - hip_p))),
                float(np.hypot(*(ankle_p - knee_p))), side))
        rear, front, half = joints["torso"]
        self._torso = (pt(rear), pt(front), float(half))
        self._neck = [pt(p) for p in joints["neck"]]
        nape, head, tip, beak = joints["head"]
        self._nape, self._head, self._beak_tip = pt(nape), pt(head), pt(tip)
        self._tail = [pt(p) for p in joints["tail"]]
        root, tip_w, half_w = joints["wing"]
        self._wing = (pt(root), pt(tip_w), float(half_w))
        self._box = tuple(float(v) for v in joints["box"])
        length = float(np.mean([leg.upper + leg.lower for leg in self._legs]))
        self._leg_length = length
        self._reach = _REACH * length
        self._cycle = 2 * self._reach / _DUTY
        centre = 0.5 * (self._torso[0] + self._torso[1])
        self._centre = centre

    def _wing_ink(self) -> np.ndarray:
        """The bird's pixels that draw its wing: the wing's own patch, or its crimson strokes."""

        if self._wing_shape is not None:
            inked: np.ndarray = self._wing_shape[self._ys.astype(int), self._xs.astype(int)]
            return inked
        cols = self._colour[:, :3].astype(np.int32)
        red: np.ndarray = (cols[:, 0] > 140) & (cols[:, 1] < 110) & (cols[:, 2] >= cols[:, 1] - 6)
        return red

    # -- skin: every pixel's weights over the bones -------------------------------------------
    def _bones(self) -> list[tuple[str, np.ndarray, np.ndarray, float, float | None]]:
        span = self._span
        rear, front, half = self._torso
        bones: list[tuple[str, np.ndarray, np.ndarray, float, float | None]] = [
            ("body", rear, front, 0.5 * half + 0.1 * span, None),
            ("tail0", self._tail[0], self._tail[1], 0.07 * span, None),
            ("tail1", self._tail[1], self._tail[2], 0.07 * span, None),
            ("neck0", self._neck[0], self._neck[1], 0.055 * span, None),
            ("neck1", self._neck[1], self._neck[2], 0.055 * span, None),
        ]
        for i, leg in enumerate(self._legs):
            bones += [
                (f"u{i}", leg.hip, leg.knee, 0.03 * span, float(leg.hip[1])),
                (f"l{i}", leg.knee, leg.ankle, 0.03 * span, float(leg.hip[1])),
                (f"f{i}", leg.ankle, leg.toe, 0.05 * span, float(leg.hip[1])),
            ]
        return bones

    def _skin_all(self, joints: dict[str, Any]) -> None:
        rgba = np.asarray(self.picture)
        height, width = rgba.shape[:2]
        ink = rgba[..., 3] > 8
        ys, xs = np.nonzero(ink)
        self._xs, self._ys = xs.astype(np.float32), ys.astype(np.float32)
        self._moved: tuple[np.ndarray, np.ndarray] | None = None  # where they are in the last pose
        self._colour = rgba[ys, xs]
        grid_x, grid_y = np.meshgrid(np.arange(width, dtype=np.float32),
                                     np.arange(height, dtype=np.float32))
        bones = self._bones()
        names = [b[0] for b in bones] + ["head", "wing"]
        self.names = names
        cost = np.empty((len(names), height, width), np.float32)
        for k, (_name, a, b, radius, ymin) in enumerate(bones):
            c = _segment(grid_x, grid_y, a, b) / radius
            if ymin is not None:
                c = np.where(grid_y >= ymin, c, np.inf)
            cost[k] = c
        # The head is a box (comb, eye, beak, wattle: rigid); the wing an ellipse across the torso.
        x0, y0, x1, y1 = self._box
        in_head = (grid_x >= x0) & (grid_x <= x1) & (grid_y >= y0) & (grid_y <= y1)
        in_head &= ~((grid_x >= self._chest[0]) & (grid_y >= self._chest[1]))
        root, tip, half = self._wing
        axis = tip - root
        length = float(np.hypot(*axis))
        axis = axis / max(length, 1e-6)
        along = (grid_x - root[0]) * axis[0] + (grid_y - root[1]) * axis[1]
        across = -(grid_x - root[0]) * axis[1] + (grid_y - root[1]) * axis[0]
        in_wing = ((along + 0.1 * length) / (0.6 * length * 1.0)) ** 2 + (
            (across - 0.0) / (1.2 * half)) ** 2 < 1.0
        in_wing = in_wing & (along > -0.06 * length) & ~in_head
        if self._wing_shape is not None:
            # with a rim of the body round it, which gives the colour that stays under the wing
            in_wing = _wider(self._wing_shape, 6) & ~in_head
        cost[-2] = np.where(in_head, -2.0, np.inf)
        cost[-1] = np.where(in_wing, -1.0, np.inf)
        owner = cost.argmin(axis=0)
        del cost
        radius = max(3, round(_BLEND * self._span))
        weights = np.empty((len(names), len(xs)), np.float32)
        for k in range(len(names)):
            soft = blur((owner == k).astype(np.float32), radius)
            weights[k] = soft[ys, xs]
        total = weights.sum(0, keepdims=True)
        self._weights = weights / np.maximum(total, 1e-6)
        self._weights[0] += (total[0] <= 1e-6)
        self._owner = owner[ys, xs]
        layer_of = {"head": 2, "wing": 3, "body": 2, "neck0": 2, "neck1": 2, "tail0": 1, "tail1": 1}
        layers = np.array([layer_of.get(n, 0) for n in names])
        dominant = weights.argmax(0)
        self._layer = layers[dominant]
        # Under the wing: a plain patch of the body's own colour stays where the wing was, so a
        # lifted wing leaves no hole (the patch does not move with the wing).
        wing_ix = names.index("wing")
        patch = (self._owner == wing_ix)
        drawn = self._wing_ink()[patch]
        if patch.sum() > 30:
            cols = self._colour[patch][:, :3].astype(np.int32)
            plain = cols[~drawn] if (~drawn).sum() > 30 else cols
            tone = np.median(plain, axis=0)
        else:
            tone = np.array([240, 190, 130])
        self._patch = patch
        self._tone = np.array([*[int(v) for v in tone], 255], np.uint8)
        # the patch keeps the body's own plain pixels; only the wing's strokes go to the plain tone
        under = self._colour[patch].copy()
        if patch.sum() > 30:
            under[drawn] = self._tone
        self._under = under

    # -- pose ---------------------------------------------------------------------------------
    def _gait(self, travel: float, walk: float) -> list[tuple[float, float]]:
        """Each leg's foot place along the ground (from its rest) and its lift, for a walk
        ``travel`` pixels along. A standing foot goes back exactly as fast as the ground goes by."""

        out = []
        turns = travel / self._cycle if self._turns is None else self._turns
        reach = self._reach * self._stride
        for offset in _PHASES:
            p = (turns + offset) % 1.0
            if p < _DUTY:
                x = reach * (1 - 2 * p / _DUTY)
                # A foot drawn in under a bird that stops is lifted: it steps, it never skates.
                lift = self._settling * abs(x) / max(reach, 1e-6)
            else:
                q = (p - _DUTY) / (1 - _DUTY)
                x = reach * (-1 + 2 * _smooth(q))
                lift = math.sin(math.pi * q)
            out.append((-walk * x, max(walk, self._settling) * _STEP_UP * self._leg_length
                        * lift * min(self._stride, 1.5)))
        # x is toward the front (left): a foot ahead of the hip is a negative x offset
        return out

    def _scratching(
        self, gait: list[tuple[float, float]], seconds: float, amount: float,
    ) -> list[tuple[float, float]]:
        """``gait`` with one foot after the other scratching the ground: set down ahead, drawn
        back hard through the soil and lifted forward again, while the other foot stands."""

        kicks = seconds / _SCRATCH_SECONDS
        leg, at = int(kicks // _KICKS) % 2, kicks % 1.0
        if at < 0.4:
            x = _KICK_AHEAD - (_KICK_AHEAD + _KICK_BEHIND) * _smooth(at / 0.4)
            lift = 0.0
        else:
            back = (at - 0.4) / 0.6
            x = -_KICK_BEHIND + (_KICK_AHEAD + _KICK_BEHIND) * _smooth(back)
            lift = _KICK_UP * math.sin(math.pi * back)
        # A foot takes over (and is put back) from where it stands, not with a jump.
        turn = kicks % _KICKS
        share = amount * _smooth(turn / 0.3) * _smooth((_KICKS - turn) / 0.3)
        dx, up = gait[leg]
        out = list(gait)
        out[leg] = (
            dx + share * (-x * self._leg_length - dx),
            up + share * (lift * self._leg_length - up),
        )
        return out

    def _deepest_peck(self) -> tuple[float, float, float]:
        """The one of ``_PECKS`` that brings this bird's beak to the ground furthest before its
        feet, whatever its neck and its legs are like; the lowest when none reaches it."""

        best, highest = _PECKS[0], -math.inf
        self.told = {"strike": 1.0}
        for peck in _PECKS:
            self._peck = peck
            beak = _apply(self._poses(0.0, 0.0, 0.0)["head"], self._beak_tip)
            above = (self._floor - float(beak[1])) / self._span
            ahead = -float(beak[0]) / self._span - _TIP_COST * peck[0] - peck[2]
            worth = ahead - 10 * max(above - _PECK_NEAR, 0.0) - 10 * max(-above, 0.0)
            if worth > highest:
                best, highest = peck, worth
        self.told = {}
        self._flap_from = None
        return best

    def _bowed(self, seconds: float, walk: float) -> float:
        """How far down the head is now (0 upright, 1 the beak at the ground): it stays low between
        the pecks and strikes with every one the words tell. A bird that walks holds it up."""

        told = self.told
        peck = max(told.get("peck", 0.0), 0.0)
        down = max(_LOOK_DOWN * max(told.get("look_down", 0.0), 0.0),
                   _SCRATCH_BOW * max(told.get("scratch", 0.0), 0.0))
        if "strike" in told:
            down = max(down, _PECK_HELD * peck)
            down += (1 - down) * max(told["strike"], 0.0)
        else:
            pulse = (0.5 - 0.5 * math.cos(2 * math.pi * _PECK_HZ * seconds)) ** 1.4
            down = max(down, peck * pulse)
        return down * (1 - walk)

    def _solve_leg(
        self, leg: _Leg, body: Affine, foot_dx: float, lift: float,
    ) -> tuple[Affine, Affine, Affine]:
        hip_w = _apply(body, leg.hip)
        target = leg.ankle + np.array([foot_dx, -lift])
        t = target - hip_w
        reach = leg.upper + leg.lower
        rest = float(np.hypot(*(leg.ankle - leg.hip)))
        limit = max(_SLACK * reach, rest + 0.5)
        d = min(max(float(np.hypot(*t)), abs(leg.upper - leg.lower) + 1.0), limit)
        cos_a = (leg.upper ** 2 + d * d - leg.lower ** 2) / (2 * leg.upper * d)
        alpha = math.acos(min(1.0, max(-1.0, cos_a)))
        base = _angle(t)
        knee_w = hip_w + leg.upper * np.array([
            math.cos(base + leg.side * alpha), math.sin(base + leg.side * alpha)])
        ankle_w = hip_w + d * t / max(float(np.hypot(*t)), 1e-6)
        upper_turn = _wrap(_angle(knee_w - hip_w) - _angle(leg.knee - leg.hip))
        lower_turn = _wrap(_angle(ankle_w - knee_w) - _angle(leg.ankle - leg.knee))
        upper = _shift(*(hip_w - leg.hip)) @ _turn(upper_turn, leg.hip)
        lower = _shift(*(knee_w - leg.knee)) @ _turn(lower_turn, leg.knee)
        tilt = 0.45 * lift / max(_STEP_UP * self._leg_length, 1.0)  # toes lifted in the swing
        foot = _shift(*(ankle_w - leg.ankle)) @ _turn(tilt, leg.ankle)
        return upper, lower, foot

    def _flap_now(self, seconds: float, told: float) -> float:
        """How hard it flaps now: a told flap is a burst of a few wing beats that is held for
        _FLAP_HOLD seconds from its start, not only for the instant the words say it."""
        started = self._flap_from
        stale = started is None or seconds < started or seconds - started > _FLAP_HOLD + 1.0
        if told > 0.05 and stale:
            started = self._flap_from = seconds
        if started is None or seconds < started:
            return told
        into = seconds - started
        envelope = min(1.0, into / 0.15, max(0.0, (_FLAP_HOLD - into) / 0.25))
        return max(told, envelope)

    def _poses(self, seconds: float, travel: float, walk: float) -> dict[str, Affine]:
        told = self.told
        phase = 2 * math.pi * travel / self._cycle
        gait = self._gait(travel, walk)
        scratch = max(told.get("scratch", 0.0), 0.0) * (1 - walk)
        if scratch > 0:
            gait = self._scratching(gait, seconds, scratch)
        # A peck starts at the hips: neck and head alone do not bring the beak to the ground.
        dip = self._bowed(seconds, walk)
        lean, bend, crouch = self._peck
        hips = np.mean([leg.hip for leg in self._legs], axis=0)
        tipped = _turn(-lean * dip, hips)
        # The body is as high as the legs let it be: it sinks only as far as they need, tipped
        # over them as it is, so that both feet stay on the ground.
        sink = 0.0
        for leg, (dx, _lift) in zip(self._legs, gait, strict=True):
            hip = _apply(tipped, leg.hip)
            aside = leg.ankle[0] + dx - hip[0]
            far = max(_SLACK * (leg.upper + leg.lower), float(np.hypot(*(leg.ankle - leg.hip))))
            need = leg.ankle[1] - hip[1] - math.sqrt(max(far * far - aside * aside, 1.0))
            sink = max(sink, need)
        sink += crouch * dip * self._leg_length
        # A told flap (or a crow) beats both cut-out wings; the body dips on each down-beat and
        # the legs bend under it, so the feet stay on the ground.
        flap = self._flap_now(seconds, max(told.get("flap", 0.0), 0.0))
        beating = 0.0 if self._sprite is None else max(
            flap, _CROW_WINGS * max(told.get("call", 0.0), 0.0))
        self._wings_now = beating
        self._wing_angle = wing_sprite.beat_angle(
            seconds, beating, _FLAP_HZ, _WING_LIFT, _WING_SWING)
        down = 0.5 + 0.5 * math.cos(2 * math.pi * _FLAP_HZ * seconds)
        sink += _FLAP_BOB * self._span * beating * down
        breathe = 1 + 0.006 * math.sin(2 * math.pi * seconds / 2.6)
        call = max(told.get("call", 0.0), 0.0) * (1 - walk)
        crowing = call * _crowing(seconds)
        aside = _SHIFT[0] * self._span * (1 - walk) * math.sin(2 * math.pi * seconds / _SHIFT[1])
        sink -= _CROW_RISE * self._span * crowing
        body = _shift(aside, sink) @ tipped @ _turn(0.05 * crowing, hips)
        body = body @ _grow(breathe, np.array([self._centre[0], self._floor]))
        poses: dict[str, Affine] = {"body": body}
        for i, (leg, (dx, lift)) in enumerate(zip(self._legs, gait, strict=True)):
            poses[f"u{i}"], poses[f"l{i}"], poses[f"f{i}"] = self._solve_leg(leg, body, dx, lift)

        # neck and head: the head bobs forward and back as the feet step, and keeps level
        listen = max(told.get("listen", 0.0), 0.0)
        lifted = max(told.get("look_up", 0.0), 0.0) * (1 - walk)  # the same, held still
        crow = crowing if abs(crowing) > lifted else lifted
        bob = 0.07 * math.sin(phase - 0.4) * walk
        idle = 0.02 * math.sin(2 * math.pi * seconds / 3.1)
        idle += _looking(seconds) * (1 - walk) * (1 - min(1.0, dip + call + lifted + listen))
        # a crow tips the head up about 33 degrees in all, the body stays upright
        n0 = bob - 0.56 * bend * dip + 0.18 * crow + 0.07 * listen + idle
        n1 = 0.5 * bob - 0.44 * bend * dip + 0.15 * crow + 0.05 * listen
        level = max(0.2, lean + bend - _BEAK_DOWN)
        n2 = -1.3 * bob + level * dip + 0.25 * crow - 0.04 * listen - idle
        poses["neck0"] = body @ _turn(n0, self._neck[0])
        poses["neck1"] = poses["neck0"] @ _turn(n1, self._neck[1])
        poses["head"] = poses["neck1"] @ _turn(n2, self._nape)
        # a crow stretches the neck: head and upper neck slide out along it
        if abs(crow) > 1e-3:
            along = self._nape - self._neck[0]
            rot = n0 + 0.5 * n1
            reach = 0.06 * crow * np.array(
                [along[0] * math.cos(rot) - along[1] * math.sin(rot),
                 along[0] * math.sin(rot) + along[1] * math.cos(rot)])
            slide = _shift(float(reach[0]), float(reach[1]))
            poses["neck1"] = slide @ poses["neck1"]
            poses["head"] = slide @ poses["head"]

        # the tail sways; it lifts a little with a peck and a crow, and wags when told
        wag = max(told.get("wag", 0.0), 0.0)
        sway = 0.03 * math.sin(2 * math.pi * seconds / 2.3) + 0.04 * walk * math.sin(phase + 1.0)
        up = 0.1 * dip + 0.12 * crow
        shake = wag * 0.3 * math.sin(2 * math.pi * 3.0 * seconds)
        poses["tail0"] = body @ _turn(sway + up + shake, self._tail[0])
        poses["tail1"] = poses["tail0"] @ _turn(0.7 * sway + 0.5 * shake, self._tail[1])

        # the wing flaps in place about its shoulder; a told flap lifts and spreads it wide
        if self._sprite is not None:
            flap = 0.0  # the cut-out wings show the flap; the drawn wing stays folded
            crow = 0.0  # and it does not beat with a crow either
        beat = 0.5 - 0.5 * math.cos(2 * math.pi * _FLAP_HZ * seconds)
        quiver = 0.02 * math.sin(2 * math.pi * seconds / 1.9) + 0.03 * walk * math.sin(phase)
        turn = -(_FLAP_TURN * flap * beat) + quiver - 0.2 * crow * beat
        spread = 1 + _FLAP_SPREAD * flap * beat
        root = self._wing[0]
        poses["wing"] = body @ _turn(turn, root) @ _grow(spread, root)
        return poses

    def frame(self, seconds: float, distance: float, calm: float = 1.0) -> Image.Image:
        width, _height = self.size
        before = self._walk
        going = 0.0  # how much it goes over the ground at this moment (0-1)
        if self._last is not None and seconds > self._last[0] + 1e-6:
            gone = abs(distance - self._last[1])
            pace = gone / (seconds - self._last[0])  # pixels a second
            target = going = _smooth(pace / width / _FULL_SPEED)
            self._walk += (target - self._walk) * 0.5
            # The ground a planted foot covers is the ground the body goes over: the steps are
            # counted by the way gone, and a quick bird takes longer ones, not more than a leg
            # can be seen to take.
            if gone > 0:
                stride = min(max(pace / (_CADENCE * self._cycle), 1.0), _LONGEST)
                self._stride += (stride - self._stride) * 0.35
            self._turns = (self._turns or 0.0) + gone / (self._cycle * self._stride)
        elif self._last is None or seconds < self._last[0]:
            self._turns, self._stride = 0.0, 1.0  # a new scene begins
        self._settling = min(1.0, 4.0 * abs(self._walk - before)) if self._walk < before else 0.0
        self._last = (seconds, distance)
        # A scene eases its subject's own motion in and out at its cuts (``calm``), but a bird
        # that is going over the ground there still steps: with its legs held it would slide.
        walk = min(max(self._walk, 0.0), 1.0) * min(max(calm, going, 0.0), 1.0)
        return self.posed(seconds, abs(distance), walk)

    def posed(self, seconds: float, travel: float, walk: float) -> Image.Image:
        poses = self._poses(seconds, travel, walk)
        matrices = np.stack([
            poses[name][[0, 0, 0, 1, 1, 1], [0, 1, 2, 0, 1, 2]] if name in poses
            else poses["body"][[0, 0, 0, 1, 1, 1], [0, 1, 2, 0, 1, 2]]
            for name in self.names]).astype(np.float32)  # [bones, 6]
        mixed = matrices.T @ self._weights  # [6, N]
        xs, ys = self._xs, self._ys
        new_x = mixed[0] * xs + mixed[1] * ys + mixed[2]
        new_y = mixed[3] * xs + mixed[4] * ys + mixed[5]
        self._moved = (new_x, new_y)
        turn = mixed[[0, 1, 3, 4]]
        # the patch under the wing stays with the body, drawn behind the wing
        body = matrices[0]
        px, py = xs[self._patch], ys[self._patch]
        under_x = body[0] * px + body[1] * py + body[2]
        under_y = body[3] * px + body[4] * py + body[5]
        under_turn = np.repeat(body[[0, 1, 3, 4]][:, None], len(px), axis=1)
        all_x = np.concatenate([new_x, under_x])
        all_y = np.concatenate([new_y, under_y])
        all_turn = np.concatenate([turn, under_turn], axis=1)
        own = self._colour
        colour = np.concatenate([own, self._under])
        layer = np.concatenate([self._layer, np.full(len(px), 2)])
        sprite = self._sprite
        if sprite is not None and self._wings_now > 0.02:
            # the drawn wing is folded away (its place keeps the body's own tone) and both
            # cut-out wings are laid down: the far one behind the body, the near one over it
            own = self._folded.copy()
            own[self._patch] = self._under
            colour = np.concatenate([own, self._under])
            pose = poses["body"] @ _shift(0.0, -sprite.rise * min(1.0, self._wings_now))
            open_ = 1.0 + _WING_OPEN * self._wing_angle / max(_WING_LIFT + _WING_SWING, 1e-6)
            near = pose @ _turn(-self._wing_angle, sprite.root) @ _grow(open_, sprite.root)
            far = pose @ _turn(-(self._wing_angle + sprite.far_turn), sprite.root) @ _shift(
                *sprite.far_shift) @ _grow(open_, sprite.root)
            for m, tint, depth in ((far, sprite.far_colour, 1), (near, sprite.colour, 4)):
                all_x = np.concatenate([all_x, m[0, 0] * sprite.xs + m[0, 1] * sprite.ys + m[0, 2]])
                all_y = np.concatenate([all_y, m[1, 0] * sprite.xs + m[1, 1] * sprite.ys + m[1, 2]])
                spin = np.repeat(m[[0, 0, 1, 1], [0, 1, 0, 1]].astype(np.float32)[:, None],
                                 len(sprite.xs), axis=1)
                all_turn = np.concatenate([all_turn, spin], axis=1)
                colour = np.concatenate([colour, tint])
                layer = np.concatenate([layer, np.full(len(sprite.xs), depth)])
        picture = self._splat(all_x, all_y, all_turn, colour, layer)
        return ImageOps.mirror(picture) if self.mirrored else picture

    def part_now(
        self, box: tuple[float, float, float, float],
    ) -> tuple[float, float, float, float]:
        """Where the part drawn in ``box`` (shares of the picture) is in the last pose. The legs
        kick and step within their own place: what is told of them stays still round it."""

        width, height = self.size
        hips = min(float(leg.hip[1]) for leg in self._legs)
        if self._moved is None or (box[1] + box[3]) / 2 * height > hips:
            return box
        left, right = box[0] * width, box[2] * width
        if self.mirrored:
            left, right = width - right, width - left
        xs, ys = self._xs, self._ys
        inside = (xs >= left) & (xs <= right) & (ys >= box[1] * height) & (ys <= box[3] * height)
        if int(inside.sum()) < 8:
            return box
        xs, ys = xs[inside], ys[inside]
        now_x, now_y = self._moved[0][inside], self._moved[1][inside]
        left += float(now_x.min() - xs.min())
        right += float(now_x.max() - xs.max())
        if self.mirrored:
            left, right = width - right, width - left
        top = box[1] + float(now_y.min() - ys.min()) / height
        bottom = box[3] + float(now_y.max() - ys.max()) / height
        return left / width, top, right / width, bottom

    def _splat(
        self, new_x: np.ndarray, new_y: np.ndarray, turn: np.ndarray, colour_in: np.ndarray,
        layer: np.ndarray,
    ) -> Image.Image:
        """Every pixel laid down where it went, as quarter pixels on a canvas twice as fine (a
        stretched part leaves no pinholes), the nearer parts over the farther, then brought back
        to the picture's own scale with soft edges."""

        width, height = self.size
        margin = self.skin.margin
        size = (2 * (width + 2 * margin), 2 * (height + 2 * margin))
        order = np.argsort(layer, kind="stable")
        xs, ys = new_x[order] + margin, new_y[order] + margin
        turned = turn[:, order]
        widest = float(np.percentile(np.maximum(np.hypot(turned[0], turned[2]),
                                                np.hypot(turned[1], turned[3])), 99.5))
        samples = int(min(4, max(2, math.ceil(2.2 * widest))))
        offsets = (np.arange(samples, dtype=np.float32) + 0.5) / samples - 0.5
        quarters = np.array([(u, v) for v in offsets for u in offsets], np.float32)
        px = xs[:, None] + turned[0][:, None] * quarters[:, 0] + turned[1][:, None] * quarters[:, 1]
        py = ys[:, None] + turned[2][:, None] * quarters[:, 0] + turned[3][:, None] * quarters[:, 1]
        ix = np.floor(2 * px).astype(np.int64).ravel()
        iy = np.floor(2 * py).astype(np.int64).ravel()
        colour = np.repeat(colour_in[order].astype(np.float32), len(quarters), axis=0)
        ok = (ix >= 0) & (ix < size[0]) & (iy >= 0) & (iy < size[1])
        ix, iy, colour = ix[ok], iy[ok], colour[ok]
        if not len(ix):
            return Image.new("RGBA", (size[0] // 2, size[1] // 2))
        x0, y0 = max(0, (int(ix.min()) - 4) & ~1), max(0, (int(iy.min()) - 4) & ~1)
        x1, y1 = min(size[0], (int(ix.max()) + 6) & ~1), min(size[1], (int(iy.max()) + 6) & ~1)
        canvas = np.zeros((y1 - y0, x1 - x0, 4), np.float32)
        covered = np.zeros((y1 - y0, x1 - x0), bool)
        canvas[iy - y0, ix - x0] = colour
        covered[iy - y0, ix - x0] = True
        steps = [(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
        for _ in range(6):  # close what pinholes and slits are left, from the pixels round each
            padded = np.pad(covered, 1)
            count = np.zeros(covered.shape, np.uint8)
            for dy, dx in steps:
                count += padded[1 + dy:padded.shape[0] - 1 + dy, 1 + dx:padded.shape[1] - 1 + dx]
            hy, hx = np.nonzero(~covered & (count >= 5))
            if not len(hy):
                break
            near = np.zeros((len(hy), 4), np.float32)
            for dy, dx in steps:
                y = np.clip(hy + dy, 0, covered.shape[0] - 1)
                x = np.clip(hx + dx, 0, covered.shape[1] - 1)
                near += canvas[y, x] * covered[y, x][:, None]
            canvas[hy, hx] = near / count[hy, hx][:, None]
            covered[hy, hx] = True
        alpha = canvas[..., 3:4] / 255.0
        lit = np.concatenate([canvas[..., :3] * alpha, alpha], axis=2)
        rows, cols = (y1 - y0) // 2, (x1 - x0) // 2
        small = lit[:2 * rows, :2 * cols].reshape(rows, 2, cols, 2, 4).mean(axis=(1, 3))
        cover = small[..., 3:4]
        rgb = np.where(cover > 1e-4, small[..., :3] / np.maximum(cover, 1e-4), 0.0)
        out = np.concatenate([rgb, cover * 255.0], axis=2)
        picture = Image.new("RGBA", (size[0] // 2, size[1] // 2))
        picture.paste(Image.fromarray(np.clip(np.rint(out), 0, 255).astype(np.uint8), "RGBA"),
                      (x0 // 2, y0 // 2))
        return picture


def build(picture: Image.Image, facing: str | None = None) -> AutoBirdRig | None:
    """The skeleton read off ``picture``'s own silhouette, or ``None`` (then the old motion)."""

    seen = facing_of(picture) or facing or "left"
    mirrored = seen == "right"
    work = ImageOps.mirror(picture.convert("RGBA")) if mirrored else picture.convert("RGBA")
    joints = fit_bird(work)
    if joints is None:
        _LOG.warning("auto_bird: no skeleton on the silhouette")
        return None
    return AutoBirdRig(work, joints, mirrored)
