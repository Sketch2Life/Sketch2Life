"""An animal that turns to us swings round, and what it carries is at the mouth in every view."""

from __future__ import annotations

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.walker import journey, snout

COAT = (170, 100, 60, 255)
BLACK = (15, 15, 15, 255)
GROUND = 340.0


def _front(coat: tuple[int, int, int, int] = COAT) -> Image.Image:
    layer = Image.new("RGBA", (640, 400))
    draw = ImageDraw.Draw(layer)
    draw.ellipse((260, 100, 380, 220), fill=coat)
    draw.rectangle((280, 200, 360, 340), fill=coat)
    draw.ellipse((308, 160, 332, 178), fill=BLACK)
    for x in (290, 342):
        draw.ellipse((x, 135, x + 8, 143), fill=BLACK)
    return layer


def _aside() -> Image.Image:
    """The same animal half turned: its nose near the left edge, its body going to the right."""

    layer = Image.new("RGBA", (640, 400))
    draw = ImageDraw.Draw(layer)
    draw.ellipse((200, 110, 320, 230), fill=COAT)
    draw.rectangle((260, 190, 440, 340), fill=COAT)
    draw.ellipse((206, 172, 230, 190), fill=BLACK)
    return layer


def test_the_nose_is_found_from_the_front_and_not_an_eye() -> None:
    nose = snout.snout_of(_front())
    assert nose is not None
    assert abs(nose.x - 320) < 3 and abs(nose.y - 169) < 3


def test_from_the_side_the_foremost_spot_near_the_rigs_nose_is_the_nose() -> None:
    layer = _aside()
    ImageDraw.Draw(layer).ellipse((255, 140, 285, 165), fill=BLACK)  # an eye larger than the nose
    nose = snout.snout_of(layer, (215.0, 200.0))
    assert nose is not None and abs(nose.x - 218) < 4


@pytest.mark.parametrize("layer", [
    Image.new("RGBA", (640, 400)), _front(coat=(30, 30, 30, 255)),
])
def test_an_empty_layer_and_a_black_animal_tell_no_nose(layer: Image.Image) -> None:
    assert snout.snout_of(layer) is None


def test_at_the_swap_one_view_stands_where_the_other_does() -> None:
    one, two = journey._marks(_aside(), GROUND), journey._marks(_front(), GROUND)
    assert one is not None and two is not None
    half = journey._part_way(one, two, 0.5)
    first = snout.snout_of(journey._set_on(_aside(), one, half))
    second = snout.snout_of(journey._set_on(_front(), two, half))
    assert first is not None and second is not None
    # (stretched more on one side of its middle than on the other, a nose is not quite round)
    assert abs(first.x - second.x) < 0.6 * first.wide and abs(first.y - second.y) < 4
    boxes = [journey._set_on(layer, marks, half).getchannel("A").getbbox()
             for layer, marks in ((_aside(), one), (_front(), two))]
    assert boxes[0] is not None and boxes[1] is not None
    assert max(abs(a - b) for a, b in zip(*boxes, strict=True)) <= 4


def test_a_view_that_is_not_moved_stays_as_it_is() -> None:
    marks = journey._marks(_front(), GROUND)
    assert marks is not None
    same = np.asarray(journey._set_on(_front(), marks, marks).convert("RGB")).astype(int)
    assert np.abs(same - np.asarray(_front().convert("RGB")).astype(int)).mean() < 2.0


def test_the_lip_lies_over_what_the_mouth_holds() -> None:
    layer = _front()
    nose = snout.snout_of(layer)
    assert nose is not None
    lip = snout.muzzle(layer, nose)
    box = lip.getchannel("A").getbbox()
    assert box is not None
    assert box[1] < nose.y < box[3] and box[3] - nose.y <= nose.high + 2
