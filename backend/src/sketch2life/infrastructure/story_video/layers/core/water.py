"""Where the water lies in a backdrop: the band a boat floats in and water plants grow in."""

from __future__ import annotations

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.backdrop import Backdrop


def _water_band(backdrop: Backdrop) -> tuple[float, float] | None:
    """Find the lowest broad blue-green band near the middle of a backdrop.

    Use the interior of the band so small waves and rocking stay clear of the shore.
    A picture with no such band falls back to its ground line: a video is never lost for it.
    """
    if backdrop.place == "beach" and len(backdrop.layers) > 1:
        # The drawn beach is constructed from sea at .43 to the shore at ground - .07.
        return .43, backdrop.ground_y - .07
    sample = backdrop.at(0).resize((80, 100), Image.Resampling.BOX)
    rows = []
    for y in range(25, 95):
        pixels = [sample.getpixel((x, y)) for x in range(25, 55)]
        rows.append(sum(b > r + 5 and b >= g - 8 for r, g, b in pixels) >= 15)
    bands = []
    start = None
    for index, is_water in enumerate([*rows, False]):
        if is_water and start is None:
            start = index + 25
        elif not is_water and start is not None:
            if index + 25 - start >= 6:
                bands.append((start, index + 25))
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


def _water_band_level(backdrop: Backdrop) -> float | None:
    band = _water_band(backdrop)
    return None if band is None else sum(band) / 2


def _water_level(backdrop: Backdrop) -> float:
    level = _water_band_level(backdrop)
    return backdrop.ground_y if level is None else level


__all__ = ["_water_band", "_water_band_level", "_water_level"]
