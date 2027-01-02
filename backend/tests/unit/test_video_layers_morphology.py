"""The fast square filters give the same masks as Pillow's rank filters."""

from __future__ import annotations

import numpy as np
import pytest
from PIL import Image, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.morphology import grown, shrunk


@pytest.mark.parametrize("size", [3, 5, 7, 9, 13, 17])
@pytest.mark.parametrize("shape", [(37, 53), (4, 9), (64, 5)])
def test_square_filters_equal_pillows_to_the_pixel(size: int, shape: tuple[int, int]) -> None:
    noise = np.random.default_rng(size).integers(0, 256, shape, np.uint8)
    for values in (noise, np.where(noise > 240, 255, 0).astype(np.uint8)):
        mask = Image.fromarray(values)

        assert grown(mask, size).tobytes() == mask.filter(ImageFilter.MaxFilter(size)).tobytes()
        assert shrunk(mask, size).tobytes() == mask.filter(ImageFilter.MinFilter(size)).tobytes()
