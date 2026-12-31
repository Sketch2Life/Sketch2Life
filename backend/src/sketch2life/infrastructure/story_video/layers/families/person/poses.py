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

from sketch2life.infrastructure.story_video.layers.families.person import one_armed

NAMES: Final = ("rest", "wave", "wave_back", "stop", "reach", "hold")
# The pose that shows each gesture of ``auto_person``.
SHOWS: Final[Mapping[str, str]] = {
    "wave": "wave", "stop": "stop", "hold": "wave", "carry": "hold", "listen": "hold",
    "spray": "reach", "stir": "reach", "write": "reach", "examine": "reach", "pick": "reach",
    "put": "reach", "show": "stop", "touch": "wave", "ready": "reach",
}
# What the sixth pose holds is each person's own: a cook's ladle hangs down, a teacher has the
# open book, a firefighter the nozzle of the hose.
_OWN: Final[Mapping[str, Mapping[str, str]]] = {
    "chef": {"stir": "hold", "put": "hold", "stop": "wave", "pick": "reach", "touch": "rest"},
    "doctor": {"examine": "hold", "listen": "rest"},
    "teacher": {"carry": "reach", "listen": "rest", "has_book": "hold"},
    "firefighter": {"spray": "hold", "ready": "hold", "carry": "reach", "listen": "rest"},
}
# The thing that is drawn in the sixth pose already, so none is laid over it.
DRAWN: Final[Mapping[str, str]] = {
    "chef": "ladle", "teacher": "has_book", "firefighter": "hose", "doctor": "listening_tube"}
STARTED: Final = 0.08  # of a gesture: less than this the figure still stands at rest
RAISED: Final = 0.85  # ... and from here on the arm is all the way up; between, it swings up
_DROP_MOST: Final = 130.0  # degrees: as far as an arm swings from hanging down to its pose
_DROP_HELD: Final = 45.0  # ... and arms with a thing in them
_INK: Final = 96  # alpha of a drawn pixel
_ALIKE: Final = (0.9, 1.12)  # of the resting figure's height: how high each other one is
_LEGS: Final = 0.3  # of the height: the lowest rows, where there are only legs
_FEET: Final = 0.1  # of the height: ... and here only shoes, no ladle or hose hanging by them
_SOLES: Final = 0.04  # of the height: a foot comes as near the ground as this
_LEGS_ALIKE: Final = 0.05  # of the height: legs of one stance are as wide as this
_IN_A_STEP: Final = 0.55  # of its own walk's widest step: feet as far apart as this are walking
_AHEAD: Final = 0.08  # of the height: an arm held out reaches at least this far before the body
_SPREAD: Final = 0.012  # of the height: strokes of one body drawn twice are this near each other
_TIP: Final = 0.05  # of the height: how much of the arm's end is its hand
_SWING: Final = 0.09  # of the height: how far a waving hand goes out from its head
_INWARD: Final = 0.35  # ... and this share of it back to the head, which it never covers
_BEATS: Final = 1.6  # waves in a second
_HAND_LONG: Final = 0.08  # of the height: the end of a held-out arm that is its hand
_BODY: Final = 0.55  # of the ink across the middle: a row with as much is body still, not legs
_HEMS: Final = (0.62, 0.9)  # of the height: where a body ends over its legs


@dataclass(frozen=True)
class Pose:
    """One pose at the size it is shown: where its legs and its hand are, and the part of it
    that is the arm held out (``None`` when it is no pose of an arm)."""

    picture: Image.Image
    legs: float
    hand: tuple[float, float]
    arm: np.ndarray | None


def _held_out(arm: np.ndarray, legs: float, high: int) -> bool:
    """At rest the arm hangs at the body, or holds its thing out before it (a cook's ladle):
    only then it has a place of its own to come down to."""

    columns = np.flatnonzero(arm.any(axis=0))
    return bool(len(columns) and columns[-1] - columns[0] >= _AHEAD * high and columns[-1] <= legs)


def _solid(figure: Image.Image) -> np.ndarray:
    return np.asarray(figure.getchannel("A")) > _INK


def _legs(solid: np.ndarray) -> tuple[float, float]:
    """The columns the legs stand between."""

    high = solid.shape[0]
    inked = solid[round(high * (1 - _FEET)):].any(axis=0)
    stands = solid[round(high * (1 - _SOLES)):].any(axis=0)
    run = np.cumsum(np.diff(inked.astype(int), prepend=0) != 0)  # each stretch of columns
    # A ladle that hangs beside the shoes ends above the ground they stand on: it is no foot.
    columns = np.flatnonzero(inked & np.isin(run, np.unique(run[stands & inked])))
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
    # At rest it may hold a thing out before it already (a cook's ladle): the figure whose arm
    # is not in front shows how far the body itself comes forward.
    rest = min(map(_reach, solids))
    out = {name: _reach(solid) - rest for name, solid in zip(NAMES, solids, strict=True)}
    if min(out["stop"], out["reach"], out["wave"]) < _AHEAD * tall or out["hold"] <= 0.0:
        return None
    return tuple(figures)


def made_whole(
    figures: Sequence[Image.Image], walk: Sequence[Image.Image],
    standing: Sequence[Image.Image],
) -> tuple[Image.Image, ...] | None:
    """The poses of a sheet as they are shown: both arms as they are drawn, and, when they are
    drawn mid-step, on the legs of this person's own ``standing`` side view. ``None`` when they
    stride and no such view is the same drawing."""

    feet = [sum(_legs(_solid(figure))) / 2 for figure in figures]
    found = one_armed.mended(figures, feet, standing if in_a_step(figures[0], walk) else None)
    if found is None:
        return None
    whole = usable(found)
    if whole is not None:
        return whole
    return None if in_a_step(figures[0], walk) else tuple(figures)


def _body(solids: Sequence[np.ndarray], legs: Sequence[float]) -> np.ndarray:
    """The resting figure without what it alone holds out: what most of the poses share."""

    rest = solids[0]
    votes = np.zeros(rest.shape, int)
    for solid, at in zip(solids, legs, strict=True):
        ys, xs = np.nonzero(solid)
        ys, xs = ys + rest.shape[0] - solid.shape[0], xs + round(legs[0] - at)
        inside = (ys >= 0) & (ys < rest.shape[0]) & (xs >= 0) & (xs < rest.shape[1])
        votes[ys[inside], xs[inside]] += 1
    return rest & (votes > len(solids) // 2)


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
    pictures = [figure.convert("RGBA").resize(
        (max(1, round(figure.width * scale)), max(1, round(figure.height * scale))),
        Image.Resampling.LANCZOS) for figure in figures]
    solids = [_solid(picture) for picture in pictures]
    stood = [sum(_legs(solid)) / 2 for solid in solids]
    rest, rest_legs = _body(solids, stood), stood[0]
    for name, shown, solid, legs in zip(NAMES, pictures, solids, stood, strict=True):
        size = shown.size
        arm = None
        hand = (legs, 0.55 * size[1])
        arm = _arm(solid, legs, rest, rest_legs)
        if name == "rest" and arm is not None and not _held_out(arm, legs, size[1]):
            arm = None
        if arm is not None and arm.any():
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
    return "rest" if amount < STARTED else pose


def picks_standing(subject: str | None) -> bool:
    """Whether ``subject`` picks a thing off a stall, standing, and not up from the ground."""

    return "pick" in _OWN.get(subject or "", {})


def _turned_about(point: tuple[float, float], root: tuple[float, float],
                  degrees: float) -> tuple[float, float]:
    """``point`` turned about ``root`` (degrees against the clock, as a picture is turned)."""

    angle = math.radians(degrees)
    x, y = point[0] - root[0], point[1] - root[1]
    return (root[0] + x * math.cos(angle) + y * math.sin(angle),
            root[1] - x * math.sin(angle) + y * math.cos(angle))


def shoulder(pose: Pose) -> tuple[float, float]:
    """Where the arm held out leaves the body: what it swings about."""

    if pose.arm is None or not pose.arm.any():
        return pose.hand
    ys, xs = np.nonzero(pose.arm)
    ahead = pose.hand[0] > pose.legs
    near = xs <= xs.min() + 3 if ahead else xs >= xs.max() - 3
    return float(xs[near].mean()), float(ys[near].mean())


def turned(pose: Pose, down: float) -> Pose:
    """``pose`` with its arm turned ``down`` degrees at the shoulder (less than nothing: up), as
    one piece behind the body, so an arm goes up and comes down and is never swapped."""

    if pose.arm is None or not pose.arm.any() or abs(down) < 0.5:
        return pose
    root = shoulder(pose)
    ys, xs = np.nonzero(pose.arm)
    pad = math.ceil(float(np.hypot(xs - root[0], ys - root[1]).max())) + 2
    source = np.asarray(pose.picture)
    height, width = source.shape[:2]
    lifted = np.zeros((height + 2 * pad, width + 2 * pad, 4), np.uint8)
    lifted[pad:pad + height, pad:pad + width][pose.arm] = source[pose.arm]
    still = source.copy()
    still[pose.arm] = 0
    # Turned to hang down: against the clock for an arm held out to the left, else with it.
    degrees = down if pose.hand[0] < pose.legs else -down
    middle = (root[0] + pad, root[1] + pad)
    arm = Image.fromarray(lifted, "RGBA").rotate(
        degrees, resample=Image.Resampling.BICUBIC, center=middle)
    arm.alpha_composite(Image.fromarray(still, "RGBA"), (pad, pad))
    shown = arm.crop((0, pad, width + 2 * pad, pad + height))  # as high as it stood
    hand = _turned_about(pose.hand, root, degrees)
    return Pose(shown, pose.legs + pad, (hand[0] + pad, hand[1]), None)


def reached(pose: Pose, extra: float) -> Pose:
    """``pose`` with its arm held out ``extra`` pixels farther: the sleeve is drawn longer and
    the hand, as it is drawn, goes on with its end."""

    if pose.arm is None or not pose.arm.any() or extra < 1.0:
        return pose
    root = shoulder(pose)
    x, y = pose.hand[0] - root[0], pose.hand[1] - root[1]
    long = math.hypot(x, y)
    ahead = -1.0 if x < 0 else 1.0
    cuff = abs(x) - _HAND_LONG * pose.picture.height  # across, from the shoulder
    if cuff < 1.0:
        return pose
    on_x, on_y = extra * abs(x) / long, extra * y / long
    pad = math.ceil(extra) + 2
    source = np.asarray(pose.picture)
    height, width = source.shape[:2]
    lifted = np.zeros((height + 2 * pad, width + 2 * pad, 4), np.uint8)
    lifted[pad:pad + height, pad:pad + width][pose.arm] = source[pose.arm]
    still = source.copy()
    still[pose.arm] = 0
    # Column by column, where each one of the longer arm comes from.
    out = (np.arange(width + 2 * pad) - pad - root[0]) * ahead
    back = np.where(out <= 0, out, np.where(out < cuff + on_x, out * cuff / (cuff + on_x),
                                            out - on_x))
    share = np.clip(back / cuff, 0.0, 1.0)
    cols = np.rint(root[0] + pad + ahead * back).astype(int)
    rows = np.rint(np.arange(height + 2 * pad)[:, None] - on_y * share[None, :]).astype(int)
    inside = (cols >= 0) & (cols < width + 2 * pad) & (rows >= 0) & (rows < height + 2 * pad)
    long_arm = lifted[np.clip(rows, 0, height + 2 * pad - 1),
                      np.clip(cols, 0, width + 2 * pad - 1)[None, :]]
    long_arm[~inside] = 0
    shown = np.zeros_like(lifted)
    shown[pad:pad + height, pad:pad + width] = still
    canvas = Image.fromarray(shown, "RGBA")
    canvas.alpha_composite(Image.fromarray(long_arm, "RGBA"))
    cut = (0, pad, width + 2 * pad, pad + height)  # as high as it stood
    hand = (pose.hand[0] + pad + ahead * on_x, pose.hand[1] + on_y)
    return Pose(canvas.crop(cut), pose.legs + pad, hand, long_arm[pad:pad + height, :, 3] > 0)


def walking_with(
    pose: Pose, step: Image.Image, head: float, pose_head: float,
) -> tuple[Image.Image, int] | None:
    """The drawn step with the body of ``pose`` over it: the hands of the pose keep what they
    hold while the step's own legs walk. ``head`` and ``pose_head``: where the head is across
    each. The picture is wider than the step, by as many pixels at each side as are told with it
    (the thing held may reach farther than a step does). ``None`` when the pose's body does not
    end in legs narrow enough to part them there."""

    solid = _solid(pose.picture)
    high = solid.shape[0]
    wide = solid.sum(axis=1)
    body = float(np.median(wide[round(0.45 * high):round(0.65 * high)]))
    rows = np.flatnonzero(wide >= _BODY * body)
    if not len(rows) or not _HEMS[0] * high <= rows[-1] <= _HEMS[1] * high:
        return None
    hem = int(rows[-1]) + 1 + round(0.008 * high)
    tops = [int(np.flatnonzero(_solid(each).any(axis=1))[0]) - each.height
            for each in (step, pose.picture)]
    bob = max(tops[0] - tops[1], 0)  # a low frame of the walk carries the body lower
    over, left = step.height - high, round(head - pose_head)
    pad = abs(left) + pose.picture.width
    canvas = Image.new("RGBA", (step.width + 2 * pad, step.height))
    cut = max(hem + over + bob - 2, 0)
    canvas.paste(step.crop((0, cut, step.width, step.height)), (pad, cut))
    canvas.alpha_composite(pose.picture.crop((0, 0, pose.picture.width, hem)),
                           (pad + left, max(over + bob, 0)), (0, max(-(over + bob), 0)))
    return canvas, pad


def _falls(pose: Pose) -> float:
    """How far down the hand of ``pose`` is about its shoulder: degrees under the horizon."""

    root = shoulder(pose)
    return math.degrees(math.atan2(pose.hand[1] - root[1], max(abs(pose.hand[0] - root[0]), 1.0)))


def swung(
    pose: Pose, amount: float, *, held: bool = False, tilt: float = 0.0, rest: Pose | None = None,
) -> Pose:
    """``pose`` when its gesture is told as far as ``amount``: the arm on its way up from the
    side of the body, or down to it again. ``held``: there is a thing in it, which swings less.
    ``tilt``: degrees it is held lower than drawn once it is up. ``rest``: the resting pose; when
    its own arm is held out too, the arm comes down to where that one is and no lower."""

    share = min(max((amount - STARTED) / (RAISED - STARTED), 0.0), 1.0)
    share *= share * (3 - 2 * share)
    if rest is not None and rest.arm is not None and rest.arm.any():
        drop = min(max(_falls(rest) - _falls(pose), -_DROP_MOST), _DROP_MOST)
    else:
        drop = max(min(90.0 - _falls(pose), _DROP_HELD if held else _DROP_MOST), 0.0)
    return turned(pose, tilt + (1 - share) * (drop - tilt))


def waving(poses: Mapping[str, Pose], seconds: float, amount: float) -> Pose:
    """The waving pose now: the drawn hand goes to and fro over its own elbow (the sleeve gives
    way a little, the shoulder not at all). Two drawn ones take turns only when the first has
    no arm to swing: swapped, the hand jumps."""

    beat = math.sin(2 * math.pi * _BEATS * seconds) * min(1.0, amount)
    pose = poses["wave"]
    if pose.arm is None:
        return poses["wave_back"] if beat < 0 and "wave_back" in poses else pose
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
    middling = (1 - _INWARD) / 2
    beat = ahead * (middling * min(1.0, amount) + (1 - middling) * beat)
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
    return Pose(canvas, pose.legs + pad, hand, moved[..., 3] > 0)


__all__ = ["DRAWN", "NAMES", "RAISED", "SHOWS", "STARTED", "Pose", "fitted", "in_a_step",
           "made_whole", "picks_standing", "reached", "shoulder", "shown_for", "swung", "turned",
           "usable", "walking_with", "waving"]
