"""A standing person's skeleton read from the silhouette of its own picture, not from a stored rig
laid on one fixed image: the legs come from the two columns at the bottom (or one, under a long
coat), the neck from the narrowest row under the head, the arms from how far the ink reaches out
sideways beside the body, the hips from the length of the legs. Pure picture work (numpy only);
``None`` when no sane skeleton is found, so the caller keeps the old motion and says so.
"""

from __future__ import annotations

from typing import Final

import numpy as np
from PIL import Image

Point = tuple[float, float]
_ALPHA: Final = 40  # alpha above which a pixel is part of the person
_REACH: Final = 0.15  # an arm reaches out when its hand is this far (of the height) from the body


def _runs(row: np.ndarray, min_width: int) -> list[tuple[int, int]]:
    steps = np.diff(np.r_[0, row.astype(np.int8), 0])
    starts, ends = np.flatnonzero(steps == 1), np.flatnonzero(steps == -1)
    return [(int(a), int(b)) for a, b in zip(starts, ends, strict=True) if b - a >= min_width]


def fit_person(picture: Image.Image) -> dict[str, Point] | None:
    """Joints, in pixels of ``picture``: ``head_top``, ``neck``, ``pelvis``; per side ``a`` and
    ``b`` (the picture's left and right leg and arm, which is nearer is not told): ``hip``,
    ``knee``, ``ankle``, ``toe``, ``shoulder``, ``elbow``, ``wrist``."""

    mask = np.asarray(picture.convert("RGBA").getchannel("A")) > _ALPHA
    if not mask.any():
        return None
    ys, xs = np.nonzero(mask)
    top, bottom, left, right = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
    tall = float(bottom - top)
    if tall < 60 or right - left < 20:
        return None
    unit = tall / 1000.0
    narrow = max(3, round(6 * unit))

    # --- legs: two columns at the bottom, a long coat or dress gives one
    feet_rows = range(bottom - round(0.05 * tall), bottom - round(0.02 * tall))
    centres: list[float] = []
    for row in feet_rows:
        runs = _runs(mask[row], narrow)
        if runs:
            centres.append((runs[0][0] + runs[-1][1]) / 2)
    cx = float(np.median(centres)) if centres else (left + right) / 2
    band = (cx - 0.28 * tall, cx + 0.28 * tall)

    def central(row: int) -> list[tuple[int, int]]:
        return [(a, b) for a, b in _runs(mask[row], narrow) if band[0] <= (a + b) / 2 <= band[1]]

    seen_two = False
    hem = None
    for row in range(bottom - round(0.03 * tall), top, -1):
        count = len(central(row))
        if count >= 2:
            seen_two = True
        elif count == 1 and seen_two and bottom - row > 0.06 * tall:
            hem = row
            break
        if bottom - row > 0.55 * tall:
            break
    visible = float(bottom - hem) if hem is not None else 0.0
    leg = min(max(visible, 0.30 * tall), 0.42 * tall)
    hip_y = bottom - leg
    bottom_row = bottom - round(0.04 * tall)
    runs = central(bottom_row)
    if len(runs) >= 2:
        pair = sorted(sorted(runs, key=lambda r: r[1] - r[0], reverse=True)[:2])
        feet = [(a + b) / 2 for a, b in pair]
    else:
        feet = [cx - 0.035 * tall, cx + 0.035 * tall]
    joints: dict[str, Point] = {}
    for tag, foot in zip("ab", feet, strict=True):
        hip_x = cx + 0.6 * (foot - cx)
        joints[f"hip_{tag}"] = (hip_x, hip_y)
        joints[f"knee_{tag}"] = ((hip_x + foot) / 2, (hip_y + bottom) / 2 + 0.01 * tall)
        joints[f"ankle_{tag}"] = (foot, bottom - 0.05 * tall)
        joints[f"toe_{tag}"] = (foot, float(bottom) - 0.01 * tall)

    # --- neck: the narrowest row between the head and the shoulders
    widths = mask.sum(1).astype(float)
    kernel = np.ones(max(3, round(15 * unit))) / max(3, round(15 * unit))
    smooth = np.convolve(widths, kernel, mode="same")
    lo, hi = top + round(0.25 * tall), top + round(0.55 * tall)
    neck_y = float(lo + int(np.argmin(smooth[lo:hi])))
    head_x = float(xs[ys < top + 0.12 * tall].mean())
    joints["head_top"] = (head_x, float(top))
    joints["neck"] = (cx + 0.5 * (head_x - cx), neck_y)
    torso = mask[round(neck_y + 0.08 * tall):round(hip_y)]
    if torso.any():  # the middle of the body's ink, whichever way the feet point
        cx = float(np.median(np.nonzero(torso)[1]))
    joints["neck"] = (cx + 0.5 * (head_x - cx), neck_y)
    joints["pelvis"] = (cx, hip_y - 0.03 * tall)

    # --- arms: from a shoulder to the farthest ink sideways, else hanging straight down
    shoulder_y = neck_y + 0.06 * tall
    arm_band = mask[round(shoulder_y):round(hip_y + 0.05 * tall)]
    out_front: list[float] = []  # the sides an arm is held out to
    for tag, sign in (("a", -1.0), ("b", 1.0)):
        sx = cx + sign * 0.015 * tall
        joints[f"shoulder_{tag}"] = (sx, shoulder_y)
        hand = None
        if arm_band.size:
            rows, cols = np.nonzero(arm_band)
            side = (cols - cx) * sign > _REACH * tall
            if side.sum() > 40:
                reach = (cols[side] - cx) * sign
                pick = reach >= np.percentile(reach, 97)
                hand = (float(cols[side][pick].mean()),
                        float(rows[side][pick].mean() + round(shoulder_y)))
        if hand is None:
            hand = (sx + sign * 0.01 * tall, shoulder_y + 0.30 * tall)
        else:
            out_front.append(sign)
        wrist = hand
        joints[f"elbow_{tag}"] = ((sx + wrist[0]) / 2, (shoulder_y + wrist[1]) / 2)
        joints[f"wrist_{tag}"] = wrist
    # --- which way it faces: the shoes reach out farther in front of the body than behind
    shoes = mask[bottom - round(0.06 * tall):bottom + 1]
    cols = np.nonzero(shoes)[1]
    joints["facing"] = (-1.0 if cx - cols.min() > cols.max() - cx else 1.0, 0.0)
    if len(out_front) == 1:  # one arm held out, the other hanging: the hand goes in front
        joints["facing"] = (out_front[0], 0.0)
    return joints
