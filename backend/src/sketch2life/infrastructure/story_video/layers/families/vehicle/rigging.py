"""What a vessel carries above its hull: the place a word for it (a sail) points at.

A part finder knows no sail or mast, so a word for one has no found box. A drawn boat's hull is
its broad low band; above it the sail is the broadest drawn mass, and the thin mast and a small
flag at its top are not. The point is taken from the silhouette, not from which boat it is.
"""

from __future__ import annotations

from typing import Final

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

_HULL_SHARE: Final = 0.6  # a row at least this share of the widest low row belongs to the hull
_THIN: Final = 0.04  # of the subject's width: thinner strokes (a mast, a rope) are not the sail
_LOOK: Final = 160  # pixels: the pieces are told apart at this size


def above_hull_point(alpha: Image.Image) -> tuple[float, float] | None:
    """The middle of the broadest drawn mass above a vessel's hull, in shares of ``alpha``'s
    size, or ``None`` when nothing broad stands above the hull."""

    solid = alpha.point(lambda value: 255 if value > 128 else 0)
    width, height = solid.size
    if width < 8 or height < 8:
        return None
    drawn = np.asarray(solid) > 0
    rows = drawn.sum(axis=1)
    widest = int(rows[height // 2:].max(initial=0))
    if widest == 0:
        return None
    hull = next(
        (y for y in range(height // 2, height) if rows[y] >= _HULL_SHARE * widest), height,
    )
    # Up from the widest low row while the rows stay hull-wide: the top of the hull.
    while hull > 0 and rows[hull - 1] >= _HULL_SHARE * widest:
        hull -= 1
    if hull < height * 0.15:
        return None
    size = max(3, round(width * _THIN)) | 1
    broad = solid.crop((0, 0, width, hull)).filter(ImageFilter.MinFilter(size))
    piece = _largest(broad)
    if piece is None:
        return None
    return piece[0] / width, piece[1] / height


def _largest(mask: Image.Image) -> tuple[float, float] | None:
    """The middle of the largest joined piece of ``mask``: two sails either side of a mast are
    two pieces once the mast is thinned away, and the word points at the main one."""

    scale = min(1.0, _LOOK / max(mask.size))
    small = mask.resize(
        (max(1, round(mask.width * scale)), max(1, round(mask.height * scale))),
        Image.Resampling.NEAREST,
    ).point(lambda value: 255 if value > 128 else 0)
    best: tuple[int, float, float] | None = None
    shade = 1
    while True:
        found = np.argwhere(np.asarray(small) == 255)
        if found.size == 0 or shade > 250:
            break
        y, x = (int(v) for v in found[0])
        ImageDraw.floodfill(small, (x, y), shade)
        ys, xs = np.nonzero(np.asarray(small) == shade)
        if best is None or xs.size > best[0]:
            best = (xs.size, float(xs.mean()), float(ys.mean()))
        shade += 1
    if best is None:
        return None
    return (best[1] + 0.5) / scale, (best[2] + 0.5) / scale
