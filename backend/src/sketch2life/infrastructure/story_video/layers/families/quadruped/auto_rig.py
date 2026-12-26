"""A four-legged animal's skeleton read from the silhouette of its own picture, not from a stored
rig laid on one fixed image: the legs come from the width of the silhouette under the belly, the
trunk and the tail from its left and right edges, the ear from its darkest large patch, the spine
from its top contour. Pure picture work (numpy and Pillow); ``None`` when no sane skeleton is
found, so the caller keeps the old motion and says so.
"""

from __future__ import annotations

from typing import Final

import numpy as np
from PIL import Image, ImageFilter

Point = tuple[float, float]
_ALPHA: Final = 40  # alpha above which a pixel is part of the animal
_EAR_DARK: Final = 165  # blurred grey below which the ear's patch is dark


def _runs(row: np.ndarray, min_width: int) -> list[tuple[int, int]]:
    steps = np.diff(np.r_[0, row.astype(np.int8), 0])
    starts, ends = np.flatnonzero(steps == 1), np.flatnonzero(steps == -1)
    return [(int(a), int(b)) for a, b in zip(starts, ends, strict=True) if b - a >= min_width]


def find_legs(
    mask: np.ndarray, inside: tuple[float, float] = (0.2, 0.93),
) -> tuple[dict[str, list[Point]], int] | None:
    """The four legs of a side view (``leg0..leg3``: hip, knee, ankle, toe; left to right) and
    the belly row, read off the silhouette ``mask`` under the belly; ``inside`` is the share of
    the width where legs may stand (a trunk, a head or a tail hanging low is no leg)."""

    if not mask.any():
        return None
    ys, xs = np.nonzero(mask)
    top, bottom, left, right = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
    span_x, span_y = right - left, bottom - top
    if span_x < 40 or span_y < 40:
        return None
    lo, hi = left + inside[0] * span_x, left + inside[1] * span_x

    def body_runs(row: int, min_width: int = 6) -> list[tuple[int, int]]:
        return [(a, b) for a, b in _runs(mask[row], min_width) if lo <= (a + b) / 2 <= hi]

    # The belly is the first row, going up from the feet, where the legs have merged.
    belly = None
    for row in range(bottom - 3, top, -1):
        if len(body_runs(row, 10)) <= 2 and row < bottom - 0.08 * span_y:
            belly = row
            break
    if belly is None or bottom - belly < 0.15 * span_y:
        return None
    mid = int(belly + 0.55 * (bottom - belly))
    legs = body_runs(mid, 8)
    if not legs:
        return None
    typical = float(np.median([b - a for a, b in legs]))
    split: list[tuple[int, int]] = []
    for a, b in legs:
        if b - a > 1.7 * typical:
            split += [(a, (a + b) // 2), ((a + b) // 2, b)]
        else:
            split.append((a, b))
    legs = sorted(split)
    if len(legs) != 4:
        return None
    joints: dict[str, list[Point]] = {}
    for index, (a, b) in enumerate(legs):
        centre = (a + b) / 2
        points: list[Point] = []
        for f in (belly + 0.3 * (bottom - belly), belly + 0.7 * (bottom - belly), bottom - 6):
            row = int(f)
            # At the toes a paw that points aside may end above the row: the run found there
            # must then be this leg's own, not the next leg's paw.
            reach = typical if f < bottom - 6 else 0.5 * typical
            near = [(p, q) for p, q in body_runs(row)
                    if p <= centre + reach and q >= centre - reach]
            if near:
                p, q = min(near, key=lambda t: abs((t[0] + t[1]) / 2 - centre))
                if q - p > 1.7 * typical:
                    # Paws side by side have run into one: this leg owns its own share of it,
                    # not the middle of them all (its toe would then lie under the next leg).
                    p, q = round(max(p, centre - typical)), round(min(q, centre + typical))
                centre = (p + q) / 2
            points.append((centre, float(row)))
        (x1, y1), (x2, y2) = points[0], points[1]
        hip = (x1 + (x1 - x2) * 1.7, y1 - (y2 - y1) * 1.7)
        joints[f"leg{index}"] = [hip, *points]
    return joints, belly


def fit_quadruped(picture: Image.Image) -> dict[str, list[Point]] | None:
    """Joints, in pixels of ``picture``: ``leg0..leg3`` (hip, knee, ankle, toe; left to right),
    ``trunk`` (root to tip, 4 points), ``tail`` (4 points, root to tuft), ``ear`` (root, middle,
    tip), ``ear_edges`` (its front and back edge), ``spine`` (withers side to rump side, 3
    points)."""

    rgba = picture.convert("RGBA")
    mask = np.asarray(rgba.getchannel("A")) > _ALPHA
    if not mask.any():
        return None
    height, width = mask.shape
    ys, xs = np.nonzero(mask)
    top, bottom, left, right = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
    span_x, span_y = right - left, bottom - top
    unit = span_x / 520.0  # the numbers below were tuned on a picture 520 px wide
    if span_x < 40 or span_y < 40:
        return None

    def runs(row: int, min_width: int = 6) -> list[tuple[int, int]]:
        return _runs(mask[row], min_width)

    found_legs = find_legs(mask)  # the trunk and the tail are not legs
    if found_legs is None:
        return None
    joints, belly = found_legs

    # --- trunk: from the lowest tip on the left, up along the connected run, to the head
    tip_row, tip_run = None, None
    for row in range(bottom, top, -1):
        found = [(a, b) for a, b in runs(row, 3) if a < left + 0.2 * span_x]
        if found:
            tip_row, tip_run = row, found[0]
            break
    if tip_row is None or tip_run is None:
        return None
    cx = (tip_run[0] + tip_run[1]) / 2
    trunk: list[Point] = [(cx, float(tip_row))]
    missed = 0
    for row in range(tip_row - max(2, round(3 * unit)), top, -max(2, round(3 * unit))):
        near = [(a, b) for a, b in runs(row, 3) if a <= cx + 26 * unit and b >= cx - 26 * unit]
        if not near:
            missed += 1
            if missed > 8:
                break
            continue
        a, b = min(near, key=lambda t: abs((t[0] + t[1]) / 2 - cx))
        if b - a > 105 * unit and len(trunk) > 12:
            break
        if b - a < 45 * unit:
            cx = 0.5 * cx + 0.5 * ((a + b) / 2)
        trunk.append((cx, float(row)))
    if len(trunk) < 8:
        return None
    last = len(trunk) - 1
    # root to tip
    joints["trunk"] = [trunk[min(last, i)] for i in (last, 2 * last // 3, last // 3, 0)]

    # --- tail: the right edge of the ink below the rump, down to the tuft
    grey = np.asarray(Image.alpha_composite(
        Image.new("RGBA", rgba.size, (255, 255, 255, 255)), rgba).convert("L"))
    ink = (grey < 185) & mask
    edge: dict[int, int] = {}
    for row in range(top, bottom + 1):
        found = _runs(ink[row], 1)
        if found:
            edge[row] = found[-1][1]
    if not edge:
        return None
    rump = max((r for r in edge if r < top + 0.45 * span_y), key=lambda r: edge[r])
    tuft = max((r for r in edge if edge[r] >= right - 8), default=rump)
    middle = (rump + tuft) // 2
    joints["tail"] = [
        (edge[rump] - 8.0, float(rump - 20)), (edge[rump] - 3.0, float(rump + 14)),
        (edge[middle] - 3.0, float(middle)), (edge[tuft] - 3.0, float(tuft)),
    ]

    # --- ear: the darkest large patch in the upper front of the body
    soft = np.asarray(Image.fromarray(grey).filter(ImageFilter.GaussianBlur(4)))
    zone = np.zeros_like(mask)
    zone[top:int(top + 0.6 * span_y), int(left + 0.2 * span_x):int(left + 0.6 * span_x)] = True
    dark = (soft < _EAR_DARK) & zone & mask
    eys, exs = np.nonzero(dark)
    if len(eys) > 200:
        ex = float(exs.mean())
        joints["ear"] = [(ex, float(eys.min())), (ex, float(np.percentile(eys, 50))),
                         (ex, float(np.percentile(eys, 92)))]
        front, back = float(np.percentile(exs, 4)), float(np.percentile(exs, 96))
    else:
        ex = left + 0.38 * span_x
        joints["ear"] = [(ex, top + 0.05 * span_y), (ex, top + 0.3 * span_y),
                         (ex, top + 0.5 * span_y)]
        front, back = ex - 0.08 * span_x, ex + 0.08 * span_x
    # The ear hangs from its front edge, on the head; its back edge is the one that flaps.
    joints["ear_edges"] = [(front, joints["ear"][1][1]), (back, joints["ear"][1][1])]

    # --- spine: a third of the way from the top contour to the belly
    spine: list[Point] = []
    for f in (0.30, 0.52, 0.78):
        x = int(left + f * span_x)
        column = np.flatnonzero(mask[:, min(x, width - 1)])
        if not len(column):
            return None
        spine.append((float(x), float(column[0] + 0.32 * (belly - column[0]))))
    joints["spine"] = spine
    if height <= 0:
        return None
    return joints
