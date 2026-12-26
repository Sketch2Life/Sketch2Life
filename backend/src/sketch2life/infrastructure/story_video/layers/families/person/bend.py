"""The drawn poses of a person bending down, cut from the bend band of its character board.

The board of a person whose story has it bend down (to pick a flower, to pick something up)
holds one band more: three figures in side view facing left, standing, half bent and crouched
with a hand near the ground. Code can only tip a still drawing over from the hip, which reads as
a stiff body falling forward. So these drawn poses are shown while it bends: standing, half
bent, crouched, half bent, standing. A band that is missing, or that does not hold three such
figures, is not used and the lean from the hip is kept.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.sheet import cells

# The words that tell of a person bending down, as whole words of the casefolded text.
_TOLD: Final = re.compile(r"(?<!\w)(cúi|hái|nhặt|khuỵu|ngồi xuống)(?!\w)")
# Of a bending told (0-1, eased in and out): the half-bent figure is shown from ``HALF`` and the
# crouched one from ``LOW``. They leave the half-bent pose about a quarter of a second on the way
# down and on the way up, long enough to be seen as a pose of its own.
HALF: Final = 0.08
LOW: Final = 0.88
SOLE: Final = 0.035  # of the standing height: the rows the shoes stand in
_INK: Final = 232  # a pixel with a channel below this is drawn (as ``core.sheet``)
_LOWER: Final = (0.97, 0.92)  # a pose is at most this share of the one before it in height
_LEAST: Final = 0.3  # of the standing figure: a crouched one is never lower than this
_GROUND: Final = 0.1  # of the band's height, over its lowest ink: where a ground mark lies
_GROUND_WIDE: Final = 0.45  # of the band's width under such a mark: it is no part of a figure
_DARK: Final = 120  # every channel under this: the black of a shoe, never a pale ground mark
_TINT: Final = 50  # more than this between the channels: a colour of the figure (skin, cloth)
_JOINED: Final = 0.04  # of the standing height: shoes this near each other are one pair
_AHEAD: Final = 0.02  # of the standing height: the hand is at least this far before the shoes
_TIP: Final = 0.05  # of the standing height: the lowest part of the arm, which is the hand


def told(text: str) -> bool:
    """Whether the words tell of a person bending down."""

    return bool(_TOLD.search(unicodedata.normalize("NFC", text).casefold()))


def groundless(sheet: Image.Image) -> Image.Image:
    """``sheet`` without the pale line or smear of ground that a board may draw under the feet
    of crouching figures, though it is asked for none. In the lowest rows of the band, what is
    neither dark (a shoe) nor coloured (skin, cloth) is paper, when such marks run on under
    most of the band's width: the figures' own shoes never do."""

    shown = np.asarray(sheet.convert("RGB")).astype(np.int16)
    high, low = shown.max(axis=2), shown.min(axis=2)
    ink = low < _INK
    rows = np.flatnonzero(ink.any(axis=1))
    if not len(rows):
        return sheet
    top = max(0, int(rows[-1] - _GROUND * (rows[-1] - rows[0] + 1)))
    pale = ink & ~((high < _DARK) | (high - low > _TINT))
    pale[:top] = False
    if pale.any(axis=0).mean() < _GROUND_WIDE:
        return sheet
    cleaned = np.asarray(sheet.convert("RGB")).copy()
    cleaned[pale] = 255
    return Image.fromarray(cleaned, "RGB")


def figures(
    sheet: Image.Image, mask_of: Callable[[Image.Image], Image.Image | None],
) -> list[Image.Image] | None:
    """The three figures of a bend band (standing, half bent, crouched), each cut to its
    outline, or ``None`` when the band does not hold them: each must be lower than the one
    before it, as a body that bends is."""

    cut = cells(groundless(sheet), 1, 3, mask_of)
    if cut is None or len(cut) != 3:
        return None
    stand, half, low = (figure.height for figure in cut)
    if half > _LOWER[0] * stand or low > _LOWER[1] * half or low < _LEAST * stand:
        return None
    return cut


@dataclass(frozen=True)
class Pose:
    """One drawn pose of bending, at the size of the figure it stands in for and facing as it
    does: the picture, where the middle of its shoes is across it, and its reaching hand."""

    picture: Image.Image
    feet: float
    hand: tuple[float, float]


def poses(cut: Sequence[Image.Image], tall: float, mirrored: bool) -> tuple[Pose, Pose] | None:
    """The half-bent and the crouched pose for a figure that stands ``tall`` pixels high, from
    the three figures of its bend band (which face left; ``mirrored`` for one that faces
    right), or ``None`` when no shoes are found to stand them on."""

    if len(cut) != 3 or tall < 8:
        return None
    scale = tall / max(1, cut[0].height)
    found: list[Pose] = []
    for figure in cut[1:]:
        size = (max(1, round(figure.width * scale)), max(1, round(figure.height * scale)))
        shown = figure.convert("RGBA").resize(size, Image.Resampling.LANCZOS)
        solid = np.asarray(shown.getchannel("A")) > 96
        shoes = _shoes(solid, tall)
        if shoes is None:
            return None
        feet = (shoes[0] + shoes[1]) / 2
        hand = _hand(solid, shoes[0], tall)
        if mirrored:
            shown = shown.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            feet, hand = size[0] - feet, (size[0] - hand[0], hand[1])
        found.append(Pose(shown, feet, hand))
    return found[0], found[1]


def _shoes(solid: np.ndarray, tall: float) -> tuple[float, float] | None:
    """The left and right edge of the shoes: the widest stand of ink in the lowest rows. A hand
    that comes down near the ground stands apart from them and is not taken with them."""

    rows = max(2, round(SOLE * tall))
    filled = solid[-rows:].sum(axis=0)
    columns = np.flatnonzero(filled)
    if not len(columns):
        return None
    gap = max(2, round(_JOINED * tall))
    runs: list[list[int]] = [[int(columns[0]), int(columns[0])]]
    for column in columns[1:]:
        if column - runs[-1][1] <= gap:
            runs[-1][1] = int(column)
        else:
            runs.append([int(column), int(column)])
    left, right = max(runs, key=lambda run: int(filled[run[0]: run[1] + 1].sum()))
    return float(left), float(right + 1)


def _hand(solid: np.ndarray, toe: float, tall: float) -> tuple[float, float]:
    """The reaching hand of a figure that faces left: the lowest of what is drawn before its
    shoes (the arm that goes down), or a place before the knees when nothing is."""

    before = solid[:, : max(0, round(toe - _AHEAD * tall))]
    ys, xs = np.nonzero(before)
    if not len(ys):
        return max(0.0, toe - 0.1 * tall), solid.shape[0] - 0.3 * tall
    lowest = int(ys.max())
    tip = ys >= lowest - _TIP * tall
    return float(xs[tip].mean()), float(ys[tip].mean())


__all__ = ["HALF", "LOW", "Pose", "SOLE", "figures", "groundless", "poses", "told"]
