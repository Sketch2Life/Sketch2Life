"""Compare sampled pictures outside the recorded text regions."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.domain.drawn_text_check import DrawnText, TextMaskRegion

G4_TEXT_FREE_MISMATCH = "G4_TEXT_FREE_MISMATCH"


@dataclass(frozen=True, slots=True)
class TextFreeTolerance:
    difference_level: int
    max_changed_share: float
    max_masked_share: float
    max_delivery_block_difference: int

    def __post_init__(self) -> None:
        if not (
            self.difference_level == 0
            and self.max_changed_share == 0
            and 0 < self.max_masked_share < 1
            and 0 <= self.max_delivery_block_difference < 255
        ):
            raise ValueError(G4_TEXT_FREE_MISMATCH)


@dataclass(frozen=True, slots=True)
class PixelComparison:
    masked_share: float
    changed_share: float


def compare_frame(
    published: Image.Image,
    text_free: Image.Image,
    records: Sequence[DrawnText | TextMaskRegion],
    *,
    frame_ms: float,
    difference_level: int,
) -> PixelComparison:
    """Measure changed pixels outside the union of active, valid text boxes."""

    if published.size != text_free.size or not 0 <= difference_level <= 255:
        raise ValueError(G4_TEXT_FREE_MISMATCH)
    width, height = published.size
    if width <= 0 or height <= 0 or not math.isfinite(frame_ms):
        raise ValueError(G4_TEXT_FREE_MISMATCH)
    mask = Image.new("1", (width, height))
    draw = ImageDraw.Draw(mask)
    for record in records:
        values = (*record.box, record.start_ms, record.end_ms)
        if not all(math.isfinite(value) for value in values):
            raise ValueError(G4_TEXT_FREE_MISMATCH)
        left, top, right, bottom = record.box
        if not (0 <= left < right <= width and 0 <= top < bottom <= height):
            raise ValueError(G4_TEXT_FREE_MISMATCH)
        if record.start_ms < 0 or record.start_ms >= record.end_ms:
            raise ValueError(G4_TEXT_FREE_MISMATCH)
        if record.start_ms <= frame_ms < record.end_ms:
            draw.rectangle(
                (math.floor(left), math.floor(top), math.ceil(right) - 1, math.ceil(bottom) - 1),
                fill=1,
            )
    changed = _rgb_difference(published, text_free).point(
        lambda value: 255 if value > difference_level else 0
    )
    changed.paste(0, mask=mask)
    total = width * height
    return PixelComparison(mask.histogram()[1] / total, changed.histogram()[255] / total)


def delivery_block_difference(delivery: Image.Image, master: Image.Image) -> int:
    """Maximum 5x5 box-filtered value of the largest RGB channel error per pixel."""
    if delivery.size != master.size or min(master.size) <= 0:
        raise ValueError(G4_TEXT_FREE_MISMATCH)
    means = _rgb_difference(delivery, master).filter(ImageFilter.BoxBlur(2))
    return max(value for value, count in enumerate(means.histogram()) if count)


def _rgb_difference(left: Image.Image, right: Image.Image) -> Image.Image:
    difference = ImageChops.difference(left.convert("RGB"), right.convert("RGB"))
    red, green, blue = difference.split()
    return ImageChops.lighter(ImageChops.lighter(red, green), blue)
