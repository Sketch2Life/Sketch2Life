"""The child's drawing flying from the paper into the scene."""

from __future__ import annotations

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.opening import DrawingOpening


def test_a_tall_subject_never_flies_out_over_the_top_edge() -> None:
    size = (640, 360)
    card = Image.new("RGB", (400, 300), (250, 250, 250))
    opening = DrawingOpening(duration_ms=10_000, card=card, card_box=(0.2, 0.1, 0.8, 0.9))
    tall = Image.new("RGBA", (120, 300), (200, 40, 40, 255))  # a rider standing over a bicycle
    world = Image.new("RGB", size, (120, 180, 240))
    for step in range(41):
        ms = opening.intro_ms * step / 40
        _, moved, _, top = opening.intro(world, tall, 260, 40, ms)
        assert top >= 0.03 * size[1] - 1, ms
        assert top + moved.height <= size[1]
