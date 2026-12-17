"""Drawing and layout checks for the CPU fallback plates."""

import pytest
from PIL import ImageStat

from sketch2life.domain.layer_places import PLACES
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.backdrop import drawn_backdrop
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

# Plain areas away from landmark edges, where the old fills had no horizontal variation.
PAPER_SAMPLES = {
    "meadow": (0.33, 0.34),
    "road": (0.33, 0.34),
    "garden": (0.33, 0.34),
    "water": (0.42, 0.36),
    "sky": (0.38, 0.34),
    "night": (0.35, 0.88),
    "room": (0.48, 0.40),
    "forest": (0.45, 0.89),
    "farm": (0.36, 0.34),
    "pond": (0.35, 0.33),
    "beach": (0.35, 0.33),
    "snow": (0.35, 0.33),
    "mountain": (0.35, 0.33),
}


@pytest.mark.parametrize("place", PLACES)
@pytest.mark.parametrize("size", [(640, 360), (337, 241)])
def test_fallback_has_crayon_pigment_and_keeps_the_existing_layout(
    place: str, size: tuple[int, int],
) -> None:
    first = drawn_backdrop(place, size, seed=19)
    repeat = drawn_backdrop(place, size, seed=19)
    picture = first.at(3.25)

    assert first.size == picture.size == size
    assert picture.mode == "RGB"
    assert first.ground_y == 0.79
    assert picture.tobytes() == repeat.at(3.25).tobytes()
    if place in ("water", "sky"):
        assert first.front is None
    else:
        assert first.front is not None and repeat.front is not None
        assert first.front.tobytes() == repeat.front.tobytes()
        _, top, _, bottom = first.front.getchannel("A").getbbox()
        assert top >= size[1] * 0.77 - 2
        assert bottom <= size[1] * 0.82 + 2

    width, height = size
    x, y = PAPER_SAMPLES[place]
    left, top = round(x * width), round(y * height)
    right = left + round(0.08 * width)
    strip = picture.convert("L").crop((left, top, right, top + 8))
    row_deviations = [
        ImageStat.Stat(strip.crop((0, row, strip.width, row + 1))).stddev[0]
        for row in range(strip.height)
    ]
    assert min(row_deviations) > 1.2


def test_fallback_house_has_crayon_pigment_and_a_clear_background() -> None:
    stage = Stage("farm", things=("house",))
    (house,) = setting_for(stage, 1, (1280, 720), key="house").things
    picture = house.picture
    width, height = picture.size
    wall = picture.convert("L").crop(
        (round(0.22 * width), round(0.78 * height), round(0.36 * width), round(0.86 * height)),
    )
    assert ImageStat.Stat(wall).stddev[0] > 1.2
    assert picture.getchannel("A").getpixel((0, 0)) == 0
