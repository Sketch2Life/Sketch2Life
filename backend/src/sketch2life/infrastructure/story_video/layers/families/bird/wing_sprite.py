"""A ground fowl's wing as its own rigid cut-out, for a flap that is seen from across the room.

The soft-skinned wing of ``auto_bird`` lies inside the body's outline, so a lifted wing shows only
as a band of strokes that slides over the torso. For a told flap the wing is drawn twice as a
rigid piece cut from the drawing itself (the wing's own strokes, with a crayon edge of the
drawing's own line colour round it): the near wing over the body and the far wing behind it, a
shade deeper and a little higher, so both wings rise above the back and beat together.

``WingSprite.pixels`` gives the pixels and their colours in the picture's frame; the rig turns them
about the wing's root with the body's pose and lays them down with its other pixels.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Final

import numpy as np

_CENTRE: Final = 0.42  # where the wing's middle lies along its axis, of its length
_LONG: Final = 0.66  # half the wing's length along its axis, of the axis length
_WIDE: Final = 0.85  # half the wing's width, of the wing's half-width from the skeleton
_RISE: Final = 1.0  # how far a beating wing is drawn up toward the back, of its half-width
_EDGE: Final = 2  # crayon edge width, in pixels
_FAR_LINE: Final = 0.22  # the far wing is the near one with this much of the line colour in it
_FEATHERS: Final = 4  # lobes in half a turn: the feather ends round the back of the wing
_NOTCH: Final = 0.2  # how deep the notch between two feather ends goes, of the wing's radius
_QUILL: Final = 0.5  # of the radius: from here out the feathers are parted by a line
_ROUND: Final = math.radians(112)  # so far round from the tip the feather ends go
_FAR_LIFT: Final = 0.06  # the far wing sits this much higher, of the bird's height
_FAR_TURN: Final = 0.22  # and is turned this much further up, in radians


@dataclass(frozen=True)
class WingSprite:
    xs: np.ndarray  # float32, the wing's pixels in the picture's frame
    ys: np.ndarray
    colour: np.ndarray  # uint8 RGBA, the near wing
    far_colour: np.ndarray  # uint8 RGBA, the far wing
    root: np.ndarray  # the shoulder the wing turns about: on the line of the back
    rise: float  # how far the wing is drawn up when it beats fully, in pixels
    far_shift: tuple[float, float]  # how the far wing sits against the near one (before turning)
    far_turn: float
    mask: np.ndarray  # bool, the wing's place in the picture's frame


def _ring(mask: np.ndarray, width: int) -> np.ndarray:
    """The band ``width`` pixels deep along the inside of ``mask``'s edge."""

    inner = mask.copy()
    for _ in range(width):
        padded = np.pad(inner, 1, constant_values=False)
        inner = (padded[1:-1, 1:-1] & padded[:-2, 1:-1] & padded[2:, 1:-1]
                 & padded[1:-1, :-2] & padded[1:-1, 2:])
    out: np.ndarray = mask & ~inner
    return out


def build(rgba: np.ndarray, root: np.ndarray, tip: np.ndarray, half: float,
          span: float, head_box: tuple[float, ...],
          tone: np.ndarray, shape: np.ndarray | None = None) -> WingSprite | None:
    """The wing cut from ``rgba`` (the picture as an array): an oval along root-tip with feather
    ends round its back, the drawing's own pixels inside it laid solid on
    the body's own ``tone`` (so no paper shows through) and a
    crayon edge round it. A wing drawn as one patch (``shape``) is
    cut along its own outline instead. ``None`` when the wing is too small to show."""

    height, width = rgba.shape[:2]
    axis = tip - root
    length = float(np.hypot(*axis))
    if length < 4 or half < 2:
        return None
    axis = axis / length
    grid_y, grid_x = np.mgrid[0:height, 0:width].astype(np.float32)
    along = (grid_x - root[0]) * axis[0] + (grid_y - root[1]) * axis[1]
    across = -(grid_x - root[0]) * axis[1] + (grid_y - root[1]) * axis[0]
    out, side = (along - _CENTRE * length) / (_LONG * length), across / (_WIDE * half)
    radius, turn = np.hypot(out, side), np.arctan2(side, out)
    behind = np.abs(turn) < _ROUND
    lobe = 1 - _NOTCH * (1 - np.abs(np.cos(_FEATHERS * turn)))
    oval = radius < np.where(behind, lobe, 1.0)
    x0, y0, x1, y1 = head_box
    oval &= ~((grid_x >= x0) & (grid_x <= x1) & (grid_y >= y0) & (grid_y <= y1))
    if shape is not None:
        oval = shape.copy()
    oval &= rgba[..., 3] > 8
    if oval.sum() < 40:
        return None
    ink = rgba[..., 3] > 8
    cols = rgba[ink][:, :3].astype(np.float32)
    dark = cols.sum(1)
    line = np.median(cols[dark <= np.percentile(dark, 12)], axis=0)  # the drawing's line colour
    colour = rgba.copy()
    alpha = rgba[..., 3:4].astype(np.float32) / 255.0
    solid = alpha * rgba[..., :3].astype(np.float32) + (1 - alpha) * tone[:3].astype(np.float32)
    colour[..., :3] = np.clip(np.rint(solid), 0, 255).astype(np.uint8)
    colour[..., 3] = np.where(oval, 255, 0)
    edge = _ring(oval, _EDGE) if shape is None else np.zeros_like(oval)
    # A crayon line from each notch up into the wing parts one feather from the next.
    notch = np.pi / (2 * _FEATHERS)
    aside = np.abs((turn / notch + 1) % 2 - 0) * notch
    aside = np.minimum(aside, 2 * notch - aside) * radius * _WIDE * half
    if shape is None:
        edge |= oval & behind & (radius > _QUILL) & (aside < _EDGE / 2)
    colour[edge, :3] = line.astype(np.uint8)
    # The wing turns about its own front end (the shoulder), so a lifted wing stays joined to the
    # body there and its tip swings up over the back; it is drawn up a little toward the back.
    shoulder = root + 0.1 * length * axis
    ys, xs = np.nonzero(oval)
    near = colour[ys, xs]
    far = near.copy()
    far[:, :3] = ((1 - _FAR_LINE) * far[:, :3] + _FAR_LINE * line).astype(np.uint8)
    return WingSprite(
        xs.astype(np.float32), ys.astype(np.float32), near, far, shoulder,
        _RISE * half,
        (0.03 * span, -_FAR_LIFT * span), _FAR_TURN, oval,
    )


def beat_angle(seconds: float, amount: float, hz: float, lift: float, swing: float) -> float:
    """How far up the wing is turned now (radians, up is positive): held ``lift`` up while it beats
    ``swing`` up and down ``hz`` times a second, all in proportion to ``amount``."""

    beat = 0.5 - 0.5 * math.cos(2 * math.pi * hz * seconds)
    return amount * (lift + swing * beat)
