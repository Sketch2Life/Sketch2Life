"""The drawn arm poses of a person: what its hands do, shown as drawn and never bent by code.

The sheet draws one standing figure six times in two rows of three, facing left, the legs the same
in all: at rest, waving (twice), a stop sign, reaching, and the hands before the chest. Told a
gesture the figure is shown in the pose that says it. A sheet whose arms do not leave the body, or
that is not six whole figures of one size, is not played: the arm is then worked out by code.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from PIL import Image, ImageFilter

NAMES: Final = ("rest", "wave", "wave_back", "stop", "reach", "hold")
# The pose that shows each gesture of ``auto_person``.
SHOWS: Final[Mapping[str, str]] = {
    "wave": "wave", "stop": "stop", "hold": "wave", "carry": "hold", "listen": "hold",
    "spray": "reach", "stir": "reach", "write": "reach", "examine": "reach", "pick": "reach",
    "put": "reach",
}
# What the sixth pose holds is each person's own: a cook's ladle hangs down, a teacher has the
# open book, a firefighter the nozzle of the hose.
_OWN: Final[Mapping[str, Mapping[str, str]]] = {
    "chef": {"stir": "hold", "put": "hold", "stop": "wave"},
    "teacher": {"carry": "reach", "listen": "rest", "has_book": "hold"},
    "firefighter": {"spray": "hold", "carry": "reach", "listen": "rest"},
}
# The thing that is drawn in the sixth pose already, so none is laid over it.
DRAWN: Final[Mapping[str, str]] = {
    "chef": "ladle", "teacher": "has_book", "firefighter": "hose"}
STARTED: Final = 0.25  # of a gesture: less than this the figure still stands at rest
RAISED: Final = 0.6  # ... and from here on the arm is all the way up
_RAISED_POSES: Final = ("wave", "stop")  # an arm goes up to these by way of the reaching one
_INK: Final = 96  # alpha of a drawn pixel
_ALIKE: Final = (0.9, 1.12)  # of the resting figure's height: how high each other one is
_LEGS: Final = 0.3  # of the height: the lowest rows, where there are only legs
_FEET: Final = 0.1  # of the height: ... and here only shoes, no ladle or hose hanging by them
_LEGS_ALIKE: Final = 0.05  # of the height: legs of one stance are as wide as this
_IN_A_STEP: Final = 0.7  # of its own walk's widest step: feet as far apart as this are walking
_AHEAD: Final = 0.08  # of the height: an arm held out reaches at least this far before the body
_SPREAD: Final = 0.012  # of the height: strokes of one body drawn twice are this near each other
_TIP: Final = 0.05  # of the height: how much of the arm's end is its hand
_SWING: Final = 0.055  # of the height: how far a waving hand goes to either side
_BEATS: Final = 1.6  # waves in a second


@dataclass(frozen=True)
class Pose:
    """One pose at the size it is shown: where its legs and its hand are, and the part of it
    that is the arm held out (``None`` when it is no pose of an arm)."""

    picture: Image.Image
    legs: float
    hand: tuple[float, float]
    arm: np.ndarray | None


def _solid(figure: Image.Image) -> np.ndarray:
    return np.asarray(figure.getchannel("A")) > _INK


def _legs(solid: np.ndarray) -> tuple[float, float]:
    """The columns the legs stand between."""

    columns = np.flatnonzero(solid[round(solid.shape[0] * (1 - _FEET)):].any(axis=0))
    return (float(columns[0]), float(columns[-1])) if len(columns) else (0.0, 0.0)


def _reach(solid: np.ndarray) -> float:
    """How far the figure reaches forward (to the left) of its legs, under the head's hat: the
    rows from the face down to the hips."""

    top, bottom = round(0.3 * solid.shape[0]), round(0.66 * solid.shape[0])
    columns = np.flatnonzero(solid[top:bottom].any(axis=0))
    return _legs(solid)[0] - float(columns[0]) if len(columns) else 0.0


def _spread(figure: Image.Image) -> float:
    """How wide the feet of ``figure`` are apart, of its height."""

    left, right = _legs(_solid(figure))
    return (right - left) / figure.height


def in_a_step(rest: Image.Image, walk: Sequence[Image.Image]) -> bool:
    """Is the resting pose drawn mid-step, measured against this person's own drawn walk? Such a
    sheet would leave it standing still with its legs striding."""

    return bool(walk) and _spread(rest) > _IN_A_STEP * max(map(_spread, walk))


def usable(figures: Sequence[Image.Image]) -> tuple[Image.Image, ...] | None:
    """The six poses of a sheet's figures, or ``None`` when they are no such poses: one body of
    one size on the same legs, with an arm that is plainly held out in those that ask for it.
    The second waving pose may be of the other arm: it is then not shown (see ``fitted``)."""

    if len(figures) != len(NAMES):
        return None
    solids = [_solid(figure) for figure in figures]
    tall = figures[0].height
    if any(not _ALIKE[0] * tall <= figure.height <= _ALIKE[1] * tall for figure in figures):
        return None
    stance = [right - left for left, right in map(_legs, solids)]
    if any(abs(wide - stance[0]) > _LEGS_ALIKE * tall for wide in stance):
        return None
    rest = _reach(solids[0])
    out = {name: _reach(solid) - rest for name, solid in zip(NAMES, solids, strict=True)}
    if min(out["stop"], out["reach"], out["wave"]) < _AHEAD * tall or out["hold"] <= 0.0:
        return None
    return tuple(figures)


def _arm(solid: np.ndarray, legs: float, rest: np.ndarray, rest_legs: float) -> np.ndarray | None:
    """The part of a pose that is not of the resting body: its one arm held out."""

    height, width = solid.shape
    body = np.zeros_like(solid)
    dx, dy = round(legs - rest_legs), height - rest.shape[0]
    ys, xs = np.nonzero(rest)
    ys, xs = ys + dy, xs + dx
    inside = (ys >= 0) & (ys < height) & (xs >= 0) & (xs < width)
    body[ys[inside], xs[inside]] = True
    near = 2 * max(1, round(_SPREAD * height)) + 1
    grown = np.asarray(Image.fromarray(body.astype(np.uint8) * 255).filter(
        ImageFilter.MaxFilter(near))) > 0
    left = solid & ~grown
    left[round(height * (1 - _LEGS)):] = False
    columns = np.flatnonzero(left.any(axis=0))
    if not len(columns):
        return None
    # The largest piece of what is left, with what of the drawing hangs together with it.
    flat, best = left.copy(), np.zeros_like(left)
    while flat.any():
        seed = np.zeros_like(flat)
        seed.ravel()[int(np.argmax(flat))] = True
        while True:
            wider = np.asarray(Image.fromarray(seed.astype(np.uint8) * 255).filter(
                ImageFilter.MaxFilter(5))) > 0
            wider &= flat
            if (wider == seed).all():
                break
            seed = wider
        flat &= ~seed
        if seed.sum() > best.sum():
            best = seed
    return best


def fitted(
    figures: Sequence[Image.Image], tall: float, mirrored: bool,
) -> dict[str, Pose]:
    """The poses for a figure that stands ``tall`` pixels high (``mirrored``: it faces right), by
    name. A second waving pose is left out unless its hand is on the same side of the head."""

    scale = tall / figures[0].height
    found: dict[str, Pose] = {}
    rest: np.ndarray | None = None
    rest_legs = 0.0
    for name, figure in zip(NAMES, figures, strict=True):
        size = (max(1, round(figure.width * scale)), max(1, round(figure.height * scale)))
        shown = figure.convert("RGBA").resize(size, Image.Resampling.LANCZOS)
        solid = _solid(shown)
        legs = sum(_legs(solid)) / 2
        arm = None
        hand = (legs, 0.55 * size[1])
        if rest is None:
            rest, rest_legs = solid, legs
        else:
            arm = _arm(solid, legs, rest, rest_legs)
            if arm is not None:
                # Its soft edge goes with it: none stays behind as a ghost of the arm.
                edge = np.asarray(Image.fromarray(arm.astype(np.uint8) * 255).filter(
                    ImageFilter.MaxFilter(5))) > 0
                arm |= edge & ~solid
                ys, xs = np.nonzero(arm)
                if name in ("wave", "wave_back"):  # the hand is the top of the raised arm
                    tip = ys <= ys.min() + _TIP * size[1]
                else:
                    tip = xs <= xs.min() + _TIP * size[1]
                hand = float(xs[tip].mean()), float(ys[tip].mean())
        if mirrored:
            shown = shown.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            legs, hand = size[0] - legs, (size[0] - hand[0], hand[1])
            arm = None if arm is None else arm[:, ::-1]
        found[name] = Pose(shown, legs, hand, arm)
    first, second = found["wave"], found["wave_back"]
    if (first.hand[0] - first.legs) * (second.hand[0] - second.legs) <= 0:
        del found["wave_back"]
    return found


def shown_for(gesture: str, amount: float, subject: str | None = None) -> str:
    """The pose that shows ``gesture`` when it is told as far as ``amount`` (0 to 1): the one
    ``subject`` has of its own, else the one everybody has."""

    pose = _OWN.get(subject or "", {}).get(gesture) or SHOWS.get(gesture, "rest")
    if amount < STARTED:
        return "rest"
    if amount < RAISED and pose in _RAISED_POSES:
        return "reach"
    return pose


def waving(poses: Mapping[str, Pose], seconds: float, amount: float) -> Pose:
    """The waving pose now: the drawn hand goes to and fro over its own elbow (the sleeve gives
    way a little, the shoulder not at all), or the two drawn ones take turns."""

    beat = math.sin(2 * math.pi * _BEATS * seconds) * min(1.0, amount)
    if "wave_back" in poses:
        return poses["wave"] if beat >= 0 else poses["wave_back"]
    pose = poses["wave"]
    if pose.arm is None:
        return pose
    ys, xs = np.nonzero(pose.arm)
    top, bottom = int(ys.min()), int(ys.max())
    ahead = -1.0 if pose.hand[0] < pose.legs else 1.0
    root = float(xs.min() if ahead > 0 else xs.max())  # the side of the arm that is the shoulder
    span = max(abs(float(pose.hand[0]) - root), 1.0)
    pad = math.ceil(_SWING * pose.picture.height) + 2
    source = np.asarray(pose.picture)
    height, width = source.shape[:2]
    lifted = np.zeros((height, width + 2 * pad, 4), np.uint8)
    lifted[:, pad : pad + width][pose.arm] = source[pose.arm]
    still = source.copy()
    still[pose.arm] = 0
    canvas = Image.new("RGBA", (width + 2 * pad, height))
    canvas.paste(Image.fromarray(still, "RGBA"), (pad, 0))
    rows = np.arange(top, bottom + 1)
    up = (bottom - rows)[:, None] / max(bottom - top, 1)
    columns = np.arange(width + 2 * pad)
    out = np.clip((columns - pad - root) * ahead / span, 0.0, 1.0)[None, :]
    shift = beat * _SWING * height * up**1.5 * np.sqrt(out)
    at = np.clip(np.rint(columns[None, :] - shift).astype(int), 0, len(columns) - 1)
    moved = np.zeros_like(lifted)
    moved[top : bottom + 1] = lifted[rows[:, None], at]
    canvas.alpha_composite(Image.fromarray(moved, "RGBA"))
    middle = (top + bottom) / 2
    lean = beat * _SWING * height * ((bottom - pose.hand[1]) / max(bottom - top, 1)) ** 1.5
    hand = (pose.hand[0] + pad + (lean if pose.hand[1] < middle else 0.0), pose.hand[1])
    return Pose(canvas, pose.legs + pad, hand, None)


__all__ = ["DRAWN", "NAMES", "RAISED", "SHOWS", "STARTED", "Pose", "fitted", "in_a_step",
           "shown_for", "usable", "waving"]
