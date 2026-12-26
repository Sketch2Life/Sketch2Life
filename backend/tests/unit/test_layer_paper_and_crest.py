"""Photographed paper inside a drawing is shown white without touching the crayon, and a bird's
coloured crest can be pointed at whatever bird it is."""

from __future__ import annotations

from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.art import (
    SubjectArt,
    bird_crest_box,
    paper_lifted,
)
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask

GREY_PAPER = (186, 191, 201)
ORANGE = (220, 120, 60)


def _drawn_on(paper: tuple[int, int, int]) -> Image.Image:
    picture = Image.new("RGBA", (200, 160), (*paper, 255))
    draw = ImageDraw.Draw(picture)
    for x in range(20, 180, 12):
        draw.line((x, 20, x + 10, 140), fill=(*ORANGE, 255), width=3)
    return picture


def test_grey_photo_paper_inside_a_drawing_takes_a_paper_tone_and_strokes_keep_colour() -> None:
    picture = _drawn_on(GREY_PAPER)
    lifted, paper = paper_lifted(picture, GREY_PAPER)

    between = lifted.getpixel((31, 80))  # paper between two strokes
    assert min(between[:3]) >= 225 and between[0] >= between[2]  # light, a little warm
    assert between[3] == 255
    stroke = lifted.getpixel((20 + 5, 80))[:3]  # on a stroke
    assert stroke[0] > stroke[1] > stroke[2]  # still orange
    # its strength kept: no lighter than the photo's own stroke by more than a little
    assert sum(stroke) <= sum(ORANGE) * 1.25
    assert min(paper) >= 225


def test_white_paper_and_its_strokes_are_left_alone() -> None:
    picture = _drawn_on((248, 248, 246))
    lifted, paper = paper_lifted(picture, (248, 248, 246))

    assert lifted is picture and paper == (248, 248, 246)


def test_a_subject_with_no_paper_inside_is_left_alone() -> None:
    picture = Image.new("RGBA", (100, 100), (*ORANGE, 255))
    lifted, _ = paper_lifted(picture, GREY_PAPER)
    assert lifted is picture


def _bird(crest: tuple[int, int, int] | None) -> tuple[SubjectArt, PartMask, PartMask]:
    picture = Image.new("RGBA", (300, 240))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((90, 80, 280, 200), fill=(230, 225, 215, 255))  # body
    draw.ellipse((30, 50, 110, 120), fill=(235, 230, 220, 255))  # head
    draw.polygon(((30, 82), (5, 92), (30, 100)), fill=(240, 200, 30, 255))  # beak
    if crest is not None:
        draw.ellipse((45, 25, 95, 62), fill=(*crest, 255))
    head = Image.new("L", picture.size)
    head.paste(255, (0, 20, 115, 125))
    beak = Image.new("L", picture.size)
    beak.paste(255, (3, 80, 32, 102))
    return SubjectArt(picture), PartMask("head", head), PartMask("beak", beak)


def test_a_coloured_crest_on_top_of_the_head_is_found() -> None:
    for colour in ((210, 30, 40), (40, 90, 210)):  # a red comb, a blue crest
        art, head, beak = _bird(colour)
        box = bird_crest_box(art, head, beak)
        assert box is not None
        assert box[0] >= 40 and box[2] <= 100
        assert box[1] >= 20 and box[3] <= 80


def test_a_plain_head_has_no_crest() -> None:
    art, head, beak = _bird(None)
    assert bird_crest_box(art, head, beak) is None


def test_paper_shut_in_by_a_broken_outline_is_the_body_but_gaps_between_legs_stay_open() -> None:
    from sketch2life.infrastructure.story_video.layers.core.art import outline_filled

    mask = Image.new("L", (400, 300), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((60, 40, 340, 200), outline=255, width=8)  # a body's outline...
    draw.rectangle((184, 190, 196, 210), fill=0)  # ...broken along the belly
    draw.rectangle((100, 180, 112, 290), fill=255)  # two legs far apart
    draw.rectangle((280, 180, 292, 290), fill=255)

    filled = outline_filled(mask)

    assert filled.getpixel((200, 120)) == 255  # inside the body
    assert filled.getpixel((190, 160)) == 255
    assert filled.getpixel((200, 260)) == 0  # between the legs
    assert filled.getpixel((20, 20)) == 0  # outside
