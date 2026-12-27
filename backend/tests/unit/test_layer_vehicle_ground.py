"""A vehicle's cut drops the ground the child drew under it; its body and wheels stay."""

from __future__ import annotations

from PIL import Image, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.layers.families.vehicle.ground import clear_of_ground

_SIZE = (400, 240)
_PAPER = (236, 234, 228, 255)


def _mask(shape: str, box: tuple[int, int, int, int]) -> Image.Image:
    mask = Image.new("L", _SIZE)
    pen = ImageDraw.Draw(mask)
    (pen.ellipse if shape == "round" else pen.rectangle)(box, fill=255)
    return mask


def _car() -> tuple[SubjectArt, list[PartMask]]:
    """A body, two wheels reaching below it, paper between them and a road line under all."""

    image = Image.new("RGBA", _SIZE, (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    pen.rectangle((20, 160, 380, 215), fill=_PAPER)  # paper the cut kept under the body
    pen.rectangle((0, 214, 399, 222), fill=(90, 90, 90, 255))  # the road line the child drew
    pen.rectangle((20, 40, 380, 170), fill=(40, 80, 220, 255))  # body
    wheels = [(60, 130, 140, 210), (260, 130, 340, 210)]
    for box in wheels:
        pen.ellipse(box, fill=(30, 30, 30, 255))
    masks = [PartMask("body", _mask("box", (20, 40, 380, 170)))]
    masks += [PartMask("wheel", _mask("round", box)) for box in wheels]
    return SubjectArt(image), masks


def _opaque(art: SubjectArt, x: int, y: int) -> bool:
    return art.image.getpixel((x, y))[3] > 128


def test_road_and_paper_under_the_body_are_dropped_wheels_kept() -> None:
    art, masks = _car()

    trimmed, cut = clear_of_ground(art, masks)

    left, top = 20, 40  # cropped to what stays: the body's ends and top, the wheels' bottoms
    assert trimmed.image.size == (361, 171)
    assert all(part.mask.size == trimmed.image.size for part in cut)
    assert [part.concept for part in cut] == ["body", "wheel", "wheel"]
    assert _opaque(trimmed, 200 - left, 100 - top)  # body
    assert _opaque(trimmed, 100 - left, 205 - top)  # bottom of a wheel
    assert not _opaque(trimmed, 200 - left, 200 - top)  # paper between the wheels
    assert not _opaque(trimmed, 30 - left, 200 - top)  # paper outside the wheels
    assert trimmed.image.getbbox() is not None


def test_masks_follow_the_crop() -> None:
    art, masks = _car()

    _trimmed, cut = clear_of_ground(art, masks)

    wheel = cut[1].mask.getbbox()
    assert wheel is not None and wheel[0] == 60 - 20 and wheel[3] == 171


def test_a_sail_above_the_hull_stays_waves_below_go() -> None:
    image = Image.new("RGBA", _SIZE, (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    pen.polygon([(200, 10), (200, 120), (90, 120)], fill=(240, 200, 30, 255))  # sail
    pen.rectangle((60, 120, 340, 180), fill=(140, 80, 40, 255))  # hull
    for x in range(20, 380, 40):  # waves that touch the hull
        pen.line((x, 200, x + 20, 182, x + 40, 200), fill=(40, 120, 220, 255), width=4)
    art = SubjectArt(image)
    masks = [PartMask("body", _mask("box", (60, 120, 340, 180)))]

    trimmed, _cut = clear_of_ground(art, masks)

    assert trimmed.image.size[1] < 200 - 10  # the waves are gone, the crop ends near the hull
    assert _opaque(trimmed, 180 - 60, 100 - 10)  # the sail stays


def test_without_a_body_nothing_changes() -> None:
    art, masks = _car()
    wheels_only = [part for part in masks if part.concept == "wheel"]

    assert clear_of_ground(art, wheels_only) == (art, wheels_only)


def test_a_whole_card_is_left_alone() -> None:
    art, masks = _car()
    card = SubjectArt(art.image, whole_card=True)

    assert clear_of_ground(card, masks) == (card, masks)


def test_a_trim_that_would_take_most_of_the_subject_is_not_made() -> None:
    image = Image.new("RGBA", _SIZE, (0, 0, 0, 0))
    ImageDraw.Draw(image).rectangle((0, 0, 399, 239), fill=(40, 80, 220, 255))
    art = SubjectArt(image)
    masks = [PartMask("body", _mask("box", (0, 0, 399, 60)))]

    assert clear_of_ground(art, masks) == (art, masks)


def _white_boat(outline: tuple[int, int, int, int]) -> tuple[SubjectArt, list[PartMask]]:
    """A white sail drawn with an outline over a brown hull, cut with a rim of paper round both."""

    sail = [(200, 15), (200, 120), (90, 120)]
    shape = Image.new("L", _SIZE)
    ImageDraw.Draw(shape).polygon(sail, fill=255)
    ImageDraw.Draw(shape).rectangle((60, 120, 340, 180), fill=255)
    image = Image.new("RGBA", _SIZE, (0, 0, 0, 0))
    # the thin rim of paper the cut took round the boat
    image.paste(_PAPER, (0, 0), shape.filter(ImageFilter.MaxFilter(13)))
    pen = ImageDraw.Draw(image)
    pen.polygon(sail, fill=(250, 250, 248, 255), outline=outline)  # a white sail
    pen.line([*sail, sail[0]], fill=outline, width=4)
    pen.rectangle((60, 120, 340, 180), fill=(140, 80, 40, 255))  # hull
    return SubjectArt(image, paper=_PAPER[:3]), [
        PartMask("body", _mask("box", (60, 120, 340, 180)))
    ]


def test_the_paper_rim_round_the_lines_goes_a_white_sail_inside_its_outline_stays() -> None:
    art, masks = _white_boat((60, 60, 60, 255))

    trimmed, cut = clear_of_ground(art, masks)

    left, top = 54, 9  # the ground step's crop of the paper
    shown = trimmed.image.getchannel("A").getbbox()
    assert shown is not None and shown[0] >= 60 - left - 2 and shown[1] >= 15 - top - 2
    assert _opaque(trimmed, 170 - left, 100 - top)  # the white sail, inside its pencil line
    assert not _opaque(trimmed, 120 - left, 40 - top)  # paper beside the sail
    assert _opaque(trimmed, 200 - left, 150 - top)  # the hull
    assert cut[0].mask.size == trimmed.image.size


def test_a_white_sail_drawn_with_a_faint_pale_line_is_kept_whole() -> None:
    art, masks = _white_boat((246, 246, 244, 255))  # no line darker than the paper: not closed

    trimmed, _cut = clear_of_ground(art, masks)

    assert _opaque(trimmed, 170 - 54, 100 - 9)  # the white sail stays
    assert trimmed.image.getchannel("A").getbbox() == (0, 0, *trimmed.image.size)  # nothing peeled
