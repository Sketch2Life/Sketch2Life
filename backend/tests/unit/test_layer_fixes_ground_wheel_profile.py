"""A legged animal leaves the grass drawn under it behind, a scribbled wheel turns as a whole
round, and a person drawn from the side is known by the one eye of the face."""

from __future__ import annotations

from PIL import Image, ImageChops, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.bend import _shaped
from sketch2life.infrastructure.story_video.layers.families.person.profile import drawn_profile
from sketch2life.infrastructure.story_video.layers.families.quadruped.ground import (
    without_drawn_ground,
)

_PAPER = (246, 244, 238)
_BROWN = (130, 80, 40)
_GREEN = (70, 175, 70)
_LEGS = ((90, 170, 120, 262), (150, 170, 180, 262), (230, 170, 260, 262), (290, 170, 320, 262))


def _animal(grass: bool) -> tuple[Image.Image, Image.Image, Image.Image]:
    """A brown animal on four legs, its mask, and where grass alone is drawn."""

    drawing = Image.new("RGB", (420, 300), _PAPER)
    mask = Image.new("L", drawing.size, 0)
    only_grass = Image.new("L", drawing.size, 0)
    pen, cut = ImageDraw.Draw(drawing), ImageDraw.Draw(mask)
    if grass:
        pen.rectangle((40, 235, 380, 272), fill=_GREEN)
        cut.rectangle((40, 170, 380, 272), fill=255)  # the grass shuts the paper in too
        ImageDraw.Draw(only_grass).rectangle((40, 235, 380, 272), fill=255)
    pen.ellipse((70, 60, 340, 190), fill=_BROWN)
    cut.ellipse((70, 60, 340, 190), fill=255)
    for leg in _LEGS:
        pen.rectangle(leg, fill=_BROWN)
        cut.rectangle(leg, fill=255)
        ImageDraw.Draw(only_grass).rectangle(leg, fill=0)
    return drawing, mask, only_grass


def _count(mask: Image.Image) -> int:
    return mask.point(lambda value: 255 if value > 127 else 0).histogram()[255]


def test_grass_drawn_under_an_animal_does_not_stay_in_its_cut() -> None:
    drawing, mask, only_grass = _animal(grass=True)

    kept = without_drawn_ground(drawing, mask)

    assert _count(ImageChops.darker(kept, only_grass)) < 0.1 * _count(only_grass)
    legs = Image.new("L", mask.size, 0)
    for leg in _LEGS:
        ImageDraw.Draw(legs).rectangle(leg, fill=255)
    assert _count(ImageChops.darker(kept, legs)) > 0.9 * _count(legs)
    between = (125, 200, 145, 230)  # paper between two legs, shut in by the grass
    assert _count(kept.crop(between)) < 0.2 * _count(mask.crop(between))


def test_an_animal_without_drawn_ground_keeps_its_cut() -> None:
    drawing, mask, _ = _animal(grass=False)

    kept = without_drawn_ground(drawing, mask)

    assert _count(ImageChops.difference(kept, mask)) == 0


def test_a_scribbled_wheel_turns_as_a_whole_round() -> None:
    subject = Image.new("RGBA", (200, 160), (0, 0, 0, 0))
    pen = ImageDraw.Draw(subject)
    pen.rectangle((20, 20, 180, 90), fill=(40, 90, 200, 255))
    mask = Image.new("L", subject.size, 0)
    cut = ImageDraw.Draw(mask)
    for box in ((60, 80, 132, 96), (58, 92, 96, 136), (104, 96, 134, 140), (70, 128, 120, 140)):
        pen.rectangle(box, fill=(40, 40, 40, 255))  # tyre strokes with gaps between them
        cut.rectangle(box, fill=255)
    pen.ellipse((90, 104, 100, 114), fill=(20, 20, 20, 255))  # the hub

    wheel = _shaped(subject, "wheel", mask, Image.new("L", subject.size, 0), (100.0, 55.0))

    across, down = wheel.radii
    assert across == down and 29 <= across <= 31
    assert abs(wheel.image.width - wheel.image.height) <= 1
    alpha = wheel.image.convert("RGBA").getchannel("A")
    disc = Image.new("L", alpha.size, 0)
    ImageDraw.Draw(disc).ellipse((3, 3, alpha.width - 4, alpha.height - 4), fill=255)
    holes = ImageChops.darker(disc, alpha.point(lambda value: 255 if value < 128 else 0))
    assert _count(holes) == 0


def _head(eyes: tuple[int, ...]) -> tuple[Image.Image, Image.Image]:
    subject = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    mask = Image.new("L", subject.size, 0)
    ImageDraw.Draw(subject).ellipse((30, 30, 170, 170), fill=(240, 190, 150, 255))
    ImageDraw.Draw(mask).ellipse((30, 30, 170, 170), fill=255)
    for x in eyes:
        ImageDraw.Draw(subject).ellipse((x - 6, 84, x + 6, 98), fill=(30, 30, 30, 255))
    return subject, mask


def test_a_face_with_one_eye_aside_is_drawn_from_the_side() -> None:
    assert drawn_profile(*_head((62,))) == "left"
    assert drawn_profile(*_head((138,))) == "right"


def test_a_face_with_two_eyes_or_one_in_the_middle_is_not_from_the_side() -> None:
    assert drawn_profile(*_head((75, 125))) is None
    assert drawn_profile(*_head((100,))) is None
    assert drawn_profile(*_head(())) is None
