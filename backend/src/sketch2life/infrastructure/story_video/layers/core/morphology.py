"""Square max and min filters of an ``L`` mask, pixel for pixel as Pillow's rank filters.

Pillow ranks every ``size`` by ``size`` window one pixel at a time; on the masks drawn for each
frame that was half of a scene's drawing time. A square window splits into a run along each side,
and a run doubles in a few whole-array steps.
"""

from __future__ import annotations

import numpy as np
from PIL import Image


def _run(values: np.ndarray, size: int, pick: np.ufunc) -> np.ndarray:
    """``pick`` over every ``size`` rows, the edge rows repeated; as many rows as came in."""

    half = size // 2
    out = np.pad(values, ((half, half), (0, 0)), mode="edge")
    have = 1
    while have * 2 <= size:
        out = pick(out[:-have], out[have:])
        have *= 2
    return out if have == size else pick(out[: have - size], out[size - have:])


def _square(mask: Image.Image, size: int, pick: np.ufunc) -> Image.Image:
    if mask.mode != "L" or size % 2 != 1:
        raise ValueError("an L mask and an odd size are needed")
    rows = _run(np.asarray(mask), size, pick)
    return Image.fromarray(_run(rows.T, size, pick).T.copy())


def grown(mask: Image.Image, size: int) -> Image.Image:
    """``mask.filter(ImageFilter.MaxFilter(size))``."""

    return _square(mask, size, np.maximum)


def shrunk(mask: Image.Image, size: int) -> Image.Image:
    """``mask.filter(ImageFilter.MinFilter(size))``."""

    return _square(mask, size, np.minimum)
