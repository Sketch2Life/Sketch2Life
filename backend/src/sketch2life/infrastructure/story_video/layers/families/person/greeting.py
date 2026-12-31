"""The greeting of a person turned to us: its sheet's own front figure with one hand up.

A states sheet draws the person from the front, waving. That figure is found by its form (the head
of the front view, with one arm out above its shoulder that the other side has not), brought to the size of the front view by the body alone (the hand over the head
adds no height to it), and its raised arm is told apart so the hand can beat. A figure that is no
such drawing gives nothing: the person then greets as before.
"""

from __future__ import annotations

from typing import Final

import numpy as np
from PIL import Image, ImageFilter

from sketch2life.infrastructure.story_video.layers.families.person.poses import Pose

_INK: Final = 96  # alpha of a drawn pixel
_FEET: Final = 0.06  # of the height: the lowest rows, where only shoes are
_NEAR: Final = 0.02  # of the height: strokes of both sides lie this near each other
_ARM: Final = 0.004  # of the height squared: less out of one side is no arm
_UP: Final = 0.4  # of the height: an arm held up begins above this
_SAME: Final = 0.85  # of both heads laid over each other: less is another view of it
_HEAD: Final = 0.3  # of the height: the head, with what is worn on it
_TIP: Final = 0.05  # of the height: how much of the arm's end is its hand
_ABOUT: Final = 0.12  # of the height: how far to each side of the middle the neck is looked for
_NECK: Final = (0.15, 0.5)  # of the height, from the top: between these the neck is
_NARROW: Final = 0.8  # of the usual width there: wider is no neck
_HAT: Final = 0.12  # the neck may ask for this much another size than the whole body does
_PAPER: Final = (244, 243, 240)  # white clothes inside a broken outline, as in the other views


def _solid(figure: Image.Image) -> np.ndarray:
    return np.asarray(figure.getchannel("A")) > _INK


def _grown(mask: np.ndarray, reach: int) -> np.ndarray:
    size = 2 * max(1, reach) + 1
    return np.asarray(Image.fromarray(mask.astype(np.uint8) * 255).filter(
        ImageFilter.MaxFilter(size))) > 0


def _stands(solid: np.ndarray) -> tuple[float, int, int] | None:
    """The column the feet stand about, and the rows of the body over them (its top, its soles)."""

    rows = np.flatnonzero(solid.any(axis=1))
    if not len(rows):
        return None
    sole = int(rows[-1])
    high = sole - int(rows[0]) + 1
    feet = np.flatnonzero(solid[sole - max(1, round(_FEET * high)) : sole + 1].any(axis=0))
    over = np.flatnonzero(solid[:, feet[0] : feet[-1] + 1].any(axis=1))
    return (float(feet[0]) + float(feet[-1])) / 2, int(over[0]), sole


def _pieces(mask: np.ndarray) -> list[np.ndarray]:
    """The pieces of ``mask`` that hang together, the biggest first."""

    left, found = mask.copy(), []
    while left.any():
        seed = np.zeros_like(left)
        seed.ravel()[int(np.argmax(left))] = True
        while True:
            wider = _grown(seed, 3) & left
            if (wider == seed).all():
                break
            seed = wider
        left &= ~seed
        found.append(seed)
    return sorted(found, key=lambda piece: -int(piece.sum()))


def _raised(solid: np.ndarray, middle: float, top: int, sole: int) -> np.ndarray | None:
    """The arm one side holds up and the other has not: what is drawn there and not across the
    middle of the body, the piece of it that is highest."""

    high = sole - top + 1
    columns = np.clip(np.rint(2 * middle - np.arange(solid.shape[1])).astype(int),
                      0, solid.shape[1] - 1)
    across = solid[:, columns]
    across[:, (2 * middle - np.arange(solid.shape[1]) < 0)
           | (2 * middle - np.arange(solid.shape[1]) > solid.shape[1] - 1)] = False
    alone = solid & ~_grown(across, round(_NEAR * high))
    arms = [piece for piece in _pieces(alone) if piece.sum() >= _ARM * high * high]
    if not arms:
        return None
    arm = min(arms, key=lambda piece: float(np.nonzero(piece)[0].mean()))
    if int(np.flatnonzero(arm.any(axis=1))[0]) > top + _UP * high:
        return None
    return arm


def _neck(solid: np.ndarray, at: tuple[float, int, int]) -> int | None:
    """The row of the neck: where the figure is narrowest about its middle between its head and
    its chest. ``None`` when nothing there is narrow (a head sunk into the shoulders)."""

    middle, top, sole = at
    high = sole - top + 1
    near = round(_ABOUT * high)
    left, right = max(0, round(middle) - near), round(middle) + near + 1
    first, last = top + round(_NECK[0] * high), top + round(_NECK[1] * high)
    wide = solid[first:last, left:right].sum(axis=1)
    if not len(wide) or wide.min() > _NARROW * np.median(wide):
        return None
    narrow = np.flatnonzero(wide <= wide.min() + 2)
    return first + int(narrow[len(narrow) // 2])


def _sized(figure: Image.Image, front: Image.Image) -> Image.Image | None:
    """``figure`` cut to what is drawn, as big as ``front``: its body as high, and, where both
    have a neck, the neck as high over the soles (a hat is not drawn the same height twice)."""

    drawn = figure.crop(figure.getbbox() or (0, 0, 1, 1))
    one, other = _stands(_solid(drawn)), _stands(_solid(front))
    if one is None or other is None or one[2] <= one[1]:
        return None
    scale = (other[2] - other[1]) / (one[2] - one[1])
    mine, theirs = _neck(_solid(drawn), one), _neck(_solid(front), other)
    if mine is not None and theirs is not None and one[2] > mine:
        by_neck = (other[2] - theirs) / (one[2] - mine)
        if abs(by_neck / scale - 1) <= _HAT:
            scale = by_neck
    return drawn.resize((max(1, round(drawn.width * scale)), max(1, round(drawn.height * scale))),
                        Image.Resampling.LANCZOS)


def _head(solid: np.ndarray, arm: np.ndarray | None = None) -> tuple[np.ndarray, float]:
    """The head of a figure, without its raised ``arm``, and the column it is drawn about."""

    rows = np.flatnonzero(solid.any(axis=1))
    top, high = int(rows[0]), int(rows[-1]) - int(rows[0]) + 1
    part = solid if arm is None else solid & ~_grown(arm, 2)
    part = part[top : top + max(1, round(_HEAD * high))]
    columns = np.nonzero(part)[1]
    return part, float(columns.mean()) if len(columns) else 0.0


def _alike(one: tuple[np.ndarray, float], other: tuple[np.ndarray, float]) -> float:
    """How much of two heads, laid over each other, is drawn in both."""

    shared = either = 0
    for mine, theirs in zip(one[0], other[0], strict=False):
        left = np.rint(np.flatnonzero(mine) - one[1])
        right = np.rint(np.flatnonzero(theirs) - other[1])
        both = len(np.intersect1d(left, right))
        shared += both
        either += len(left) + len(right) - both
    return shared / either if either else 0.0


def _same_view(solid: np.ndarray, arm: np.ndarray, front: np.ndarray,
               side: np.ndarray | None) -> bool:
    """Is the figure's head the head of ``front``, and more so than that of ``side``? The body
    tells nothing: its arms and legs stand otherwise in every drawing."""

    head = _head(solid, arm)
    like = _alike(head, _head(front))
    return like >= _SAME and (side is None or like > _alike(head, _head(side)))


def _whole(figure: Image.Image, at: tuple[float, int, int], front: Image.Image) -> Image.Image:
    """``figure`` with the holes in its clothes closed where ``front`` is whole: white cloth
    inside a broken outline is cut away as paper, and the gap beside a raised arm is none."""

    stood = _stands(_solid(front))
    if stood is None:
        return figure
    body = Image.new("L", figure.size, 0)
    body.paste(front.getchannel("A").point(lambda value: 255 if value > _INK else 0),
               (round(at[0] - stood[0]), at[2] - stood[2]))
    alpha = figure.getchannel("A")
    gained = Image.fromarray(
        ((np.asarray(body) > 0) & (np.asarray(alpha) <= _INK)).astype(np.uint8) * 255)
    # Only what the figure's own strokes close in: paper at its edge stays cut away.
    shut = Image.fromarray(_solid(figure).astype(np.uint8) * 255).filter(
        ImageFilter.MaxFilter(15)).filter(ImageFilter.MinFilter(15))
    gained = Image.fromarray(
        ((np.asarray(gained) > 0) & (np.asarray(shut) > 0)).astype(np.uint8) * 255)
    shown = Image.composite(
        Image.new("RGB", figure.size, _PAPER), figure.convert("RGB"), gained).convert("RGBA")
    shown.putalpha(Image.fromarray(np.maximum(np.asarray(alpha), np.asarray(gained))))
    return shown


def _centred(figure: Image.Image, middle: float, aside: float) -> Image.Image:
    """``figure`` with room beside it, so that it stands ``aside`` of the middle of its picture
    as the front view does: the arm held out to one side does not push the body aside."""

    spare = round(figure.width - 2 * (middle - aside))
    whole = Image.new("RGBA", (figure.width + abs(spare), figure.height))
    whole.paste(figure, (max(spare, 0), 0))
    return whole


def fitted(
    figure: Image.Image, front: Image.Image, side: Image.Image | None = None,
) -> Image.Image | None:
    """The sheet's waving ``figure`` at the size of the ``front`` view it takes over from, or
    ``None`` when it is not that view of the person with a hand up (a head more like the one of
    its ``side`` view is that view waving)."""

    sized = _sized(figure.convert("RGBA"), front)
    if sized is None:
        return None
    solid = _solid(sized)
    at = _stands(solid)
    if at is None:
        return None
    arm = _raised(solid, *at)
    if arm is None or not _same_view(
            solid, arm, _solid(front), None if side is None else _solid(side)):
        return None
    stood = _stands(_solid(front))
    aside = 0.0 if stood is None else stood[0] - front.width / 2
    return _centred(_whole(sized, at, front), at[0], aside)


def pose(figure: Image.Image) -> Pose | None:
    """``figure`` (as ``fitted`` gives it) as a pose whose raised arm can beat."""

    solid = _solid(figure)
    at = _stands(solid)
    arm = None if at is None else _raised(solid, *at)
    if at is None or arm is None:
        return None
    arm = arm | (_grown(arm, 2) & ~solid)  # its soft edge goes with it
    ys, xs = np.nonzero(arm)
    tip = ys <= ys.min() + _TIP * figure.height
    return Pose(figure, at[0], (float(xs[tip].mean()), float(ys[tip].mean())), arm)


__all__ = ["fitted", "pose"]
