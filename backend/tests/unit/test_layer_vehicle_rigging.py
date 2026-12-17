"""A word for what a vessel carries above its hull (a sail) points at the main sail, not at the
flag on top of the mast; a grey paper smudge outside a coloured drawing does not move with it."""

from __future__ import annotations

from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.layers.core.shadows import without_paper_shadows
from sketch2life.infrastructure.story_video.layers.families.vehicle.rigging import above_hull_point

_SIZE = (400, 400)


def _boat() -> Image.Image:
    """A broad hull, a mast, a large sail left of it, a small one right and a flag on top."""

    alpha = Image.new("L", _SIZE)
    pen = ImageDraw.Draw(alpha)
    pen.polygon([(20, 300), (380, 300), (330, 390), (70, 390)], fill=255)  # hull
    pen.rectangle((196, 40, 204, 300), fill=255)  # mast
    pen.polygon([(190, 90), (190, 290), (60, 290)], fill=255)  # main sail
    pen.polygon([(210, 180), (210, 290), (270, 290)], fill=255)  # small sail
    pen.rectangle((204, 40, 250, 70), fill=255)  # flag
    return alpha


def test_the_word_for_a_sail_points_at_the_main_sail() -> None:
    point = above_hull_point(_boat())

    assert point is not None
    x, y = point[0] * _SIZE[0], point[1] * _SIZE[1]
    assert 60 < x < 190  # in the main sail, left of the mast
    assert 150 < y < 290  # below the flag, above the hull


def test_a_drawing_with_nothing_above_its_hull_has_no_such_point() -> None:
    alpha = Image.new("L", _SIZE)
    ImageDraw.Draw(alpha).rectangle((20, 250, 380, 390), fill=255)

    assert above_hull_point(alpha) is None


def _plane(smudge: tuple[int, int, int, int]) -> SubjectArt:
    image = Image.new("RGBA", _SIZE, (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    pen.rectangle((40, 120, 360, 240), fill=(245, 243, 238, 255))  # paper inside the outline
    pen.rectangle((40, 120, 360, 240), outline=(40, 150, 225, 255), width=10)  # blue crayon
    for row in range(125, 236, 12):
        pen.line((50, row, 350, row), fill=(40, 150, 225, 255), width=4)  # colouring in
    pen.rectangle((185, 240, 225, 262), fill=smudge)  # a patch the cut took below it
    return SubjectArt(image)


def test_a_grey_smudge_outside_a_coloured_drawing_is_left_out() -> None:
    art = _plane((175, 170, 165, 255))
    mask = PartMask("wing", art.image.getchannel("A"))

    kept, masks = without_paper_shadows(art, [mask])

    assert kept.image.getpixel((205, 255))[3] == 0
    assert masks[0].mask.getpixel((205, 255)) == 0
    assert kept.image.getpixel((200, 180))[3] == 255  # the paper inside the drawing stays
    assert kept.image.getpixel((45, 180))[3] == 255  # and the crayon


def test_dark_ink_and_colour_outside_the_outline_stay() -> None:
    for colour in ((25, 25, 25, 255), (230, 120, 30, 255)):  # a tyre, an orange flame
        art = _plane(colour)

        kept, _ = without_paper_shadows(art, [])

        assert kept.image.getpixel((205, 255))[3] == 255


def test_a_drawing_in_grey_keeps_every_grey_patch() -> None:
    image = Image.new("RGBA", _SIZE, (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    pen.rectangle((40, 120, 360, 240), outline=(90, 90, 90, 255), width=10)
    pen.rectangle((185, 240, 225, 262), fill=(175, 170, 165, 255))

    kept, _ = without_paper_shadows(SubjectArt(image), [])

    assert kept.image.getpixel((205, 255))[3] == 255
