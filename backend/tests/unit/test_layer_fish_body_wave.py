import math

from PIL import Image

from sketch2life.infrastructure.story_video.layers.families.swimmer.body_wave import undulating


def _rows(picture, x):
    box = picture.getchannel("A").crop((x, 0, x + 1, picture.height)).point(
        [0] * 128 + [255] * 128
    ).getbbox()
    return box[1], box[3]


def _fish():
    return Image.new("RGBA", (200, 60), (255, 120, 0, 255))


def test_swimming_body_bends_from_a_steady_head_to_a_swinging_tail():
    still = undulating(_fish(), "right", 0.0, 0.0)
    assert still.size == (200, 60)
    down = undulating(_fish(), "right", 6.0, math.pi / 2 + 1.4)  # the tail at its lowest
    up = undulating(_fish(), "right", 6.0, 3 * math.pi / 2 + 1.4)
    margin = (down.height - 60) // 2
    assert down.width == 200 and margin >= 6
    assert _rows(down, 190) == _rows(up, 190) == (margin, margin + 60)  # the head holds still
    assert _rows(down, 2)[0] - margin >= 5
    assert margin - _rows(up, 2)[0] >= 5
    middle = _rows(down, 80)[0] - margin
    assert 0 < middle < _rows(down, 2)[0] - margin  # the bend grows towards the tail


def test_body_wave_follows_the_way_the_fish_faces():
    left = undulating(_fish(), "left", 6.0, math.pi / 2 + 1.4)
    margin = (left.height - 60) // 2
    assert _rows(left, 10) == (margin, margin + 60)
    assert _rows(left, 197)[0] - margin >= 5
