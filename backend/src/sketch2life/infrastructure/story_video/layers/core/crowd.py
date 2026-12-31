"""A group drawn on one picture (the pupils of a class) stands there alive.

The figures of the group are told apart by the empty columns between them, whatever is drawn; each
leans and breathes in its own time over its own feet. A picture with no empty column in it moves
as the one figure it is.
"""

from __future__ import annotations

import math
from typing import Final

import numpy as np
from PIL import Image

_LEAN: Final = 0.035  # of its height: how far a head goes to either side
_RISE: Final = 0.018  # ... and how much it grows as it breathes in
_LEAN_SECONDS: Final = 2.6
_RISE_SECONDS: Final = 1.7
_THIN: Final = 0.04  # of the picture's width: a narrower piece belongs to the figure beside it


def figures(picture: Image.Image) -> list[tuple[int, int]]:
    """The columns each figure of the group stands in, left to right."""

    filled = np.asarray(picture.getchannel("A")).max(axis=0) > 24
    edges = np.flatnonzero(np.diff(np.concatenate(([False], filled, [False])).astype(np.int8)))
    runs: list[tuple[int, int]] = []
    for first, last in zip(edges[::2].tolist(), edges[1::2].tolist(), strict=True):
        if runs and min(last - first, runs[-1][1] - runs[-1][0]) < _THIN * picture.width:
            runs[-1] = (runs[-1][0], last)
        else:
            runs.append((first, last))
    return runs


def alive(picture: Image.Image, seconds: float) -> tuple[Image.Image, tuple[int, int]]:
    """The group at this moment, and how far its picture reaches past the old one to the left
    and above."""

    source = picture.convert("RGBA")
    high = source.height
    side, over = math.ceil(_LEAN * high) + 2, math.ceil(_RISE * high) + 1
    shown = Image.new("RGBA", (source.width + 2 * side, high + over))
    for index, (first, last) in enumerate(figures(source)):
        turn = index * 2.4
        lean = _LEAN * math.sin(2 * math.pi * seconds / _LEAN_SECONDS + turn)
        rise = 1.0 + _RISE * (0.5 + 0.5 * math.sin(2 * math.pi * seconds / _RISE_SECONDS + turn))
        cell = Image.new("RGBA", (last - first + 2 * side, high + over))
        cell.paste(source.crop((first, 0, last, high)), (side, over))
        floor = high + over
        # Each row is taken from where it leans to; the feet stay on their row and their place.
        cell = cell.transform(
            cell.size, Image.Transform.AFFINE,
            (1.0, lean, -lean * floor, 0.0, 1 / rise, floor - floor / rise),
            resample=Image.Resampling.BICUBIC,
        )
        shown.alpha_composite(cell, (first, 0))
    return shown, (side, over)


__all__ = ["alive", "figures"]
