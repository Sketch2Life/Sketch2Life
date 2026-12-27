"""A fish swimming from its fixed joints: the body bends in a wave from the mouth to the tail
base, the tail fin swings about the tail base and its two lobes open and close, the back and belly
fins sway. One smooth warp of the one picture, so there is no gap, no snap and no style drift.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any, Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

_SCALE: Final = 1000.0
_REQUIRED: Final = ("mouth", "body_mid", "tail_base", "tail_top", "tail_bottom")
BEAT_HZ: Final = 1.25  # tail beats per second (a period of 0.8 s)
_BODY_SWING: Final = 0.045  # of the fish's height, the body's sideways swing at the tail base
_BODY_LAG: Final = 1.6  # radians the tail base is behind the head in the body's wave
_TAIL_SWING: Final = math.radians(25)  # the tail fin about the tail base
_TAIL_LAG: Final = 0.9  # radians the tail fin is behind the tail base
_LOBE_SPREAD: Final = math.radians(9)  # the lobes open and close by this much
_FIN_SWAY: Final = math.radians(7)
_BLEND: Final = 0.10  # of the length from mouth to tail base: where the fin turns in
_MARGIN: Final = 0.22  # of the fish's height, kept above and below for the swing


def usable(rig: Mapping[str, Any] | None) -> bool:
    """Whether a rig names the joints a swim needs."""

    if not rig or rig.get("class") != "fish":
        return False
    return all(
        isinstance(rig.get(name), list) and len(rig[name]) == 2 for name in _REQUIRED
    )


def filled(picture: Image.Image) -> Image.Image:
    """The fish with the holes of its cut closed: the white paper inside a fin that the cut took
    away shows the water through it, a pale streak that is not in the drawing. Holes and narrow
    slits inside the outline take the colour of the paper."""

    solid = picture.getchannel("A").point(lambda value: 255 if value > 40 else 0)
    reach = max(3, round(0.012 * picture.width)) | 1
    # A clear border all round: the fish touches the edges of its picture, which would cut the
    # water outside it into parts that the fill cannot reach from one corner.
    pad = reach + 2
    padded = Image.new("L", (solid.width + 2 * pad, solid.height + 2 * pad), 0)
    padded.paste(solid, (pad, pad))
    closed_wide = padded.filter(ImageFilter.MaxFilter(reach)).filter(ImageFilter.MinFilter(reach))
    outside = ImageChops.invert(closed_wide)
    ImageDraw.floodfill(outside, (0, 0), 128)  # what the border reaches is outside
    box = (pad, pad, pad + solid.width, pad + solid.height)
    closed = closed_wide.crop(box)
    outside = outside.crop(box)
    holes = outside.point(lambda value: 255 if value == 255 else 0)
    new = ImageChops.add(holes, ImageChops.subtract(closed, solid))
    if new.getbbox() is None:
        return picture
    pixels = np.asarray(picture.convert("RGBA"))
    paper = (pixels[..., 3] > 200) & (pixels[..., :3].min(axis=2) > 225)
    colour = (
        np.rint(pixels[paper][:, :3].mean(axis=0)).astype(np.uint8) if paper.any()
        else np.array([250, 248, 244], np.uint8)
    )
    patch = Image.new("RGBA", picture.size, (*(int(v) for v in colour), 255))
    patch.putalpha(new)
    result = picture.copy()
    result.alpha_composite(patch)
    return result


def _smooth(value: np.ndarray | float) -> np.ndarray | float:
    clipped = np.clip(value, 0.0, 1.0)
    return clipped * clipped * (3 - 2 * clipped)


def _point(rig: Mapping[str, Any], name: str, size: tuple[int, int]) -> tuple[float, float] | None:
    at = rig.get(name)
    if not isinstance(at, list) or len(at) != 2:
        return None
    return at[0] * size[0] / _SCALE, at[1] * size[1] / _SCALE


def swum(
    picture: Image.Image, rig: Mapping[str, Any], facing: str, seconds: float, amount: float,
) -> Image.Image:
    """``picture`` (a fish as drawn, taller by the margin on both sides afterwards) swimming at
    ``seconds`` on the video's clock; ``amount`` (0-1) is how hard it swims."""

    width, height = picture.size
    margin = math.ceil(_MARGIN * height)
    mirrored = facing == "right"  # the rig was placed on the fish looking left

    def place(name: str) -> tuple[float, float] | None:
        at = _point(rig, name, picture.size)
        if at is None:
            return None
        return (width - at[0] if mirrored else at[0]), at[1]

    mouth, base = place("mouth"), place("tail_base")
    top, bottom = place("tail_top"), place("tail_bottom")
    assert mouth is not None and base is not None and top is not None and bottom is not None
    sign = 1.0 if base[0] >= mouth[0] else -1.0  # the way from the head to the tail
    length = max(abs(base[0] - mouth[0]), 1.0)
    phase = 2 * math.pi * BEAT_HZ * seconds
    swing = _BODY_SWING * height * amount
    tail_turn = _TAIL_SWING * amount * math.sin(phase - _BODY_LAG - _TAIL_LAG)
    spread = _LOBE_SPREAD * amount * math.sin(phase - _BODY_LAG - _TAIL_LAG - 0.8)
    reach = max(abs(top[1] - base[1]), abs(bottom[1] - base[1]), 1.0)

    def drop(x: np.ndarray) -> np.ndarray:
        along = np.clip(sign * (x - mouth[0]) / length, 0.0, 1.0)
        # The head stays; the bend grows to the tail base.
        return swing * along ** 1.3 * np.sin(phase - _BODY_LAG * along)

    ys, xs = np.mgrid[0:height + 2 * margin, 0:width].astype(np.float32)
    ys = ys - margin
    pivot_y = base[1] + float(drop(np.array([base[0]]))[0])
    # Out to source, the tail first: undo the turn of the fin and of its lobes.
    behind = _smooth((sign * (xs - base[0]) / (_BLEND * length) + 1) / 2)
    lobe = np.clip((pivot_y - ys) / reach, -1.0, 1.0)
    angle = behind * (tail_turn + spread * lobe)
    dx, dy = xs - base[0], ys - pivot_y
    cos, sin = np.cos(-angle), np.sin(-angle)
    turned_x = base[0] + dx * cos - dy * sin
    turned_y = pivot_y + dx * sin + dy * cos
    near_tail = behind > 0
    src_x = np.where(near_tail, turned_x, xs)
    src_y = np.where(near_tail, turned_y, ys)
    # The back and belly fins sway sideways about their roots.
    for root_name, tip_name, phase_shift in (("dorsal_root", "dorsal_tip", 1.1),
                                              ("belly_fin_root", "belly_fin_tip", 2.3)):
        root, tip = place(root_name), place(tip_name)
        if root is None or tip is None or abs(tip[1] - root[1]) < 1:
            continue
        along = np.clip((ys - root[1]) / (tip[1] - root[1]), 0.0, 1.0)
        near = np.exp(-(((xs - root[0]) / (0.22 * length)) ** 2))
        sway = _FIN_SWAY * amount * math.sin(phase + phase_shift)
        src_x = src_x - math.tan(sway) * (tip[1] - root[1]) * along ** 2 * near
    src_y = src_y - drop(src_x)
    return _sampled(picture, src_x, src_y + 0.0, margin)


def _sampled(
    picture: Image.Image, src_x: np.ndarray, src_y: np.ndarray, margin: int,
) -> Image.Image:
    """Bilinear sample of ``picture`` (premultiplied, so a clear edge does not bleed)."""

    pixels = np.asarray(picture.convert("RGBa"), dtype=np.float32)
    height, width = pixels.shape[:2]
    x = np.clip(src_x, 0, width - 1.001)
    y_in = src_y
    inside = (y_in >= 0) & (y_in <= height - 1.001) & (src_x >= 0) & (src_x <= width - 1.001)
    y = np.clip(y_in, 0, height - 1.001)
    x0, y0 = x.astype(np.int32), y.astype(np.int32)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    mixed = (
        pixels[y0, x0] * (1 - fx) * (1 - fy) + pixels[y0, x0 + 1] * fx * (1 - fy)
        + pixels[y0 + 1, x0] * (1 - fx) * fy + pixels[y0 + 1, x0 + 1] * fx * fy
    )
    mixed = mixed * inside[..., None]
    shown = Image.fromarray(np.rint(mixed).astype(np.uint8), "RGBa").convert("RGBA")
    assert shown.size == (width, height + 2 * margin)
    return shown
