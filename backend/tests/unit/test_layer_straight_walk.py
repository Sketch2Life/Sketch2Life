"""The walk drawn by code from one standing side view."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageChops, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.straight_walk import straight_walk

_INK = (90, 60, 40, 255)


def _figure(size: tuple[int, int], body: tuple[int, int, int, int], legs: tuple[int, ...],
            ground: int) -> Image.Image:
    """A body with straight legs down to ``ground``, on a clear picture."""

    picture = Image.new("RGBA", size)
    draw = ImageDraw.Draw(picture)
    draw.rectangle(body, fill=_INK)
    for left in legs:
        draw.rectangle((left, body[3], left + 11, ground), fill=_INK)
    return picture


def _animal() -> Image.Image:
    return _figure((300, 200), (40, 40, 260, 110), (50, 90, 190, 230), 180)


def _feet(frame: Image.Image) -> bytes:
    return frame.crop((0, frame.height - 30, frame.width, frame.height)).tobytes()


def test_four_legs_give_eight_frames_with_moving_feet_and_a_still_body() -> None:
    frames = straight_walk(_animal())

    assert frames is not None and len(frames) == 8
    assert len({_feet(frame) for frame in frames}) > 4
    for frame in frames:  # the back of the body stays as it was drawn
        assert np.asarray(frame)[5:50, frame.width // 2, 3].min() == 255


def test_the_same_picture_always_gives_the_same_frames() -> None:
    first, second = straight_walk(_animal()), straight_walk(_animal())

    assert first is not None and second is not None
    for one, other in zip(first, second, strict=True):
        assert one.size == other.size
        assert ImageChops.difference(one, other).getbbox() is None


def test_a_person_drawn_with_one_leg_from_the_side_still_walks() -> None:
    frames = straight_walk(_figure((100, 260), (25, 10, 75, 170), (44,), 250))

    assert frames is not None and len(frames) == 8
    assert len({_feet(frame) for frame in frames}) > 2


def test_a_picture_with_no_legs_to_tell_apart_gives_none() -> None:
    blob = Image.new("RGBA", (200, 160))
    ImageDraw.Draw(blob).ellipse((20, 20, 180, 140), fill=_INK)

    assert straight_walk(blob) is None
    assert straight_walk(Image.new("RGBA", (50, 50))) is None


def test_the_outline_running_sideways_from_a_leg_does_not_swing_with_it() -> None:
    picture = _animal()
    ImageDraw.Draw(picture).rectangle((100, 112, 165, 115), fill=_INK)

    frames = straight_walk(picture)

    assert frames is not None
    for frame in frames:
        assert np.asarray(frame)[72:76, frame.width // 2, 3].max() == 255
