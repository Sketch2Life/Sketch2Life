"""Where the water lies in a backdrop: the band a boat floats in and water plants grow in."""

from __future__ import annotations

from typing import Final

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.backdrop import Backdrop

# Of the height: a picture under water, from the surface to the bed. The weeds and the light
# painted in it are no shore, so its band is not read from its colours.
UNDER_WATER: Final = (0.10, 0.89)


def _water_colour(pixel: tuple[int, int, int]) -> bool:
    red, green, blue = pixel
    return blue > red + 5 and blue >= green - 8


def _water_band(backdrop: Backdrop) -> tuple[float, float] | None:
    """Find the lowest broad blue-green band near the middle of a backdrop.

    Use the interior of the band so small waves and rocking stay clear of the shore.
    A picture with no such band falls back to its ground line: a video is never lost for it.
    """
    if len(backdrop.layers) > 1:
        if backdrop.place == "beach":
            return .43, backdrop.ground_y - .07
        if backdrop.place == "pond":
            return .53, backdrop.ground_y - .04
        if backdrop.place == "water":
            return 0.0, .89
        if backdrop.place == "open_water":
            return .50, 1.0
    sample = backdrop.at(0).convert("RGB").resize((80, 100), Image.Resampling.BOX)
    first = 0 if backdrop.place == "water" else 36
    rows = []
    for y in range(first, 100):
        pixels = [sample.getpixel((x, y)) for x in range(25, 55)]
        rows.append(sum(_water_colour(pixel) for pixel in pixels) >= 15)
    bands = []
    start = None
    for index, is_water in enumerate([*rows, False]):
        if is_water and start is None:
            start = index + first
        elif not is_water and start is not None:
            if index + first - start >= 6:
                bands.append((start, index + first))
            start = None
    if not bands:
        return None
    top, bottom = bands[-1]
    if backdrop.place == "beach" and top < 40:
        # A blue sky can join the sea; find the darker shoreline-facing band.
        brightness = [sum(sum(sample.getpixel((x, y))) for x in range(25, 55)) / 90
                      for y in range(100)]
        candidates = range(max(top + 4, 32), min(bottom - 6, 55))
        split = max(candidates, key=lambda y: sum(brightness[y - 4:y])
                    - sum(brightness[y:y + 4]), default=top)
        drop = sum(brightness[split - 4:split]) - sum(brightness[split:split + 4])
        if split != top and drop > 40:
            top = split
    return top / 100, bottom / 100


def _water_span(backdrop: Backdrop, band: tuple[float, float]) -> tuple[float, float]:
    """The continuous stretch of water across the middle of the band."""
    if len(backdrop.layers) > 1:
        return 0.0, 1.0
    width, height = backdrop.size
    middle = round(sum(band) * height / 2)
    row = backdrop.at(0).crop((0, middle - 1, width, middle + 2)).resize(
        (100, 1), Image.Resampling.BOX,
    )
    spans = []
    start = None
    for column in range(101):
        wet = column < 100 and _water_colour(row.getpixel((column, 0)))
        if wet and start is None:
            start = column
        elif not wet and start is not None:
            spans.append((start, column))
            start = None
    left, right = max(spans, key=lambda span: span[1] - span[0], default=(0, 100))
    return left / 100, right / 100


def _water_band_level(backdrop: Backdrop) -> float | None:
    band = _water_band(backdrop)
    return None if band is None else sum(band) / 2


def _water_level(backdrop: Backdrop) -> float:
    level = _water_band_level(backdrop)
    return backdrop.ground_y if level is None else level


__all__ = ["UNDER_WATER", "_water_band", "_water_band_level", "_water_level", "_water_span"]
