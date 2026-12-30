"""A pet that turns to the front swaps its views at once and keeps every line as dark as the
side's: no double image, no paled front."""

from __future__ import annotations

from typing import Any

import numpy as np
from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.picture_library import reading_as
from sketch2life.infrastructure.story_video.layers.families.walker.journey import (
    _draw_turning,
    _softened,
)

_SIZE = (200, 200)


class _Views:
    """Draws a solid dark block, wide for the side view and narrow for the front."""

    def has_view(self, name: str) -> bool:
        return name in ("side", "front", "three_quarter_front", "rear")

    def draw(self, layer: Image.Image, x: float, ground: float, *, view: str = "side",
             **_drawn: Any) -> None:
        wide = 80 if view == "side" else 30
        layer.paste((40, 20, 10, 255), (round(x - wide / 2), 60, round(x + wide / 2), 160))


def test_a_sheet_pets_front_view_is_not_paled() -> None:
    front = Image.new("RGBA", _SIZE, (40, 20, 10, 255))

    with reading_as("dog"):
        assert _softened(front, "front").getpixel((5, 5)) == (40, 20, 10, 255)
    with reading_as("bear"):
        assert _softened(front, "front").getpixel((5, 5))[0] > 40


def test_the_turn_never_shows_two_views_at_once() -> None:
    for turn in (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
        layer = Image.new("RGBA", _SIZE)
        _draw_turning(_Views(), layer, 100, 160, turn, soften=True)
        alpha = np.asarray(layer.getchannel("A"))
        half = alpha[100, :]
        solid = half > 250
        # No semi-transparent ghost: at most the soft pixel at each edge of the one view.
        assert ((half > 5) & ~solid).sum() <= 2, turn
