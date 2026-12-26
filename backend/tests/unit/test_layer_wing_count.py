"""Wings are counted one by one only when the drawing really shows four of them."""

from __future__ import annotations

from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.bird.wings import Wings

WINGS = Wings(80, 120)


def _mask(*ellipses: tuple[int, int, int, int]) -> Image.Image:
    mask = Image.new("L", (200, 120))
    pen = ImageDraw.Draw(mask)
    for box in ellipses:
        pen.ellipse(box, fill=255)
    return mask


def test_two_pairs_are_returned_upper_first_then_lower() -> None:
    lobes = WINGS.lobes(_mask(
        (0, 0, 79, 62), (121, 0, 199, 62), (15, 60, 79, 115), (121, 60, 185, 115),
    ))
    assert lobes is not None and len(lobes) == 4
    boxes = [lobe.getbbox() for lobe in lobes]
    assert all(box is not None for box in boxes)
    assert boxes[0][2] <= 80 and boxes[1][0] >= 120  # type: ignore[index]
    assert boxes[0][1] < boxes[2][1] and boxes[1][1] < boxes[3][1]  # type: ignore[index]


def test_one_wing_a_side_is_never_counted_as_two() -> None:
    assert WINGS.lobes(_mask((0, 10, 79, 110), (121, 10, 199, 110))) is None
