"""Where a plane's two wings are on its own drawing, for the labels that point at them.

The part boxes of the script were found on the child's picture; the plane shown is the drawing
the sheet made of it, and the wings are not where the child's were. The fixed joints of the shown
drawing say where the near wing is; the far wing is the bump above the fuselage that is not the
tail fin.
"""

from __future__ import annotations

from typing import Final

import numpy as np
from PIL import Image

from sketch2life.domain.layer_scene import Box

_BUMP: Final = 0.06  # of the plane's height: how far above the fuselage's top a bump rises
_TAIL: Final = 0.25  # of the plane's length: this end is the tail fin's, not a wing's
_PAD: Final = 0.03  # of the plane's width, round the box of a wing


def wing_boxes(
    picture: Image.Image, at: dict[str, tuple[float, float]] | None,
) -> tuple[Box, ...]:
    """The boxes (shares of the picture) of the near wing and, if one shows, the far wing."""

    if not at or not all(name in at for name in ("nose", "tail_end", "wing_root", "wing_tip")):
        return ()
    width, height = picture.size
    root, tip = at["wing_root"], at["wing_tip"]
    pad = _PAD * width
    near: Box = (
        max(0.0, (min(root[0], tip[0]) - pad) / width),
        max(0.0, (min(root[1], tip[1]) - pad) / height),
        min(1.0, (max(root[0], tip[0]) + pad) / width),
        min(1.0, (max(root[1], tip[1]) + pad) / height),
    )
    found: list[Box] = [near]
    far = _far_wing(picture, at)
    if far is not None and not _overlap(near, far):
        found.append(far)
    return tuple(found)


def _overlap(one: Box, other: Box) -> bool:
    return not (one[2] < other[0] or other[2] < one[0] or one[3] < other[1] or other[3] < one[1])


def _far_wing(picture: Image.Image, at: dict[str, tuple[float, float]]) -> Box | None:
    solid = np.asarray(picture.convert("RGBA").getchannel("A")) > 40
    if not solid.any():
        return None
    height, width = solid.shape
    nose, tail = at["nose"][0], at["tail_end"][0]
    low, high = sorted((nose, tail))
    length = high - low
    if length <= 0:
        return None
    tail_side = 1.0 if tail > nose else -1.0
    first, last = max(0, int(low)), min(width, int(high) + 1)
    columns = np.arange(first, last)
    has = solid[:, first:last].any(0)
    tops = np.where(has, solid[:, first:last].argmax(0), height)
    middle = (columns - low) / length
    inner = has & (middle > 0.15) & (middle < 0.85)
    if inner.sum() < 8:
        return None
    ridge = float(np.median(tops[inner]))
    far_from_tail = (middle < 1.0 - _TAIL) if tail_side > 0 else (middle > _TAIL)
    bump = has & far_from_tail & (middle > 0.1) & (middle < 0.9) & (tops < ridge - _BUMP * height)
    if bump.sum() < 4:
        return None
    xs = columns[bump]
    return (
        float(xs.min()) / width,
        float(tops[bump].min()) / height,
        float(xs.max() + 1) / width,
        float(ridge) / height,
    )
