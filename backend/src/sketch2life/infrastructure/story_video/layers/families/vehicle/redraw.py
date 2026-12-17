"""The clean redraw of a drawn vehicle: cut from its white background by code.

The design comes from the image model (``infrastructure.gemini.designer``). It is used only when
this cut finds one solid subject on white; otherwise the child's own cut is used as before.
"""

from __future__ import annotations

from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.art import vehicle_subject
from sketch2life.infrastructure.story_video.layers.core.cutout import pieces_of
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask

_WHITE: Final = 232  # a channel at least this high on every side is the plain background
_LEAST: Final = 0.04  # of the picture: a smaller subject is not a design
_MOST: Final = 0.80
FAITHFUL: Final = 0.85  # the owner's least match of a redraw to its cut (shape and colours)
_GRID: Final = (64, 32)  # silhouettes are compared at this size
_CELLS: Final = (4, 2)  # colours are compared region by region
_EACH: Final = 0.70  # no single measure may fall below this
_PART: Final = 0.04  # of the largest piece: smaller ones are specks, not parts
_PALE: Final = 226  # crayon gaps: a pixel this light on every channel is the paper between strokes


def design_mask(design: Image.Image) -> Image.Image | None:
    """The subject's mask on the design: what the white around the picture's edge does not reach.

    White shut inside the outline (windows) stays with the subject; the pale fringe at the
    outline is taken off, so no sticker rim is left round it. ``None`` when the picture is not
    one subject on white.
    """

    rgb = design.convert("RGB")
    red, green, blue = rgb.split()
    low = ImageChops.darker(ImageChops.darker(red, green), blue)
    white = low.point(lambda value: 255 if value >= _WHITE else 0)
    framed = Image.new("L", (rgb.width + 2, rgb.height + 2), 255)
    framed.paste(white, (1, 1))
    ImageDraw.floodfill(framed, (0, 0), 128)
    outside = framed.crop((1, 1, rgb.width + 1, rgb.height + 1)).point(
        lambda value: 255 if value == 128 else 0
    )
    solid = ImageChops.invert(outside)
    pieces = pieces_of(solid, 0.0)
    if not pieces:
        return None
    largest = max(part.histogram()[255] for part in pieces)
    subject = Image.new("L", rgb.size)
    for part in pieces:  # tyres often stand apart, in arches of white
        if part.histogram()[255] >= _PART * largest:
            subject = ImageChops.lighter(subject, part)
    area = subject.histogram()[255]
    if not _LEAST * rgb.width * rgb.height <= area <= _MOST * rgb.width * rgb.height:
        return None
    return subject.filter(ImageFilter.MinFilter(3))


def design_wheels(design: Image.Image, mask: Image.Image) -> list[PartMask] | None:
    """The tyres on a redraw, over the whole picture: found as on a drawing, or else the two
    round pieces that stand apart low under the body. ``None`` without a pair.
    """

    found = vehicle_subject(design)
    if found is not None:
        return found[1]
    bounds = mask.getbbox()
    if bounds is None:
        return None
    low = (bounds[1] + bounds[3]) / 2
    round_ones = []
    for part in pieces_of(_solid(mask), 0.0):
        box = part.getbbox()
        if box is None:
            continue
        wide, tall = box[2] - box[0], box[3] - box[1]
        if .75 <= wide / tall <= 1.33 and (box[1] + box[3]) / 2 > low:
            round_ones.append((wide * tall, box))
    if len(round_ones) < 2:
        return None
    wheels = []
    for _area, box in sorted(sorted(round_ones, reverse=True)[:2], key=lambda item: item[1]):
        wheel = Image.new("L", design.size)
        ImageDraw.Draw(wheel).ellipse(box, fill=255)
        wheels.append(PartMask("wheel", wheel))
    return wheels


def _solid(mask: Image.Image) -> Image.Image:
    return mask.convert("L").point(lambda value: 255 if value > 128 else 0)


def _cell_colours(rgb: np.ndarray, inside: np.ndarray) -> list[tuple[float, np.ndarray | None]]:
    """Per region: how much of it is subject, and its dominant (median) crayon colour."""

    rows, cols = _CELLS[1], _CELLS[0]
    height, width = inside.shape
    found: list[tuple[float, np.ndarray | None]] = []
    for row in range(rows):
        for col in range(cols):
            area = (slice(row * height // rows, (row + 1) * height // rows),
                    slice(col * width // cols, (col + 1) * width // cols))
            here = inside[area]
            share = float(here.mean()) if here.size else 0.0
            pixels = rgb[area][here]
            if not len(pixels):
                found.append((share, None))
                continue
            coloured = pixels[pixels.min(axis=1) < _PALE]
            chosen = coloured if len(coloured) >= 0.15 * len(pixels) else pixels
            found.append((share, np.median(chosen, axis=0)))
    return found


def fidelity_scores(
    reference: Image.Image, design: Image.Image, mask: Image.Image,
) -> dict[str, float]:
    """How well a redraw keeps its reference cut, each 0..1: the outline's overlap, the
    proportions, and the dominant colour of each region. Neither picture is mirrored: the
    redraw must face the same way.
    """

    ref_mask = _solid(reference.getchannel("A") if reference.mode == "RGBA" else
                      Image.new("L", reference.size, 255))
    new_mask = _solid(mask)
    ref_box, new_box = ref_mask.getbbox(), new_mask.getbbox()
    if ref_box is None or new_box is None:
        return {"silhouette": 0.0, "proportions": 0.0, "colours": 0.0, "score": 0.0}
    ref_aspect = (ref_box[2] - ref_box[0]) / (ref_box[3] - ref_box[1])
    new_aspect = (new_box[2] - new_box[0]) / (new_box[3] - new_box[1])
    proportions = min(ref_aspect, new_aspect) / max(ref_aspect, new_aspect)
    shapes = [
        np.asarray(_solid(m.crop(b).resize(_GRID, Image.Resampling.BILINEAR))) > 0
        for m, b in ((ref_mask, ref_box), (new_mask, new_box))
    ]
    union = np.logical_or(*shapes).sum()
    silhouette = float(np.logical_and(*shapes).sum() / union) if union else 0.0
    cells = []
    for picture, m, b in ((reference, ref_mask, ref_box), (design, new_mask, new_box)):
        rgb = np.asarray(picture.convert("RGB").crop(b).resize(
            (128, 64), Image.Resampling.BILINEAR), dtype=np.float32)
        inside = np.asarray(_solid(m.crop(b).resize((128, 64), Image.Resampling.BILINEAR))) > 0
        cells.append(_cell_colours(rgb, inside))
    weight = matched = 0.0
    for (share, ref_colour), (_other, new_colour) in zip(*cells, strict=True):
        if ref_colour is None or share < 0.05:
            continue
        weight += share
        if new_colour is not None:
            distance = float(np.linalg.norm(ref_colour - new_colour)) / 255.0
            matched += share * max(0.0, 1.0 - distance / 0.6)
    colours = matched / weight if weight else 0.0
    score = (silhouette + proportions + colours) / 3
    weakest = min(silhouette, proportions, colours)
    if weakest < _EACH:  # one part far off is not made up for by the others
        score = weakest
    return {"silhouette": silhouette, "proportions": proportions, "colours": colours,
            "score": score}


def fidelity(reference: Image.Image, design: Image.Image, mask: Image.Image) -> float:
    """One number for ``fidelity_scores``: at least ``FAITHFUL`` keeps the redraw."""

    return fidelity_scores(reference, design, mask)["score"]


__all__ = ["FAITHFUL", "design_mask", "design_wheels", "fidelity", "fidelity_scores"]
