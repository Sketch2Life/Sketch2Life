"""A person carries a thing the words say it takes home in a hand at its side; an animal keeps
carrying it at its mouth."""

from __future__ import annotations

from types import SimpleNamespace

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.setting import Placed
from sketch2life.infrastructure.story_video.layers.families.person import rendering
from sketch2life.infrastructure.story_video.layers.scene.carrying import carried

_RED = (220, 30, 30, 255)


def _held_centre(family: str, mirrored: bool) -> tuple[float, float]:
    """Where a 20x20 carried thing lands beside a 100x200 solid subject drawn at (50, 40)."""

    thing = Placed("vegetables", Image.new("RGBA", (20, 20), _RED), (0, 0), carried=True)
    stub = SimpleNamespace(
        _setting=SimpleNamespace(things=(thing,), mirrored=mirrored),
        _family=family,
        _taken=set(),
        _held_of=lambda placed, layer: placed.picture,
    )
    layer = Image.new("RGBA", (100, 200), (90, 90, 200, 255))
    picture = Image.new("RGBA", (300, 320), (0, 0, 0, 0))
    rendering._carried(stub, picture, layer, (50, 40))  # type: ignore[arg-type]
    red = picture.getchannel("R").point(lambda value: 255 if value > 200 else 0)
    box = red.getbbox()
    assert box is not None
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def test_the_words_name_the_vegetables_a_person_takes_home() -> None:
    assert carried("Đầu bếp nấu ăn trong nhà bếp. Đầu bếp mang rau về.",
                   ["vegetables"]) == "vegetables"


def test_a_person_holds_it_in_the_hand_at_the_side() -> None:
    x, y = _held_centre("person", mirrored=False)

    assert abs(y - (40 + 0.55 * 199)) <= 2  # as low as the hanging hands, not at the mouth
    assert 50 + 99 - 10 < x < 50 + 99 + 10  # over the side of the body, in the hand


def test_walking_the_other_way_it_is_held_at_the_other_side() -> None:
    x, _y = _held_centre("person", mirrored=True)

    assert 50 - 10 < x < 50 + 10


def test_a_four_legged_animal_still_carries_it_at_the_mouth() -> None:
    x, y = _held_centre("legs", mirrored=False)

    # The mouth spot: between the jaws, a little inside the front of the face, lifted above the
    # chin (here a plain block: the chin is at 0.6 of its height).
    assert abs(x - (50 + 100 - 0.3 * 20)) <= 1
    assert abs(y - (40 + 120 - 0.2 * 20)) <= 1
