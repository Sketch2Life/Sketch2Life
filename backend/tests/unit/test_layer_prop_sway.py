"""A swaying prop keeps all of its ink: nothing is cut off at the edge of its picture."""

from __future__ import annotations

import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.scene.renderer import swayed


def _flower() -> Image.Image:
    """A bloom that fills its canvas from side to side, as a closely cut prop does."""

    picture = Image.new("RGBA", (120, 200))
    pen = ImageDraw.Draw(picture)
    pen.ellipse((0, 0, 119, 110), fill=(200, 60, 60, 255))
    pen.rectangle((56, 110, 63, 199), fill=(60, 150, 70, 255))
    return picture


def _ink(picture: Image.Image) -> int:
    solid = picture.getchannel("A").point(lambda value: 255 if value > 127 else 0)
    return sum(solid.histogram()[255:])


@pytest.mark.parametrize("angle", [-4.0, -2.5, 0.0, 1.0, 4.0])
def test_a_swaying_prop_is_never_cut_by_its_own_canvas(angle: float) -> None:
    flower = _flower()

    turned, _moved = swayed(flower, angle, 4.0)

    left, top, right, _bottom = turned.getchannel("A").getbbox()
    assert left > 0 and top > 0 and right < turned.width
    assert abs(_ink(turned) - _ink(flower)) <= 0.01 * _ink(flower)


def test_the_foot_of_a_swaying_prop_stays_where_it_stands() -> None:
    flower = _flower()

    feet = []
    for angle in (-4.0, 0.0, 4.0):
        turned, moved = swayed(flower, angle, 4.0)
        row = turned.crop((0, turned.height - 2, turned.width, turned.height - 1)).getchannel("A")
        box = row.getbbox()
        feet.append((box[0] + box[2]) / 2 - moved[0])
        assert turned.size == (flower.width + 2 * moved[0], flower.height + moved[1])

    assert max(feet) - min(feet) <= 1.5 and abs(feet[1] - 59.5) <= 1
