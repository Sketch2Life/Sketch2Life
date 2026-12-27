"""A walk drawn by code from one standing side view: each leg that reaches the ground is cut off
under the body and swung straight from its hip. The same picture always gives the same frames.
"""

from __future__ import annotations

import math
from typing import Final

import numpy as np
from PIL import Image, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.cutout import pieces_of

_FRAMES: Final = 8
_SWING: Final = math.radians(13)
_LIFT: Final = 0.10  # of the leg's length: how high the foot comes off the ground going forward
# A person drawn with one leg shows only a short shin under its clothes, so it steps wider.
_ONE_LEG_SWING: Final = math.radians(24)
_ONE_LEG_LIFT: Final = 0.22
_UPRIGHT: Final = 1.4  # a figure this much taller than wide is a person, not an animal
_ANKLE: Final = 0.08  # of a person's height: a row through the legs, above the shoes
_WIDENS: Final = 1.3
_SHORTEST: Final = 0.10  # of the figure's height: shorter than this there is no leg to swing
_HIGHEST: Final = 0.50  # of the figure's height: no leg is cut above this
_GROUND: Final = 0.08  # of the figure's height: a leg ends this close to the lowest point
_GAP: Final = 0.015  # of the figure's width: the two strokes of one leg are this close
# Legs counted from the left. Four step in diagonal pairs, two one after the other.
_TURNS: Final = {2: (0.0, 0.5), 4: (0.0, 0.5, 0.5, 0.0)}


def _legs_below(solid: Image.Image, top: int, bottom: int, high: int) -> list[np.ndarray]:
    """The separate pieces under ``top`` that stand on the ground, from left to right."""

    under = Image.new("L", solid.size)
    under.paste(solid.crop((0, top, solid.width, bottom)), (0, top))
    found = []
    for piece in pieces_of(under, 0.0):
        box = piece.getbbox()
        if box and box[3] >= bottom - _GROUND * high and box[3] - box[1] >= 0.6 * (bottom - top):
            found.append((box[0], np.asarray(piece) > 127))
    return [mask for _left, mask in sorted(found, key=lambda item: item[0])]


def _own(leg: np.ndarray, hip: int, bottom: int) -> np.ndarray:
    """``leg`` without the body's outline that runs sideways under the hip row."""

    runs = [(y, np.flatnonzero(leg[y])) for y in range(hip, bottom)]
    low = [(y, run) for y, run in runs if run.size and y >= hip + (bottom - hip) // 3]
    if len(low) < 2:
        return leg
    rows = np.array([y for y, _run in low])
    middles = np.array([(run[0] + run[-1]) / 2 for _y, run in low])
    slope, start = np.polyfit(rows, middles, 1)
    half = 0.65 * float(np.median([run[-1] - run[0] for _y, run in low])) + 2
    kept = leg.copy()
    columns = np.arange(leg.shape[1])
    for y in range(hip, int(rows[0])):  # the foot below may be wider than the leg
        kept[y] &= np.abs(columns - (slope * y + start)) <= half
    return kept


def _span(row: np.ndarray) -> int:
    columns = np.flatnonzero(row)
    return 0 if columns.size == 0 else int(columns[-1] - columns[0])


def straight_walk(still: Image.Image) -> list[Image.Image] | None:
    """Eight walk frames of ``still``, or ``None`` when two or four legs cannot be told apart."""

    figure = still.convert("RGBA")
    alpha = figure.getchannel("A").point(lambda value: 255 if value > 127 else 0)
    box = alpha.getbbox()
    if box is None:
        return None
    high, wide, bottom = box[3] - box[1], box[2] - box[0], box[3]
    reach = max(3, round(_GAP * wide)) | 1
    solid = alpha.filter(ImageFilter.MaxFilter(reach))
    best: tuple[int, int, list[np.ndarray]] | None = None  # legs, hip row, their masks
    step = max(1, high // 60)
    for top in range(bottom - round(_SHORTEST * high), bottom - round(_HIGHEST * high), -step):
        legs = _legs_below(solid, top, bottom, high)
        if len(legs) in _TURNS and (best is None or len(legs) >= best[0]):
            best = (len(legs), top, legs)  # the highest row with the most legs
    swing, raised = _SWING, _LIFT
    if best is None and high > _UPRIGHT * wide:
        # Seen from the side the two legs of a person are drawn as one: it is used twice, the
        # near one over the far one, stepping in turn.
        # Only up to where the figure widens: a coat, a skirt or a thing held is not a leg.
        rows = np.asarray(solid) > 127
        ankle = bottom - round(_ANKLE * high)
        narrow = _span(rows[ankle])
        for top in range(ankle, bottom - round(_HIGHEST * high), -step):
            if _span(rows[top]) > _WIDENS * narrow:
                break
            legs = _legs_below(solid, top, bottom, high)
            if len(legs) == 1:
                best = (2, top, legs * 2)
                swing, raised = _ONE_LEG_SWING, _ONE_LEG_LIFT
    if best is None:
        return None
    count, hip, masks = best
    masks = [_own(mask, hip, bottom) for mask in masks]

    pixels = np.asarray(figure).copy()
    overlap = max(2, high // 40)  # the leg reaches up under the body, so no gap opens at the hip
    side = round(high * math.sin(swing)) + 2
    size = (figure.width + 2 * side, figure.height)
    legs: list[tuple[Image.Image, tuple[float, float], int]] = []
    for mask in masks:
        columns = np.flatnonzero(mask[hip])
        if columns.size == 0:
            return None
        whole = mask.copy()
        whole[hip - overlap:hip] = mask[hip]  # straight up from the cut
        cut = pixels.copy()
        cut[..., 3] = np.where(whole, cut[..., 3], 0)
        layer = Image.new("RGBA", size)
        layer.paste(Image.fromarray(cut), (side, 0))
        pivot = (side + float(columns.mean()), float(hip))
        legs.append((layer.convert("RGBa"), pivot, bottom - hip))
    for mask in masks:
        pixels[..., 3] = np.where(mask, 0, pixels[..., 3])
    body = Image.new("RGBA", size)
    body.paste(Image.fromarray(pixels), (side, 0))

    frames = []
    for number in range(_FRAMES):
        frame = Image.new("RGBA", size)
        for (layer, pivot, length), turn in reversed(list(zip(legs, _TURNS[count], strict=True))):
            phase = 2 * math.pi * (number / _FRAMES + turn)
            lift = raised * length * max(0.0, math.cos(phase))
            turned = layer.rotate(
                math.degrees(swing) * math.sin(phase), Image.Resampling.BICUBIC,
                center=pivot, translate=(0, -lift),
            )
            frame.alpha_composite(turned.convert("RGBA"))
        frame.alpha_composite(body)
        frames.append(frame.crop(frame.getbbox()))
    return frames


__all__ = ["straight_walk"]
