"""A character sheet on plain white, cut into its figures.

The image model draws a grid of the same character (turnaround, states, walk frames). It does not
keep exactly to the grid, so each split is moved to the emptiest line near where it should be.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

import numpy as np
from PIL import Image

_INK: Final = 232  # a pixel with a channel below this is drawn
_PLAY: Final = 0.3  # of a cell: how far a split may move from where the grid puts it
_UPPER: Final = 0.6  # of a figure's height: what holds still while the legs step
_BOB: Final = 0.2  # of how much the drawn walk frames differ in height, what is kept
_REPEAT: Final = 0.8  # how alike the feet of the two steps may be before one is a copy
_FAR_COLOUR: Final = 60  # a pixel of another colour, not of another crayon stroke
_RECOLOURED: Final = 0.2  # share of the feet in another colour when the other leg is in front


def _splits(ink: np.ndarray, count: int) -> list[int]:
    """Where ``count`` cells part along one direction, from the drawn pixels per line."""

    size = len(ink)
    found = [0]
    for at in range(1, count):
        middle, play = size * at / count, size / count * _PLAY
        low, high = int(middle - play), int(middle + play)
        window = ink[low:high]
        empty = np.flatnonzero(window == window.min())
        found.append(low + int(min(empty, key=lambda line: abs(low + line - middle))))
    return [*found, size]


def cells(
    sheet: Image.Image, rows: int, columns: int,
    mask_of: Callable[[Image.Image], Image.Image | None],
) -> list[Image.Image] | None:
    """The figures in reading order, each cut to its outline; ``None`` if a cell is empty."""

    shown = sheet.convert("RGB")
    ink = np.asarray(shown).min(axis=2) < _INK
    found: list[Image.Image] = []
    down = _splits(ink.sum(axis=1), rows)
    for top, bottom in zip(down, down[1:], strict=False):
        across = _splits(ink[top:bottom].sum(axis=0), columns)
        for left, right in zip(across, across[1:], strict=False):
            cell = shown.crop((left, top, right, bottom))
            mask = mask_of(cell)
            box = None if mask is None else mask.getbbox()
            if mask is None or box is None:
                return None
            figure = cell.convert("RGBA")
            figure.putalpha(mask)
            found.append(figure.crop(box))
    return found


def steadied(figures: list[Image.Image]) -> list[Image.Image]:
    """The walk frames brought close to one height. The model draws the same body taller in one
    frame than in the next, which played on the ground line looks like it swells and shrinks."""

    usual = float(np.median([figure.height for figure in figures]))
    found = []
    for figure in figures:
        height = max(1, round(usual + (figure.height - usual) * _BOB))
        found.append(figure.resize((figure.width, height), Image.Resampling.LANCZOS))
    return found


def repeats(figures: list[Image.Image]) -> bool:
    """Whether the second half of the aligned walk frames draws the feet of the first again,
    which plays as a cycle of half as many poses. Seen from the side the other leg makes much
    the same outline, so a step is a copy only when its colours are the same too."""

    half = len(figures) // 2
    feet = [np.asarray(figure.convert("RGBA").resize((128, 128)), np.int16)[96:] for figure in figures]
    alike, changed = [], []
    for one, other in zip(feet[:half], feet[half:], strict=True):
        first, second = one[..., 3] > 127, other[..., 3] > 127
        both = first & second
        alike.append(both.sum() / max(1, (first | second).sum()))
        recoloured = np.abs(one[..., :3] - other[..., :3]).max(axis=-1) > _FAR_COLOUR
        changed.append(recoloured[both].mean() if both.any() else 0.0)
    return float(np.mean(alike)) >= _REPEAT and float(np.mean(changed)) < _RECOLOURED


def aligned(figures: list[Image.Image]) -> list[Image.Image]:
    """The figures on canvases of one size: feet on the bottom edge and the upper body in the
    same place, so that played one after another nothing jumps."""

    centres = []
    for figure in figures:
        alpha = np.asarray(figure.getchannel("A"), np.float64)
        weight = alpha[: max(1, round(alpha.shape[0] * _UPPER))].sum(axis=0)
        total = weight.sum()
        centres.append(
            figure.width / 2 if total == 0
            else float((weight * np.arange(figure.width)).sum() / total)
        )
    half = max(max(c, f.width - c) for c, f in zip(centres, figures, strict=True))
    size = (int(2 * half) + 2, max(figure.height for figure in figures))
    placed = []
    for centre, figure in zip(centres, figures, strict=True):
        canvas = Image.new("RGBA", size)
        canvas.paste(figure, (round(size[0] / 2 - centre), size[1] - figure.height))
        placed.append(canvas)
    return placed


__all__ = ["aligned", "cells", "repeats", "steadied"]
