"""A standing person's skeleton read from the silhouette of its own picture, not from a stored rig
laid on one fixed image: the legs come from the two columns at the bottom (or one, under a long
coat), the neck from the narrowest row under the head, the arms from how far the ink reaches out
sideways beside the body (or, hanging on the body in a side view, from the hand drawn there), the
hips from the length of the legs. Pure picture work (numpy only); ``None`` when no sane skeleton
is found, so the caller keeps the old motion and says so.
"""

from __future__ import annotations

from typing import Final

import numpy as np
from PIL import Image

Point = tuple[float, float]
_ALPHA: Final = 40  # alpha above which a pixel is part of the person
_REACH: Final = 0.15  # an arm reaches out when its hand is this far (of the height) from the body
_FEET_BAND: Final = 0.12  # share of the height above the ground where the two legs are told apart
_INK: Final = 100  # a dot darker than this in every colour is black crayon: hair, as the rig has it
_HAIR: Final = 0.2  # this share of black crayon in the rows down to the neck found: long hair
_HAIR_DROP: Final = 0.05  # the neck under long hair is this share of the height higher, or more
_SKIN_NEAR: Final = 48.0  # how far (RGB) from the face's colour a dot is still skin
_SKIN_TINT: Final = 25  # the face's colours differ by this much, or it is paper and not skin
_HAND_LEAST: Final = 0.018  # a hand drawn on the body is this big (root of its area, of the height)
_HAND_MOST: Final = 0.13  # ... and no bigger than this
_HAND_SHARE: Final = 0.3  # a second hand has this share of the biggest one's ink, or it is a speck
_SKIN_OWN: Final = 0.5  # a skin dot has this share of the face's tint: a pale coat is grey
_SOLID: Final = 0.5  # a hand is filled in: this share of the dots about one of its own is skin
_HAND_BACK: Final = 0.018  # an arm hanging on the body: its shoulder is this far behind its hand


def _runs(row: np.ndarray, min_width: int) -> list[tuple[int, int]]:
    steps = np.diff(np.r_[0, row.astype(np.int8), 0])
    starts, ends = np.flatnonzero(steps == 1), np.flatnonzero(steps == -1)
    return [(int(a), int(b)) for a, b in zip(starts, ends, strict=True) if b - a >= min_width]


def _patches(mask: np.ndarray) -> list[np.ndarray]:
    """The joined groups of set dots of ``mask`` (touching at a side), as rows of (y, x)."""

    seen = np.zeros_like(mask)
    found: list[np.ndarray] = []
    high, wide = mask.shape
    for y0, x0 in zip(*np.nonzero(mask), strict=True):
        if seen[y0, x0]:
            continue
        seen[y0, x0] = True
        todo, group = [(int(y0), int(x0))], []
        while todo:
            y, x = todo.pop()
            group.append((y, x))
            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= ny < high and 0 <= nx < wide and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    todo.append((ny, nx))
        found.append(np.array(group))
    return found


def _around(mask: np.ndarray, reach: int) -> np.ndarray:
    """How many set dots each dot of ``mask`` has within ``reach`` rows and columns (itself too)."""

    high, wide = mask.shape
    padded = np.pad(mask.astype(int), reach)
    total = np.zeros(mask.shape, int)
    for dy in range(2 * reach + 1):
        for dx in range(2 * reach + 1):
            total += padded[dy:dy + high, dx:dx + wide]
    return total


def _hands_on_body(
    rgba: np.ndarray, mask: np.ndarray, face: tuple[int, int], band: tuple[int, int],
    facing_x: float, tall: float,
) -> list[np.ndarray]:
    """The hands drawn on the body between the rows of ``band``, each as a mask of the picture:
    the filled patches there of the colour the face has in the rows of ``face``, each of a hand's
    size and whole inside the band (a bare neck runs out of it above, bare legs below). Biggest
    first; none when the face has no colour of its own."""

    colours = rgba[..., :3].astype(float)
    rows, cols = np.nonzero(mask[face[0]:face[1]])
    if not len(rows) or band[1] - band[0] < 3:
        return []
    ahead = (cols - cols.mean()) * facing_x >= 0  # the face, not the hair behind it
    skin = np.median(colours[face[0]:face[1]][rows[ahead], cols[ahead]], axis=0)
    tint = float(skin.max() - skin.min())
    if tint < _SKIN_TINT:
        return []
    part = colours[band[0]:band[1]]
    # A pale coat comes near the skin's colour, but it is grey: skin has a tint of its own.
    near = (mask[band[0]:band[1]] & (np.sqrt(((part - skin) ** 2).sum(2)) < _SKIN_NEAR)
            & (part.max(2) - part.min(2) >= _SKIN_OWN * tint))
    # Thin crayon leaves stray dots of that colour all over orange clothes: a hand is filled in.
    filled = near & (_around(near, 2) >= _SOLID * 25)
    hands: list[tuple[int, np.ndarray]] = []
    for patch in _patches(_around(filled, 1) > 0):
        if patch[:, 0].min() == 0 or patch[:, 0].max() == near.shape[0] - 1:
            continue
        if not (_HAND_LEAST * tall) ** 2 <= len(patch) <= (_HAND_MOST * tall) ** 2:
            continue
        hand = np.zeros(mask.shape, bool)
        hand[patch[:, 0] + band[0], patch[:, 1]] = True
        hands.append((len(patch), hand))
    hands.sort(key=lambda found: found[0], reverse=True)
    return [hand for size, hand in hands if size >= _HAND_SHARE * hands[0][0]]


def fit_person(picture: Image.Image) -> dict[str, Point] | None:
    """Joints, in pixels of ``picture``: ``head_top``, ``neck``, ``pelvis``; per side ``a`` and
    ``b`` (the picture's left and right leg and arm, which is nearer is not told): ``hip``,
    ``knee``, ``ankle``, ``toe``, ``shoulder``, ``elbow``, ``wrist``; and ``hand`` when the arm
    is drawn hanging on the body, where its hand is."""

    found = _fit(picture)
    return None if found is None else found[0]


def drawn_hand(picture: Image.Image) -> np.ndarray | None:
    """The dots of the hand that ``fit_person`` finds drawn on the body of ``picture`` (its
    ``hand`` joint), outline and all, as a mask of the picture. ``None`` when no arm is drawn
    hanging on the body."""

    found = _fit(picture)
    return None if found is None else found[1]


def _fit(picture: Image.Image) -> tuple[dict[str, Point], np.ndarray | None] | None:
    rgba = np.asarray(picture.convert("RGBA"))
    mask = rgba[..., 3] > _ALPHA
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
    # A foot drawn a step higher than the other (a figure seen from the front, mid-stride) is
    # missing from the lowest rows: the columns the two legs fill near the ground still part.
    columns = _runs(mask[bottom - round(_FEET_BAND * tall):bottom + 1].any(0), 2 * narrow)
    apart = sorted(sorted(columns, key=lambda r: r[1] - r[0], reverse=True)[:2])
    if len(apart) == 2 and apart[1][0] - apart[0][1] >= 2 * narrow:
        cx = (apart[0][0] + apart[0][1] + apart[1][0] + apart[1][1]) / 4
    else:
        apart = []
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
    soles = [float(bottom), float(bottom)]
    if apart:  # each foot stands where its own ink ends
        feet = [(a + b) / 2 for a, b in apart]
        soles = [float(np.nonzero(mask[:, a:b].any(1))[0].max()) for a, b in apart]
    elif len(runs) >= 2:
        pair = sorted(sorted(runs, key=lambda r: r[1] - r[0], reverse=True)[:2])
        feet = [(a + b) / 2 for a, b in pair]
    else:
        feet = [cx - 0.035 * tall, cx + 0.035 * tall]
    joints: dict[str, Point] = {}
    for tag, foot, sole in zip("ab", feet, soles, strict=True):
        hip_x = cx + 0.6 * (foot - cx)
        joints[f"hip_{tag}"] = (hip_x, hip_y)
        joints[f"knee_{tag}"] = ((hip_x + foot) / 2, (hip_y + sole) / 2 + 0.01 * tall)
        joints[f"ankle_{tag}"] = (foot, sole - 0.05 * tall)
        joints[f"toe_{tag}"] = (foot, sole - 0.01 * tall)
    if hem is not None:  # a coat or dress over the legs: its lowest row
        joints["hem"] = (cx, float(hem))

    # --- neck: the narrowest row between the head and the shoulders
    widths = mask.sum(1).astype(float)
    kernel = np.ones(max(3, round(15 * unit))) / max(3, round(15 * unit))
    smooth = np.convolve(widths, kernel, mode="same")
    lo, hi = top + round(0.25 * tall), top + round(0.55 * tall)
    neck_y = float(lo + int(np.argmin(smooth[lo:hi])))
    # Long black hair down the back widens every row it hangs past: the narrowest one is then
    # where the hair ends, far under the neck, and the shoulders and arms would start at the
    # waist. The figure's own neck is the narrowest row of what is not black crayon.
    body = mask
    own = mask & ~(rgba[..., :3].max(2) < _INK)
    past = slice(lo, round(neck_y) + 1)
    if (mask[past] & ~own[past]).sum() > _HAIR * mask[past].sum() and own[lo:hi].any(1).all():
        bare = np.convolve(own.sum(1).astype(float), kernel, mode="same")
        own_neck = float(lo + int(np.argmin(bare[lo:hi])))
        if neck_y - own_neck > _HAIR_DROP * tall:
            neck_y, body = own_neck, own
    head_x = float(xs[ys < top + 0.12 * tall].mean())
    joints["head_top"] = (head_x, float(top))
    joints["neck"] = (cx + 0.5 * (head_x - cx), neck_y)
    torso = body[round(neck_y + 0.08 * tall):round(hip_y)]
    if torso.any():  # the middle of the body's ink, whichever way the feet point
        cx = float(np.median(np.nonzero(torso)[1]))
    joints["neck"] = (cx + 0.5 * (head_x - cx), neck_y)
    joints["pelvis"] = (cx, hip_y - 0.03 * tall)

    # --- arms: from a shoulder to the farthest ink sideways, else hanging straight down
    shoulder_y = neck_y + 0.06 * tall
    arm_band = body[round(shoulder_y):round(hip_y + 0.05 * tall)]
    out_front: list[float] = []  # the sides an arm is held out to
    drawn: np.ndarray | None = None  # the hand of an arm drawn hanging on the body
    for tag, sign in (("a", -1.0), ("b", 1.0)):
        sx = cx + sign * 0.015 * tall
        joints[f"shoulder_{tag}"] = (sx, shoulder_y)
        hand = None
        if arm_band.size:
            rows, cols = np.nonzero(arm_band)
            side = (cols - cx) * sign > _REACH * tall
            above = body[:round(shoulder_y)]
            high = int(((np.nonzero(above)[1] - cx) * sign > _REACH * tall).sum())
            if side.sum() > 40 and high <= side.sum():  # more ink out there above: long hair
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
    if not out_front:
        # Both arms hang. In a side view the arm is drawn on the body itself, its hand at the hip:
        # the bones go from over that hand down to it, so the arm that lifts is the drawn sleeve
        # and hand, not a strip of the chest or the apron beside it.
        hands = _hands_on_body(
            rgba, body, (round(neck_y - 0.16 * tall), round(neck_y - 0.03 * tall)),
            (round(shoulder_y + 0.04 * tall), round(hip_y + 0.08 * tall)),
            joints["facing"][0], tall)
        if hands:
            # The near arm lies on the body; the far one's hand shows out in front of it.
            near = min(hands, key=lambda dots: abs(float(np.nonzero(dots)[1].mean()) - cx))
            rows, cols = np.nonzero(near)
            hand = (float(cols.mean()), float(rows.mean()))
            # A hanging arm's hand is a little in front of its shoulder.
            over = hand[0] - joints["facing"][0] * _HAND_BACK * tall
            for tag in "ab":
                joints[f"shoulder_{tag}"] = (over, shoulder_y)
                joints[f"elbow_{tag}"] = ((over + hand[0]) / 2, (shoulder_y + hand[1]) / 2)
                joints[f"wrist_{tag}"] = hand
            joints["hand"] = hand
            drawn = (_around(near, 1) > 0) & mask  # with the line drawn round it
    return joints, drawn
