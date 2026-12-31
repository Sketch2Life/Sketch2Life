"""Where the nose of a drawn animal is, read from the drawing itself: the largest solid dark spot
of its head. From it follow where its mouth is, in any view, and how two views of one animal lie
over each other while it turns."""

from __future__ import annotations

from typing import Final, NamedTuple

import numpy as np
from PIL import Image, ImageFilter

_DARK: Final = 80  # the brightest a nose's own colour is
_UPPER: Final = 0.7  # of the figure's height, from the top: where a standing animal's head is
_CORE: Final = 0.022  # of the figure's height: thicker than any outline of it
_MOST: Final = 0.035  # of the figure's own dots: more than that is a dark coat, not a nose
_NEAR: Final = 0.35  # of the figure's height: how far from its rig's nose the drawn one may be
_LEAST: Final = 3  # dots left of it when its rim is taken away


class Snout(NamedTuple):
    """The nose of an animal on a layer: its middle, its size and the head's edges beside it."""

    x: float
    y: float
    wide: float
    high: float
    left: float
    right: float


def snout_of(
    layer: Image.Image, hint: tuple[float, float] | None = None,
) -> Snout | None:
    """The nose on ``layer``, or ``None`` where none is told from the rest: a dark animal, one
    seen from behind, one whose nose is a mere stroke. ``hint`` is about where its rig has the nose:
    then it is the foremost spot of the head round there (from the side an eye can be the larger
    one, and the head may be up or down). Animals are drawn facing left on their layer."""

    alpha = layer.getchannel("A").point(lambda v: 255 if v > 150 else 0)
    box = alpha.getbbox()
    if box is None:
        return None
    high = box[3] - box[1]
    if high < 40:
        return None
    figure = np.asarray(layer.crop((box[0], box[1], box[2], box[1] + round(_UPPER * high))))
    solid = figure[..., 3] > 150
    dark = solid & (figure[..., :3].max(axis=2) < _DARK)
    if not dark.any() or dark.sum() > 0.4 * solid.sum():
        return None
    size = 2 * max(1, round(_CORE * high / 2)) + 1
    core = np.asarray(Image.fromarray(dark.astype(np.uint8) * 255).filter(
        ImageFilter.MinFilter(size))) > 0
    if hint is not None:
        ys, xs = np.ogrid[0 : core.shape[0], 0 : core.shape[1]]
        far = _NEAR * high
        core = core & (np.hypot(xs + box[0] - hint[0], ys + box[1] - hint[1]) < far)
    spots = [spot for spot in _spots(core) if spot.sum() >= _LEAST]
    if not spots:
        return None
    if hint is None:
        spot = max(spots, key=lambda one: int(one.sum()))
    else:
        spot = min(spots, key=lambda one: float(np.nonzero(one)[1].mean()))
    grown = np.asarray(Image.fromarray(spot.astype(np.uint8) * 255).filter(
        ImageFilter.MaxFilter(size))) > 0
    if grown.sum() > _MOST * solid.sum() / _UPPER:
        return None
    rows, columns = np.nonzero(grown)
    y = float(rows.mean())
    across = np.flatnonzero(solid[min(round(y), solid.shape[0] - 1)])
    return Snout(
        box[0] + float(columns.mean()), box[1] + y,
        float(np.ptp(columns) + 1), float(np.ptp(rows) + 1),
        float(box[0] + across[0]), float(box[0] + across[-1]))


def _spots(mask: np.ndarray) -> list[np.ndarray]:
    """The patches of ``mask`` whose dots touch."""

    left = mask.copy()
    found: list[np.ndarray] = []
    while left.any():
        row, column = (int(at[0]) for at in np.nonzero(left))
        patch = np.zeros_like(mask)
        patch[row, column] = True
        count = 1
        while True:
            wider = patch.copy()
            wider[1:] |= patch[:-1]
            wider[:-1] |= patch[1:]
            wider[:, 1:] |= wider[:, :-1]
            wider[:, :-1] |= wider[:, 1:]
            patch = wider & mask
            now = int(patch.sum())
            if now == count:
                break
            count = now
        found.append(patch)
        left &= ~patch
    return found


def muzzle(layer: Image.Image, nose: Snout) -> Image.Image:
    """The part of ``layer`` round the nose down to the lip: it lies over what the mouth holds."""

    wide, high = 1.15 * nose.wide, 1.0 * nose.high
    box = (max(round(nose.x - wide), 0), max(round(nose.y - 1.6 * nose.high), 0),
           min(round(nose.x + wide), layer.width), min(round(nose.y + high), layer.height))
    piece = layer.crop(box)
    ys, xs = np.mgrid[0 : piece.height, 0 : piece.width]
    # Round at its foot: the lip.
    down = np.maximum(ys + box[1] - nose.y, 0.0) / high
    inside = ((xs + box[0] - nose.x) / wide) ** 2 + down**2 <= 1.0
    dots = np.asarray(piece).copy()
    dots[..., 3] = np.where(inside, dots[..., 3], 0)
    out = Image.new("RGBA", layer.size)
    out.paste(Image.fromarray(dots, "RGBA"), box[:2])
    return out


__all__ = ["Snout", "muzzle", "snout_of"]
