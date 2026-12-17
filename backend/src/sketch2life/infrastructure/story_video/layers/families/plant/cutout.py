"""A plant cut from the drawing with the stem and leaves that hold its flower, standing on its own
stem above the grass it grows from."""

from __future__ import annotations

from typing import Final

from PIL import Image, ImageChops, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.art import paper_mask
from sketch2life.infrastructure.story_video.layers.core.cutout import (
    _labelled,
    _measured,
    _painted,
    filled_in,
)

_PLANT_SAMPLE: Final = 420  # the longer side a plant's shape is measured at
_GRASS_WIDE: Final = 0.5  # a row of grass spans this share of the plant's width
_GRASS_LOW: Final = (0.02, 0.35)  # the grass edge is this share of the plant's height
_GRASS_NECK: Final = 0.3  # just above the grass only the stem is left: this share of the width
_GRASS_GREEN: Final = 0.75  # of the edge's crayon is green: a pot or a hill is not grass


def plant_subject_mask(
    drawing: Image.Image, drawn: Image.Image, chosen: Image.Image
) -> Image.Image:
    """A plant with the stem and leaves that hold its flower, down to the grass it grows from.

    ``chosen`` is the outlined part alone: a strongly coloured flower head counts as an outline
    while its green stem does not, which would leave the head floating. ``drawn`` is everything
    drawn. The plant is the drawn piece that holds the chosen part; a green edge of grass across
    its foot is left on the paper so that the plant stands on its own stem.
    """
    small = drawn.convert("L").point([0] * 128 + [255] * 128)
    small.thumbnail((_PLANT_SAMPLE, _PLANT_SAMPLE), Image.Resampling.NEAREST)
    held = chosen.convert("L").resize(small.size, Image.Resampling.NEAREST)

    def area(mask: Image.Image) -> int:
        return int(mask.histogram()[255])

    def holding(mask: Image.Image) -> Image.Image | None:
        pieces = sorted(_labelled(mask), key=lambda runs: _measured(runs).area, reverse=True)[:6]
        painted = [_painted(mask.size, runs) for runs in pieces]
        return max(painted, key=lambda piece: area(ImageChops.darker(piece, held)), default=None)

    plant = holding(small)
    if plant is None or (box := plant.getbbox()) is None:
        return chosen
    left, top, right, bottom = box
    wide, tall = right - left, bottom - top
    spans = []
    for y in range(top, bottom):
        row = plant.crop((left, y, right, y + 1)).getbbox()
        spans.append(0 if row is None else row[2] - row[0])
    low = len(spans)  # a few stray rows may lie under the grass
    while low > len(spans) - _GRASS_LOW[0] * tall - 1 and spans[low - 1] < _GRASS_WIDE * wide:
        low -= 1
    edge = low
    while edge > 0 and spans[edge - 1] >= _GRASS_WIDE * wide:
        edge -= 1
    neck = spans[max(0, edge - max(3, tall // 20)):edge]
    if (
        _GRASS_LOW[0] * tall <= low - edge <= _GRASS_LOW[1] * tall
        and neck and min(neck) < _GRASS_NECK * wide
    ):
        band = (left, top + edge, right, bottom)
        inked = plant.crop(band)
        colours = drawing.convert("RGB").resize(small.size).crop(band)
        coloured, green = Image.new("L", inked.size), Image.new("L", inked.size)
        pixels = list(colours.getdata())
        coloured.putdata([255 if max(pixel) - min(pixel) > 40 else 0 for pixel in pixels])
        green.putdata([
            255 if max(r, g, b) - min(r, g, b) > 40 and g > r * 1.15 and g > b * 1.15 else 0
            for r, g, b in pixels
        ])
        marked = area(ImageChops.darker(coloured, inked))
        if marked and area(ImageChops.darker(green, inked)) >= _GRASS_GREEN * marked:
            # The tallest blades beside the stem end where only the stem is left.
            stem, limit = min(neck), edge - len(neck)
            while edge > limit and spans[edge - 1] > 1.5 * stem + 2:
                edge -= 1
            standing = plant.copy()
            standing.paste(0, (0, top + edge, standing.width, standing.height))
            plant = holding(standing) or plant
    # Everything drawn has a rim of bare paper around it; keep the crayon and the ink only.
    sample = drawing.convert("RGB").resize(small.size, Image.Resampling.BOX)
    crayon = Image.new("L", small.size)
    crayon.putdata([
        255 if max(pixel) - min(pixel) > 40 or sum(pixel) < 345 else 0
        for pixel in list(sample.getdata())
    ])
    crayon = crayon.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    trimmed = holding(ImageChops.darker(plant, ImageChops.lighter(crayon, held)))
    if trimmed is not None:
        plant = filled_in(trimmed)  # paper showing between crayon strokes stays in the plant
    mask = (
        chosen if area(plant) < area(held)
        else plant.resize(drawing.size, Image.Resampling.NEAREST)
    )
    # Downsampling and the outline mask can both carry a rim of paper. Intersect
    # with the filled ink outline at the drawing's resolution to keep interior texture.
    clean = ImageChops.darker(mask, paper_mask(drawing))
    return clean if area(clean) >= 0.6 * area(mask) else mask

