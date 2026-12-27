from PIL import Image

from sketch2life.infrastructure.story_video.layers.families.plant.sway import bowing


def _span(picture, y):
    box = picture.getchannel("A").crop((0, y, picture.width, y + 1)).point(
        [0] * 128 + [255] * 128
    ).getbbox()
    return box[0], box[2]


def _stem():
    return Image.new("RGBA", (20, 100), (40, 160, 60, 255))


def test_plant_bends_in_the_wind_with_its_foot_planted_and_its_top_leaning_most():
    assert bowing(_stem(), 0.0).size == (20, 100)
    bent = bowing(_stem(), 10.0)
    margin = (bent.width - 20) // 2
    assert bent.height == 100 and margin >= 10
    assert _span(bent, 99) == (margin, margin + 20)  # the foot stays where it grows
    top = _span(bent, 0)[0] - margin
    middle = _span(bent, 50)[0] - margin
    assert 9 <= top <= 11
    assert 1 <= middle <= 4  # a curve, not a rigid tilt


def test_plant_bends_to_either_side():
    bent = bowing(_stem(), -10.0)
    margin = (bent.width - 20) // 2
    assert -11 <= _span(bent, 0)[0] - margin <= -9
