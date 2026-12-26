from PIL import Image

from sketch2life.infrastructure.story_video.layers.scene.renderer import (
    _rolled,
    scenery_goes_right,
)


def test_scenery_runs_opposite_to_the_nose() -> None:
    assert scenery_goes_right("left") is True
    assert scenery_goes_right("right") is False
    assert scenery_goes_right(None) is False


def _marker_x(picture: Image.Image) -> int:
    pixels = picture.load()
    assert pixels is not None
    xs = [x for x in range(picture.width) if pixels[x, 10] == (255, 0, 0)]
    return sum(xs) // len(xs) if xs else -1


def test_rolled_backdrop_moves_the_way_it_is_told() -> None:
    base = Image.new("RGB", (200, 100), (0, 0, 0))
    for x in range(95, 105):
        for y in range(5, 15):
            base.putpixel((x, y), (255, 0, 0))
    shares = (0.2, 0.5, 0.8)
    right = [_marker_x(_rolled(base, s, to_right=True, ground=0.0, view=1.2))
             for s in shares]
    left = [_marker_x(_rolled(base, s, to_right=False, ground=0.0, view=1.2))
            for s in shares]
    assert right == sorted(right) and right[0] < right[-1]
    assert left == sorted(left, reverse=True) and left[0] > left[-1]
