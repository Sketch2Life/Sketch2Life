"""The drawn walk of a person: the eight figures of its walk sheet, played by the ground it covers.

The sheet draws two steps in two rows of four (contact, down, passing, up), facing left, arms and
all. A sheet whose legs never part, or that is not eight whole figures, is not played: the walk is
then worked out by code as before. A figure that stands is not of this sheet: it is the drawn
standing figure, left as it is.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from PIL import Image

COUNT: Final = 8
PASSING: Final = (2, 6)  # the frames in which the legs pass: nearest to standing
SETTLING: Final = 0.35  # of its pace: slower than this it is setting off or coming to a stop
GOING: Final = 0.06  # of its pace: slower than this it stands
_INK: Final = 96  # alpha of a drawn pixel
_FEET: Final = 0.12  # of the height: the lowest rows, where the shoes are
_HEAD: Final = 0.2  # of the height: the highest rows, where the head is
_ALIKE: Final = (0.85, 1.15)  # how far a figure's height may be from the usual one
_APART: Final = 0.22  # of the height: the feet of a long stride are at least this far apart
_WIDE: Final = 2  # so many frames at least show such a stride
_STEP: Final = (0.24, 0.5)  # of the height: the shortest and longest step that is believed
_ARMS: Final = (0.4, 0.72)  # of the height from the top: where the forward hand is
_TIP: Final = 0.05  # of the height: how much of the forward arm's end is its hand


@dataclass(frozen=True)
class Steps:
    """A usable walk sheet: its figures as cut, and how long one step is, of the height."""

    figures: tuple[Image.Image, ...]
    step: float


@dataclass(frozen=True)
class Frame:
    """One figure at the size it is shown: where its head and its forward hand are."""

    picture: Image.Image
    head: float
    hand: tuple[float, float]


def _solid(figure: Image.Image) -> np.ndarray:
    return np.asarray(figure.getchannel("A")) > _INK


def _parted(solid: np.ndarray) -> float:
    """How far apart the middles of the two feet are, of the height (0: they stand together)."""

    height = solid.shape[0]
    columns = np.flatnonzero(solid[round(height * (1 - _FEET)):].any(axis=0))
    if len(columns) < 2:
        return 0.0
    gaps = np.diff(columns)
    at = int(gaps.argmax())
    if gaps[at] < 0.03 * height:
        return 0.0
    left, right = columns[: at + 1], columns[at + 1:]
    apart = float((right[0] + right[-1]) - (left[0] + left[-1]))
    return apart / (2 * float(height))


def head_at(figure: Image.Image) -> float:
    """Where the head is across ``figure`` (an RGBA picture cut to its outline)."""

    columns = np.nonzero(_solid(figure)[: max(1, round(_HEAD * figure.height))])[1]
    return float(columns.mean()) if len(columns) else figure.width / 2


def usable(figures: Sequence[Image.Image]) -> Steps | None:
    """The walk of a sheet's figures, or ``None`` when it is no good walk: eight figures of one
    size, their legs well apart in the long strides and closer as they pass."""

    if len(figures) != COUNT:
        return None
    usual = float(np.median([figure.height for figure in figures]))
    if any(not _ALIKE[0] * usual <= figure.height <= _ALIKE[1] * usual for figure in figures):
        return None
    parted = [_parted(_solid(figure)) for figure in figures]
    strides = sorted((apart for apart in parted if apart >= _APART), reverse=True)
    if len(strides) < _WIDE or max(parted[at] for at in PASSING) >= strides[0]:
        return None
    # Each row has to hold a long stride: one row alone is a single step, then a glide.
    half = COUNT // 2
    if min(max(parted[:half]), max(parted[half:])) < _APART:
        return None
    step = float(np.median(strides[:4]))
    return Steps(tuple(figures), min(max(step, _STEP[0]), _STEP[1]))


def fitted(steps: Steps, tall: float, mirrored: bool) -> tuple[Frame, ...]:
    """The frames for a figure that stands ``tall`` pixels high (``mirrored``: it faces right).
    The tallest of them is as tall as it stands, so a low frame of the walk stays a little lower."""

    scale = tall / max(figure.height for figure in steps.figures)
    found = []
    for figure in steps.figures:
        size = (max(1, round(figure.width * scale)), max(1, round(figure.height * scale)))
        shown = figure.convert("RGBA").resize(size, Image.Resampling.LANCZOS)
        head = head_at(shown)
        solid = _solid(shown)
        top, bottom = (round(share * size[1]) for share in _ARMS)
        ys, xs = np.nonzero(solid[top:bottom])
        hand = (head, 0.55 * size[1])
        if len(xs):
            tip = xs <= xs.min() + _TIP * size[1]
            hand = float(xs[tip].mean()), top + float(ys[tip].mean())
        if mirrored:
            shown = shown.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            head, hand = size[0] - head, (size[0] - hand[0], hand[1])
        found.append(Frame(shown, head, hand))
    return tuple(found)


def at(gone: float, cycle: float, going: float) -> int:
    """The frame to show after ``gone`` of the ground, two steps being ``cycle`` long. As it sets
    off and comes to a stop its feet pass each other: no wide stride snaps to a standing figure."""

    turns = gone / max(cycle, 1e-6)
    index = int(turns * COUNT) % COUNT
    if going < SETTLING:
        return PASSING[0] if index < COUNT // 2 else PASSING[1]
    return index


__all__ = ["COUNT", "GOING", "PASSING", "SETTLING", "Frame", "Steps", "at", "fitted", "head_at",
           "usable"]
