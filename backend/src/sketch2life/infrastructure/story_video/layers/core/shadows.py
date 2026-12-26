"""A coloured drawing keeps no grey smudge of the paper apart from it.

A photo of a crumpled page has soft grey creases and shadows. Where one lies just outside a
coloured drawing, a cut can take it in: a grey speck that then moves with the subject (under a
plane's wing). A broad patch outside what the crayon lines enclose that holds no colour and is
not dark ink (a tyre or a pencil line) is such a smudge and is left out, from the picture and
from every part mask. A drawing done in grey or black keeps all of it.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.cutout import filled_in
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask, binary

_COLOURED: Final = 40  # channel spread: a crayon colour, not grey paper
_DRAWING_COLOURED: Final = 0.2  # share of the drawing in colour: it is a coloured one
_INK: Final = 110  # darker than this mean (0-255) is ink, not a paper shadow
_CLOSE: Final = 0.012  # of the drawing's size: gaps in a crayon outline this wide are closed
_BLOB: Final = 0.012  # of the drawing's size: a pale patch at least this thick is a smudge
_MOST_DROPPED: Final = 0.03  # of the drawing: more pale outside the lines is drawn on purpose
_RIM: Final = 3  # blob widths round a smudge in which its dark grains go with it


def without_paper_shadows(
    art: SubjectArt, masks: list[PartMask],
) -> tuple[SubjectArt, list[PartMask]]:
    """``art`` and ``masks`` without the colourless pale blobs outside what the crayon encloses."""

    if art.whole_card:
        return art, masks
    alpha = binary(art.image.getchannel("A"))
    rgb = np.asarray(art.image.convert("RGB")).astype(np.int16)
    shown = np.asarray(alpha) > 0
    if not shown.any():
        return art, masks
    colour = (rgb.max(axis=2) - rgb.min(axis=2)) > _COLOURED
    if colour[shown].mean() < _DRAWING_COLOURED:
        return art, masks  # drawn in grey or black: every grey piece may be meant
    inked = Image.fromarray(np.where(colour & shown, 255, 0).astype(np.uint8), "L")
    close = max(3, round(min(alpha.size) * _CLOSE)) | 1
    enclosed = np.asarray(filled_in(
        inked.filter(ImageFilter.MaxFilter(close)).filter(ImageFilter.MinFilter(close))
    )) > 0
    pale = shown & ~enclosed & ~colour & (rgb.mean(axis=2) > _INK)
    blob = max(3, round(min(alpha.size) * _BLOB)) | 1
    # Only broad pale patches: the thin pale fringe along a cut edge stays as it is.
    lumps = Image.fromarray(np.where(pale, 255, 0).astype(np.uint8), "L").filter(
        ImageFilter.MinFilter(blob)).filter(ImageFilter.MaxFilter(blob + 4))
    dropped = (np.asarray(lumps) > 0) & shown & ~enclosed & ~colour
    if not dropped.any() or dropped.sum() > _MOST_DROPPED * shown.sum():
        return art, masks
    # The darker grains of a smudge (a crease's dots) lie at its rim, outside the lines: they go
    # with it, so no speck stays to move with the subject.
    rim = np.asarray(Image.fromarray(np.where(dropped, 255, 0).astype(np.uint8), "L").filter(
        ImageFilter.MaxFilter(_RIM * blob))) > 0
    dropped |= rim & shown & ~enclosed
    keep = Image.fromarray(np.where(dropped, 0, 255).astype(np.uint8), "L")
    image = art.image.copy()
    image.putalpha(ImageChops.darker(image.getchannel("A"), keep))
    kept_masks = [
        replace(part, mask=ImageChops.darker(part.mask, keep))
        if part.mask.size == keep.size else part
        for part in masks
    ]
    return replace(art, image=image), kept_masks
