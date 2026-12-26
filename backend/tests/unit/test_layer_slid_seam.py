"""The sideways slide between two places never shows an empty strip and ends where it rests."""

import pytest
from PIL import Image

from sketch2life.infrastructure.story_video.layers.scene.renderer import slid


@pytest.mark.parametrize("way", [1, -1])
def test_slide_never_leaves_an_empty_strip(way):
    old = Image.new("RGB", (960, 540), (200, 220, 240))
    new = Image.new("RGB", (960, 540), (240, 230, 200))
    for step in range(0, 1001):
        view = slid(old, new, way, step / 1000)
        darkest = min(view.convert("L").getextrema())
        assert darkest > 100, f"an empty strip at share {step / 1000}"


@pytest.mark.parametrize("way", [1, -1])
def test_slide_comes_to_rest_without_a_jump(way):
    old = Image.new("RGB", (960, 540), (200, 220, 240))
    new = Image.linear_gradient("L").rotate(90).resize((960, 540)).convert("RGB")
    near = slid(old, new, way, 0.999)
    # Away from the seam the coming picture already stands where it rests.
    for x in range(60, 900, 50):
        assert near.getpixel((x, 270)) == new.getpixel((x, 270))
