"""A ground fowl's (the chicken's) skeleton read from the silhouette of its own picture, not from
a stored rig laid on one fixed image: the legs come from the thin ink under the belly, the torso
from the dense ink above it, the head from the yellow beak, the neck from head to torso, the tail
from the sparse feathers behind the torso, the visible wing from the strokes drawn across the
torso. Pure picture work (numpy and Pillow); ``None`` when no sane skeleton is found, so the caller
keeps the old motion and says so.

The bird is read facing left; a picture of a bird facing right is read mirrored (``facing``).
"""

from __future__ import annotations

import logging
from typing import Any, Final

import numpy as np
from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.cutout import components

Point = tuple[float, float]
_ALPHA: Final = 40  # alpha above which a pixel is part of the bird
_LOG = logging.getLogger(__name__)


def blur(a: np.ndarray, radius: int, passes: int = 3) -> np.ndarray:
    """A float image blurred by ``passes`` box blurs of ``radius`` (close to a gaussian)."""

    out = a.astype(np.float32)
    if radius < 1:
        return out
    for axis in (0, 1):
        for _ in range(passes):
            pad = [(0, 0), (0, 0)]
            pad[axis] = (radius + 1, radius)
            padded = np.pad(out, pad, mode="edge")
            total = np.cumsum(padded, axis=axis, dtype=np.float64)
            size = 2 * radius + 1
            if axis == 0:
                out = ((total[size:] - total[:-size]) / size).astype(np.float32)
            else:
                out = ((total[:, size:] - total[:, :-size]) / size).astype(np.float32)
    return out


def _runs(row: np.ndarray, min_width: int) -> list[tuple[int, int]]:
    steps = np.diff(np.r_[0, row.astype(np.int8), 0])
    starts, ends = np.flatnonzero(steps == 1), np.flatnonzero(steps == -1)
    return [(int(a), int(b)) for a, b in zip(starts, ends, strict=True) if b - a >= min_width]


def beak_of(rgb: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Pixels of the yellow beak (a boolean image)."""

    r, g, b = (rgb[..., i].astype(np.int32) for i in range(3))
    found: np.ndarray = mask & (r > 190) & (g > 150) & (b < 100) & (r - b > 110)
    return found


def _wing_patch(rgba: np.ndarray, zone: np.ndarray, torso: float) -> np.ndarray | None:
    """The wing drawn as one patch of another colour than the body (its outline with it), as a
    boolean image; ``None`` when there is no such patch inside ``zone``. ``torso`` is the area
    of the torso's box."""

    if zone.sum() < 150:
        return None
    colours = rgba[..., :3].astype(np.int32)
    # The body's colour is the commonest one on the torso, not the middle one: a large wing
    # covers half of it.
    bins = (colours[zone] // 32) @ np.array([64, 8, 1])
    body = np.median(colours[zone][bins == np.bincount(bins).argmax()], axis=0)
    other = zone & (np.abs(colours - body).sum(axis=2) > 120)
    picture = Image.fromarray((other * 255).astype(np.uint8))
    parts = components(picture)
    if not parts:
        return None
    largest = max(parts, key=lambda part: part.area)
    if not 0.05 * torso <= largest.area <= 0.5 * torso:
        return None
    left, top, right, bottom = largest.box
    ys, xs = np.nonzero(zone)
    if left <= xs.min() or right > xs.max() or top <= ys.min() or bottom > ys.max():
        return None  # it runs out of the torso: a line of the body, not a wing on it
    found = np.zeros_like(zone)
    found[top:bottom, left:right] = other[top:bottom, left:right]
    # its middle, where a hatched wing lets the body show through, belongs to it
    rows = np.logical_or.accumulate(found, 1) & np.logical_or.accumulate(found[:, ::-1], 1)[:, ::-1]
    columns = np.logical_or.accumulate(found, 0) & np.logical_or.accumulate(found[::-1], 0)[::-1]
    out: np.ndarray = rows & columns
    return out


def facing_of(picture: Image.Image) -> str | None:
    """Which way the bird looks, from where its yellow beak is: ``"left"``, ``"right"`` or
    ``None`` when no beak can be found."""

    rgba = np.asarray(picture.convert("RGBA"))
    mask = rgba[..., 3] > _ALPHA
    beak = beak_of(rgba[..., :3], mask)
    if beak.sum() < 25 or not mask.any():
        return None
    xs = np.nonzero(beak)[1]
    mass = np.nonzero(mask)[1]
    return "left" if float(xs.mean()) < float(mass.mean()) else "right"


def fit_bird(picture: Image.Image) -> dict[str, Any] | None:
    """Joints of a bird facing left, in pixels of ``picture``: ``floor`` (the ground row),
    ``legs`` (front then back: hip, knee, ankle, toe), ``torso`` (rear, front, half height),
    ``neck`` (base, middle, nape), ``head`` (nape, centre, beak tip, beak length), ``tail``
    (root, middle, tip), ``wing`` (root, tip, half width), ``wing_shape`` (the wing's own pixels
    where it is one patch of another colour, else ``None``) , ``box`` (the head's box)
    and ``chest`` (the torso's front and top: what lies behind and below it is not the head)."""

    rgba = np.asarray(picture.convert("RGBA"))
    mask = rgba[..., 3] > _ALPHA
    if not mask.any():
        return None
    ys, xs = np.nonzero(mask)
    top, bottom, left, right = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
    span_x, span_y = right - left, bottom - top
    if span_x < 60 or span_y < 60:
        return None

    # --- belly: the lowest row that is still as wide as the body
    count = np.convolve(mask.sum(1).astype(float), np.ones(5) / 5, mode="same")
    wide = np.flatnonzero(count >= 0.35 * count.max())
    belly = int(wide.max())
    leg_zone = bottom - belly
    if leg_zone < 0.12 * span_y:
        return None

    # --- legs: the two thin runs a little under the belly
    legs: list[list[Point]] = []
    probe = belly + int(0.4 * leg_zone)
    found = _runs(mask[probe], 2)
    found = [r for r in found if (r[1] - r[0]) < 0.12 * span_x]
    if len(found) > 2:
        found = sorted(found, key=lambda r: r[1] - r[0], reverse=True)[:2]
    found = sorted(found)
    if len(found) == 1:
        a, b = found[0]
        centre = (a + b) / 2
        gap = 0.06 * span_x
        low, high = int(centre - gap), int(centre + gap)
        found = [(low, low + 2), (high, high + 2)]
    if len(found) != 2:
        return None

    def trace(start: float) -> dict[int, float]:
        centres: dict[int, float] = {probe: start}
        for step in (-1, 1):
            at = start
            row = probe
            while belly - 4 <= row + step <= bottom - 3:
                row += step
                near = [(p, q) for p, q in _runs(mask[row], 2)
                        if q - p < 0.12 * span_x and p - 0.05 * span_x <= at <= q + 0.05 * span_x]
                if near:
                    p, q = min(near, key=lambda t: abs((t[0] + t[1]) / 2 - at))
                    at = 0.7 * at + 0.3 * ((p + q) / 2)
                centres[row] = at
        return centres

    for a, b in found:
        centres = trace((a + b) / 2)
        rows = sorted(centres)
        up = [centres[r] for r in rows if belly + 0.02 * leg_zone <= r <= belly + 0.4 * leg_zone]
        lower_x = [centres[r] for r in rows
                   if belly + 0.4 * leg_zone <= r <= belly + 0.8 * leg_zone]
        if not up or not lower_x:
            return None
        slope = (np.mean(lower_x) - np.mean(up)) / max(0.4 * leg_zone, 1.0)
        hip_y = belly - 0.02 * span_y
        hip_x = centres[min(rows, key=lambda r: abs(r - (belly + 0.05 * leg_zone)))] - slope * (
            0.05 * leg_zone + 0.02 * span_y)

        def at_row(f: float, centres: dict[int, float] = centres) -> Point:
            row = int(belly + f * leg_zone)
            keys = np.array(sorted(centres))
            near_row = int(keys[np.abs(keys - row).argmin()])
            return (centres[near_row], float(row))

        knee = at_row(0.45)
        ankle = at_row(0.80)
        floor_y = float(bottom - 1)
        # the toes: the foot's ink reaches forward (left) of the ankle along the ground
        band = mask[int(bottom - 0.1 * leg_zone):bottom + 1,
                    max(0, int(ankle[0] - 0.4 * span_x)):int(ankle[0] + 0.1 * span_x) + 1]
        cols = np.flatnonzero(band.any(0))
        front = (max(0, int(ankle[0] - 0.4 * span_x)) + (int(cols.min()) if len(cols) else 0))
        toe = (0.5 * (ankle[0] + front), floor_y)
        legs.append([(float(hip_x), float(hip_y)), knee, ankle, toe])
    legs.sort(key=lambda leg: leg[0][0])  # front (left) leg first

    # --- torso: the dense ink above the belly
    soft = blur(mask.astype(np.float32), max(3, round(span_y / 45)))
    dense = soft > 0.55
    dense[belly + 1:] = False
    widths = np.array([
        float(np.flatnonzero(dense[r]).max() - np.flatnonzero(dense[r]).min()) if dense[r].any()
        else 0.0 for r in range(dense.shape[0])])
    if widths.max() < 0.2 * span_x:
        return None
    torso_top = int(np.flatnonzero(widths >= 0.6 * widths.max()).min())
    span_rows = range(torso_top, belly + 1)
    lefts = [int(np.flatnonzero(dense[r]).min()) for r in span_rows if dense[r].any()]
    rights = [int(np.flatnonzero(dense[r]).max()) for r in span_rows if dense[r].any()]
    if not lefts:
        return None
    tl, tr = float(np.percentile(lefts, 10)), float(np.percentile(rights, 90))
    torso_w, torso_h = tr - tl, float(belly - torso_top)
    if torso_w < 0.2 * span_x or torso_h < 0.1 * span_y:
        return None
    mid_y = torso_top + 0.5 * torso_h
    torso = ((tl + 0.8 * torso_w, mid_y), (tl + 0.3 * torso_w, mid_y), 0.5 * torso_h)

    # --- head: the beak's place gives the head, the neck runs from there to the torso
    beak = beak_of(rgba[..., :3], mask)
    if beak.sum() < 25:
        return None
    bys, bxs = np.nonzero(beak)
    tip_x = float(bxs.min())
    near = bxs <= tip_x + 0.16 * span_x  # the beak only: other yellowish ink is not it
    bys, bxs = bys[near], bxs[near]
    beak_y = float(bys[bxs <= tip_x + 3].mean())
    root_x = float(np.percentile(bxs, 92))
    beak_len = max(root_x - tip_x, 12.0)
    head = (root_x + 0.5 * beak_len, beak_y - 0.3 * beak_len)
    nape = (head[0] + 0.2 * beak_len, head[1] + 1.0 * beak_len)
    base = (tl + 0.34 * torso_w, torso_top + 0.25 * torso_h)
    if base[1] <= nape[1] + 0.2 * beak_len:
        base = (base[0], nape[1] + 0.5 * beak_len + 0.2 * torso_h)
    middle = (0.5 * (base[0] + nape[0]), 0.5 * (base[1] + nape[1]))
    # A head large for its beak reaches further back: to where the ink from the beak ends, in the
    # rows over the nape.
    back = head[0] + 1.75 * beak_len
    for row in range(int(beak_y - 0.5 * beak_len), min(int(nape[1]), torso_top)):
        for start, end in _runs(mask[row], 2):
            if start <= head[0] <= end and end - tip_x < 0.45 * span_x:
                back = max(back, end + 0.03 * span_y)
    box = (tip_x - 6.0, float(top) - 6.0, back, head[1] + 2.15 * beak_len)

    # --- tail: sparse feathers behind the torso: from where they leave the torso to their far end
    tail_root = (tl + 0.92 * torso_w, torso_top + 0.3 * torso_h)
    behind = mask.copy()
    behind[:, :int(tl + 0.8 * torso_w)] = False
    behind[belly:] = False
    bys2, bxs2 = np.nonzero(behind)
    if len(bxs2) < 80:
        return None
    gap = np.hypot(bxs2 - tail_root[0], bys2 - tail_root[1])
    far = gap >= np.percentile(gap, 97)
    tail_tip = (float(bxs2[far].mean()), float(bys2[far].mean()))
    if np.hypot(tail_tip[0] - tail_root[0], tail_tip[1] - tail_root[1]) < 0.08 * span_x:
        return None
    tail = [tail_root, (0.5 * (tail_root[0] + tail_tip[0]), 0.5 * (tail_root[1] + tail_tip[1])),
            tail_tip]

    # --- wing: the saturated red strokes drawn across the torso
    cr, cg, cb = (rgba[..., i].astype(np.int32) for i in range(3))
    red = mask & (cr > 140) & (cg < 110) & (cr - cg > 70) & (cb >= cg - 6)  # crimson, not orange
    zone = np.zeros_like(mask)
    zone[int(torso_top + 0.08 * torso_h):int(belly - 0.04 * torso_h),
         int(tl + 0.12 * torso_w):int(tl + 0.74 * torso_w)] = True
    wys, wxs = np.nonzero(red & zone)
    shape = None
    if len(wxs) < 150:
        inside = np.zeros_like(mask)
        inside[int(torso_top + 0.08 * torso_h):int(belly - 0.06 * torso_h),
               int(tl + 0.1 * torso_w):int(tl + 0.92 * torso_w)] = True
        shape = _wing_patch(rgba, mask & inside, torso_w * torso_h)
        if shape is not None:
            wys, wxs = np.nonzero(shape)
    if len(wxs) >= 150:
        pts = np.stack([wxs, wys], axis=1).astype(float)
        mid = pts.mean(0)
        _w, vectors = np.linalg.eigh(np.cov((pts - mid).T))
        axis = vectors[:, 1]
        if axis[0] < 0:
            axis = -axis  # root on the left (front), tip toward the tail
        along = (pts - mid) @ axis
        across = (pts - mid) @ np.array([-axis[1], axis[0]])
        lo, hi = np.percentile(along, 2), np.percentile(along, 98)
        half = max(float(np.percentile(np.abs(across), 95)) * 1.15, 0.07 * torso_w)
        wing_root = mid + axis * lo * 1.1
        wing_tip = mid + axis * hi * 1.1
    else:
        wing_root = np.array([tl + 0.38 * torso_w, mid_y - 0.1 * torso_h])
        wing_tip = np.array([tl + 0.82 * torso_w, mid_y + 0.12 * torso_h])
        half = 0.15 * torso_w
    if float(np.hypot(*(wing_tip - wing_root))) < 0.15 * torso_w:
        return None

    return {
        "floor": float(bottom - 1), "legs": legs, "torso": torso,
        "neck": [base, middle, nape], "head": (nape, head, (tip_x, beak_y), beak_len),
        "tail": tail, "wing": ((float(wing_root[0]), float(wing_root[1])),
                               (float(wing_tip[0]), float(wing_tip[1])), float(half)),
        "wing_shape": shape, "box": box, "chest": (tl, float(torso_top)),
        "belly": float(belly), "extent": (left, top, right, bottom),
    }
