"""A subject box that holds only part of a drawing must not cut the rest of it away."""

from __future__ import annotations

from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.art import grown_crop

_BOUNDS = (0, 0, 1000, 800)


def _cat() -> Image.Image:
    drawing = Image.new("RGB", (1000, 800), "white")
    draw = ImageDraw.Draw(drawing)
    draw.ellipse((205, 335, 675, 545), fill=(244, 160, 70), outline=(45, 35, 30), width=7)
    draw.ellipse((565, 170, 825, 400), fill=(244, 160, 70), outline=(45, 35, 30), width=7)
    return drawing


def test_a_box_over_half_of_the_shape_grows_to_all_of_it() -> None:
    crop = grown_crop(_cat(), (500, 120, 850, 680), (472, 100, 878, 700), _BOUNDS)

    assert crop[0] <= 205 and crop[2] >= 825
    assert crop[1] == 100 and crop[3] == 700


def test_a_ground_line_across_the_picture_does_not_widen_the_crop() -> None:
    drawing = _cat()
    ImageDraw.Draw(drawing).line((5, 700, 995, 700), fill=(0, 0, 0), width=8)

    crop = grown_crop(drawing, (190, 160, 850, 560), (180, 150, 860, 580), _BOUNDS)

    assert crop == (180, 150, 860, 580)


def test_a_shape_that_only_touches_the_box_stays_outside() -> None:
    drawing = _cat()
    ImageDraw.Draw(drawing).rectangle((10, 600, 250, 780), fill=(0, 120, 0))

    crop = grown_crop(drawing, (190, 160, 850, 620), (180, 150, 860, 640), _BOUNDS)

    assert crop == (180, 150, 860, 640)
