"""A fish's skeleton read from the silhouette of its own picture, not from a stored rig laid on one
fixed image: the mouth is the end of the ink on the head's side, the tail root is the narrowest
place of the body in front of the tail fin, the fins' tips are the highest and lowest points of
the ink. Pure picture work (numpy and Pillow); ``None`` when no sane skeleton is found, so the
caller keeps the old motion and says so.
"""

from __future__ import annotations

import logging
from typing import Final

import numpy as np
from PIL import Image

Point = tuple[float, float]
_ALPHA: Final = 40  # alpha above which a pixel is part of the fish
_LOG = logging.getLogger(__name__)


def _smooth_profile(values: np.ndarray, width: int) -> np.ndarray:
    kernel = np.ones(width) / width
    padded = np.pad(values.astype(float), width // 2, mode="edge")
    out: np.ndarray = np.convolve(padded, kernel, mode="valid")[: len(values)]
    return out


def _neck(solid: np.ndarray, side: str) -> float:
    """How narrow the silhouette gets between its body and the end opposite ``side``'s head (the
    narrowest depth in that stretch over the body's depth): small when a tail fin hangs there."""

    cols = np.flatnonzero(solid.any(axis=0))
    left, right = int(cols[0]), int(cols[-1])
    depth = solid[:, left:right + 1].sum(axis=0).astype(float)
    if side == "right":
        depth = depth[::-1]
    soft = _smooth_profile(depth, max(5, len(depth) // 40))
    n = len(soft)
    zone = soft[int(0.55 * n):int(0.93 * n)]
    return float(zone.min() / max(soft[: int(0.55 * n)].max(), 1.0)) if len(zone) else 1.0


def head_side(solid: np.ndarray) -> str:
    """Which end of the silhouette is the head (``"left"`` or ``"right"``): the other end is the
    one with the neck in front of a tail fin."""

    return "left" if _neck(solid, "left") <= _neck(solid, "right") else "right"


def fit_fish(picture: Image.Image, head: str | None = None) -> dict[str, object] | None:
    """Joints in pixels of ``picture``: ``mouth``, ``root`` (tail root), ``tip`` (tail's end),
    ``half`` (half the body's depth), ``dorsal`` and ``pectoral`` (``(root, tip)`` pairs, or
    ``None`` when the fish has no such fin) and ``head`` (``"left"``/``"right"``). ``head`` is the
    side the head is on when known (the way the fish faces), else read off the silhouette."""

    rgba = picture.convert("RGBA")
    mask = np.asarray(rgba.getchannel("A")) > _ALPHA
    if not mask.any():
        return None
    ys, xs = np.nonzero(mask)
    left, right, top, bottom = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
    span_x, span_y = right - left + 1, bottom - top + 1
    if span_x < 40 or span_y < 15 or span_x < 1.2 * span_y:
        _LOG.warning("auto_fish: silhouette %dx%d is not a fish's", span_x, span_y)
        return None
    # The silhouette with the paper holes closed: columns count from the top ink to the bottom ink.
    side = head if head in ("left", "right") else head_side(mask)
    sign = 1.0 if side == "left" else -1.0  # the way from the head to the tail
    column = np.arange(mask.shape[1])
    has = mask.any(axis=0)
    first = np.where(has, mask.argmax(axis=0), 0)
    last = np.where(has, mask.shape[0] - 1 - mask[::-1].argmax(axis=0), 0)
    depth = np.where(has, last - first + 1, 0).astype(float)
    # How far along the fish (0 at the mouth, 1 at the tail's end) each column is.
    along = ((column - left) if side == "left" else (right - column)) / max(span_x - 1, 1)
    order = np.argsort(along)  # head to tail
    along, depth = along[order], depth[order]
    colx = column[order]
    keep = (along >= 0) & (along <= 1) & has[order]
    along, depth, colx = along[keep], depth[keep], colx[keep]
    soft = _smooth_profile(depth, max(5, span_x // 40))
    # The tail root: the narrowest place of the body in front of the tail fin.
    zone = (along > 0.55) & (along < 0.93)
    if not zone.any():
        return None
    candidates = np.flatnonzero(zone)
    pick = candidates[int(np.argmin(soft[candidates]))]
    root_along = float(along[pick])
    body_deep = float(np.percentile(soft[along < root_along], 90)) if (along < root_along).any() \
        else float(soft.max())
    if soft[pick] > 0.8 * body_deep or root_along < 0.6:
        # No neck at all (a tail fin drawn as one with the body): a fixed share of the length.
        root_along = 0.78
        pick = int(np.argmin(np.abs(along - root_along)))
    root_x = float(colx[pick])

    def centre_of(x: float, half: int = 3) -> float:
        a = int(max(0, x - half))
        b = int(min(mask.shape[1], x + half + 1))
        rows = np.flatnonzero(mask[:, a:b].any(axis=1))
        return float((rows.min() + rows.max()) / 2) if len(rows) else (top + bottom) / 2

    mouth_x = float(left if side == "left" else right)
    near_mouth = max(3, span_x // 40)
    a, b = ((left, left + near_mouth) if side == "left" else (right - near_mouth + 1, right + 1))
    rows = np.flatnonzero(mask[:, a:b].any(axis=1))
    mouth = (mouth_x, float(np.median(rows)))
    # The body's own centre line at the root is the centre of the neck; the tail's end is the
    # centre of the last columns of ink.
    root = (root_x, centre_of(root_x))
    tail_x = float(right if side == "left" else left)
    tail_end = (tail_x, centre_of(tail_x - sign * 0.02 * span_x, 4))
    body = (along > 0.18) & (along < max(root_along - 0.05, 0.3))
    half = float(np.percentile(soft[body], 40)) / 2 if body.any() else span_y / 4
    if half < 3:
        return None
    # The mid line of the body: the ellipse's centre, between the mouth and the root.
    body_cols = colx[body]
    picked = body_cols[:: max(1, len(body_cols) // 12)]
    body_mid_y = float(np.median([centre_of(x) for x in picked]))
    mid_y = body_mid_y
    mouth = (mouth[0], 0.5 * mouth[1] + 0.5 * mid_y)
    root = (root[0], 0.5 * root[1] + 0.5 * mid_y)
    # Fins: the highest and the lowest ink in front of the tail (the tail fin may reach higher).
    front = mask.copy()
    cut = int(root_x) if side == "left" else int(root_x) + 1
    if side == "left":
        front[:, cut:] = False
    else:
        front[:, :cut] = False
    dorsal = _fin(front, mid_y, half, up=True, side=side, span_x=span_x)
    pectoral = _fin(front, mid_y, half, up=False, side=side, span_x=span_x)
    out: dict[str, object] = {
        "mouth": mouth, "root": root, "tip": tail_end, "half": half, "head": side,
        "dorsal": dorsal, "pectoral": pectoral,
    }
    return out


def _fin(
    front: np.ndarray, mid_y: float, half: float, *, up: bool, side: str, span_x: int,
) -> tuple[Point, Point] | None:
    """The fin on the back (``up``) or the belly: ``(root, tip)``, or ``None`` when the ink does
    not stand out of the body's depth by a good share of it."""

    ys, xs = np.nonzero(front)
    reach = (mid_y - ys) if up else (ys - mid_y)
    far = float(reach.max())
    if far < 1.25 * half:
        return None
    # The tip: the farthest ink (the middle of those within a few pixels of the farthest).
    at = reach >= far - max(2.0, 0.03 * far)
    tip = (float(xs[at].mean()), float(ys[at].mean()))
    # The root sits on the body's outline, a little toward the head along the fin's lean.
    sign = 1.0 if side == "left" else -1.0
    root_x = tip[0] - sign * 0.04 * span_x
    root_y = mid_y + (-1.0 if up else 1.0) * 0.8 * half
    return (root_x, root_y), tip
