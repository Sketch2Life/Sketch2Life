"""Faint strokes that hang from the outlined shape (a person's light crayon legs) come back."""

from __future__ import annotations

from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.art import with_hanging_strokes

PAPER = (236, 232, 224)
SIZE = (300, 400)


def _drawing() -> tuple[Image.Image, Image.Image, Image.Image]:
    """A dark-edged dress, two pale legs (one broken by a small gap) to two shoes, and a mark
    far away; the photo mask holds all of it, the outline only the dress.
    """

    picture = Image.new("RGB", SIZE, PAPER)
    pen = ImageDraw.Draw(picture)
    pen.rectangle((100, 60, 200, 250), fill=(150, 60, 170), outline=(40, 20, 40), width=4)
    pen.line((125, 252, 125, 340), fill=(230, 170, 120), width=4)  # a light crayon leg
    pen.line((175, 252, 175, 290), fill=(230, 170, 120), width=4)
    pen.line((175, 294, 175, 340), fill=(230, 170, 120), width=4)  # after a small gap
    pen.ellipse((110, 336, 145, 352), fill=(30, 30, 30))  # shoes
    pen.ellipse((160, 336, 195, 352), fill=(30, 30, 30))
    pen.line((20, 380, 50, 350), fill=(120, 40, 120), width=3)  # a mark, not on the subject
    support = Image.new("L", SIZE, 0)
    ImageDraw.Draw(support).rectangle((10, 50, 290, 395), fill=255)
    outlined = Image.new("L", SIZE, 0)
    ImageDraw.Draw(outlined).rectangle((100, 60, 200, 250), fill=255)
    return picture, support, outlined


def test_pale_legs_and_their_shoes_are_taken_back() -> None:
    picture, support, outlined = _drawing()
    kept = with_hanging_strokes(picture, support, outlined)

    assert kept.getpixel((150, 150)) == 255  # the dress stays
    assert kept.getpixel((125, 300)) == 255  # the leg
    assert kept.getpixel((175, 320)) == 255  # the leg below its gap
    assert kept.getpixel((127, 344)) == 255  # a shoe
    assert kept.getpixel((177, 344)) == 255  # the other shoe


def test_only_drawn_pixels_touching_the_shape_come_back() -> None:
    picture, support, outlined = _drawing()
    kept = with_hanging_strokes(picture, support, outlined)

    assert kept.getpixel((35, 365)) == 0  # the far mark
    assert kept.getpixel((150, 300)) == 0  # the paper between the legs
    assert kept.getpixel((135, 300)) == 0  # paper beside a leg


def test_nothing_changes_without_a_selection_or_strokes_outside_it() -> None:
    picture, support, outlined = _drawing()
    empty = Image.new("L", SIZE, 0)
    assert with_hanging_strokes(picture, support, empty) is empty
    plain = Image.new("RGB", SIZE, PAPER)
    assert with_hanging_strokes(plain, support, outlined) is outlined
