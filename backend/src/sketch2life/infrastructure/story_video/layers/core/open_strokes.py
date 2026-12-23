"""A line drawing cut from the paper keeps only its strokes.

A child draws a bicycle as crayon lines: the paper inside a wheel, between the frame tubes and
along every stroke is cut out with it, as grey-white patches and a pale fringe. Here every pixel
keeps as much of its opacity as its colour is away from the paper's (a soft matte, so light
shading a child laid stays faintly), the pale fringe loses the paper mixed into its colour, and
specks of paper noise apart from the strokes are dropped.

Only a drawing made of thin strokes round paper is changed: a body the child coloured in (a
fish, a painted car) keeps its fill. A solid vehicle (a train, a car: not a frame one rides)
keeps the paper its outline shuts in, so nothing shows through its body; only round holes low
in it, its wheels, open.
"""

from __future__ import annotations

from typing import Final

import numpy as np
from PIL import Image, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.cutout import _labelled

_SHOWN: Final = 128  # an alpha above this is part of the cut
_PAPER_NEAR: Final = 35.0  # a colour this near the paper's is paper: it goes see-through
_STROKE_FROM: Final = 80.0  # a colour this far from the paper's is a stroke: it stays whole
_PAPER_SHARE: Final = 0.2  # a line drawing shows at least this much paper inside its cut
_THIN: Final = 7  # a stroke is thin when this wide a square no longer fits mostly inside it
_THIN_SHARE: Final = 0.35  # ...for all but this share of the stroke pixels
_SPECK: Final = 0.0005  # a lone piece smaller than this share of the cut is paper noise
_NEAR_STROKE: Final = 9  # a small piece within this many pixels of a stroke is crayon grain
_SOFT: Final = 0.6  # the edge of what is kept is softened by this blur radius
_SHUT: Final = 9  # crayon gaps in an outline this wide are shut before its inside is found
_WHEEL_ROUND: Final = (0.75, 1.33)  # a wheel's hole is this near round (width over height)
_WHEEL_FULL: Final = 0.5  # ...fills this much of its box
_WHEEL_LOW: Final = 0.55  # ...lies below this share of the drawing's height
_WHEEL_WIDE: Final = 0.06  # ...and is at least this share of the drawing's width


def paper_of(image: Image.Image) -> np.ndarray | None:
    """The paper's colour inside the cut: the commonest pale grey there, if any."""

    data = np.asarray(image.convert("RGBA")).astype(np.int16)
    rgb, alpha = data[..., :3], data[..., 3]
    shown = alpha > _SHOWN
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    pale = shown & (chroma < 24) & (rgb.mean(axis=2) > 150)
    if pale.sum() < 50:
        return None
    bins = (rgb[pale] // 8).astype(np.int32)
    keys = bins[:, 0] * 1024 + bins[:, 1] * 32 + bins[:, 2]
    common = np.bincount(keys).argmax()
    around = keys == common
    paper: np.ndarray = rgb[pale][around].mean(axis=0)
    return paper


def is_line_drawing(image: Image.Image, paper: np.ndarray) -> bool:
    """Whether ``image`` is thin strokes round paper (not a body coloured in)."""

    data = np.asarray(image.convert("RGBA")).astype(np.float32)
    shown = data[..., 3] > _SHOWN
    if shown.sum() < 100:
        return False
    away = np.linalg.norm(data[..., :3] - paper, axis=2)
    paperish = shown & (away < _PAPER_NEAR)
    if paperish.sum() < _PAPER_SHARE * shown.sum():
        return False
    stroke = shown & (away >= _STROKE_FROM)
    if not stroke.any():
        return False
    mask = Image.fromarray(np.where(stroke, 255, 0).astype(np.uint8), "L")
    cores = np.asarray(mask.filter(ImageFilter.MinFilter(_THIN))) > 0
    return bool(cores.sum() <= _THIN_SHARE * stroke.sum())


def open_strokes(image: Image.Image, solid: bool = False, line: bool = False) -> Image.Image:
    """``image`` (RGBA) with its paper made see-through, if it is a line drawing; else as is.
    A ``solid`` vehicle keeps the paper inside its outline, all but its wheels' holes. A
    ``line`` drawing is known to be one (a bicycle from a character sheet, whose crayon is thick
    and dark): its paper is opened without the check."""

    paper = paper_of(image)
    if paper is None or not (line or is_line_drawing(image, paper)):
        return image
    data = np.asarray(image.convert("RGBA")).astype(np.float32)
    rgb, alpha = data[..., :3], data[..., 3] / 255
    away = np.linalg.norm(rgb - paper, axis=2)
    keep = np.clip((away - _PAPER_NEAR) / (_STROKE_FROM - _PAPER_NEAR), 0.0, 1.0)
    # What the crayon laid, without the paper showing through it (a pale fringe turns crayon).
    share = np.maximum(keep, 1e-3)[..., None]
    pure = np.clip(paper + (rgb - paper) / share, 0, 255)
    rgb = np.where(keep[..., None] > 0, pure, rgb)
    alpha = alpha * keep
    alpha = _without_specks(alpha, int((data[..., 3] > _SHOWN).sum()))
    soft = Image.fromarray(np.rint(alpha * 255).astype(np.uint8), "L")
    soft = soft.filter(ImageFilter.GaussianBlur(_SOFT))
    softened = np.asarray(soft).astype(np.float32) / 255
    alpha = np.where(alpha > 0.9, alpha, np.minimum(softened, alpha + 0.15))
    if solid:
        inside = _shut_in(alpha > 0.5)
        rgb = np.where((inside & (alpha < 1.0))[..., None],
                       rgb * alpha[..., None] + paper * (1 - alpha[..., None]), rgb)
        alpha = np.where(inside, 1.0, alpha)
    out = np.dstack([rgb, alpha * 255])
    return Image.fromarray(np.rint(np.clip(out, 0, 255)).astype(np.uint8), "RGBA")


def _shut_in(shown: np.ndarray) -> np.ndarray:
    """What the outline of ``shown`` shuts in (its gaps closed first), but for the holes of its
    wheels: round, low and large enough."""

    height, width = shown.shape
    mask = Image.fromarray(np.where(shown, 255, 0).astype(np.uint8), "L")
    closed = mask.filter(ImageFilter.MaxFilter(_SHUT)).filter(ImageFilter.MinFilter(_SHUT))
    framed = Image.new("L", (width + 2, height + 2), 0)
    framed.paste(closed, (1, 1))
    open_ = Image.fromarray(np.where(np.asarray(framed) > 0, 0, 255).astype(np.uint8), "L")
    rows = np.nonzero(shown.any(axis=1))[0]
    cols = np.nonzero(shown.any(axis=0))[0]
    if rows.size == 0:
        return np.zeros(shown.shape, dtype=bool)
    top, tall = int(rows[0]), int(rows[-1] - rows[0] + 1)
    wide = int(cols[-1] - cols[0] + 1)
    inside = np.zeros((height + 2, width + 2), dtype=bool)
    for runs in _labelled(open_, corners=False):
        if any(row == 0 for row, _start, _end in runs):
            continue  # the paper round the drawing
        ys = [row for row, _s, _e in runs]
        xs = [x for _r, start, end in runs for x in (start, end)]
        across, down = max(xs) - min(xs), max(ys) - min(ys) + 1
        area = sum(end - start for _r, start, end in runs)
        middle = (sum(ys) / len(ys)) - 1 - top
        wheel = (_WHEEL_ROUND[0] <= across / max(down, 1) <= _WHEEL_ROUND[1]
                 and area >= _WHEEL_FULL * across * down and middle >= _WHEEL_LOW * tall
                 and across >= _WHEEL_WIDE * wide)
        if not wheel:
            for row, start, end in runs:
                inside[row, start:end] = True
    shut: np.ndarray = inside[1:-1, 1:-1] | (np.asarray(closed) > 0) & ~shown
    return shut


def _without_specks(alpha: np.ndarray, area: int) -> np.ndarray:
    """``alpha`` without the small pieces that lie apart from every stroke."""

    shown = Image.fromarray(np.where(alpha > 0.5, 255, 0).astype(np.uint8), "L")
    pieces = _labelled(shown)
    least = max(4, round(_SPECK * area))
    small = [runs for runs in pieces if sum(end - start for _r, start, end in runs) < least]
    if not small:
        return alpha
    large = np.zeros(alpha.shape, dtype=np.uint8)
    for runs in pieces:
        if sum(end - start for _r, start, end in runs) >= least:
            for row, start, end in runs:
                large[row, start:end] = 255
    near = np.asarray(Image.fromarray(large, "L").filter(
        ImageFilter.MaxFilter(2 * _NEAR_STROKE + 1))) > 0
    kept = alpha.copy()
    for runs in small:
        if not any(near[row, start:end].any() for row, start, end in runs):
            for row, start, end in runs:
                kept[row, start:end] = 0.0
    # The faint pixels round a dropped speck go with it.
    faint = (kept <= 0.5) & ~near
    kept[faint] = 0.0
    return kept
