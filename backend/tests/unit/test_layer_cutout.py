"""FEAT-099 P2: found part masks cleaned, given one owner, and the places behind them filled."""

from __future__ import annotations

from PIL import Image, ImageChops, ImageDraw

from sketch2life.benchmark.part_masks.scoring_set import draw_subject, load_recipe
from sketch2life.infrastructure.story_video.layers.core.cutout import (
    clean_masks,
    components,
    crossing_lines,
    fill_hidden,
    ink_of,
)
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask

PAPER = (247, 244, 236)
SIZE = (200, 120)


def mask(*boxes: tuple[int, int, int, int], size: tuple[int, int] = SIZE) -> Image.Image:
    made = Image.new("L", size, 0)
    for box in boxes:
        ImageDraw.Draw(made).rectangle((box[0], box[1], box[2] - 1, box[3] - 1), fill=255)
    return made


def drawn(*boxes: tuple[int, int, int, int]) -> Image.Image:
    """A subject layer: opaque everywhere, brown ink in the boxes on paper."""

    picture = Image.new("RGBA", SIZE, (*PAPER, 255))
    for box in boxes:
        picture.paste((150, 80, 40, 255), box)
    return picture


def count(made: Image.Image) -> int:
    return made.histogram()[255]


def test_ink_is_what_differs_from_the_paper() -> None:
    ink = ink_of(drawn((10, 10, 20, 20)), PAPER)

    assert ink.getbbox() == (10, 10, 20, 20) and count(ink) == 100


def test_pieces_that_do_not_touch_are_counted_apart() -> None:
    found = components(mask((0, 0, 10, 10), (20, 0, 25, 5), (10, 10, 12, 12)))

    # The third square touches the first only at a corner, which still joins them.
    assert sorted((part.area, part.box) for part in found) == [
        (25, (20, 0, 25, 5)), (104, (0, 0, 12, 12))
    ]


def test_a_mask_loses_its_specks_and_gains_what_it_encloses() -> None:
    ring = ImageChops.subtract(mask((20, 20, 60, 60)), mask((30, 30, 50, 50)))
    ring.paste(255, (150, 100, 153, 103))

    (cleaned,) = clean_masks(drawn(), [PartMask("leg", ring)], PAPER)

    assert cleaned.mask.getbbox() == (20, 20, 60, 60) and count(cleaned.mask) == 1600


def test_a_mask_stays_on_the_subject() -> None:
    subject = drawn()
    subject.putalpha(mask((0, 0, 100, 120)))

    (cleaned,) = clean_masks(subject, [PartMask("tail", mask((80, 10, 140, 40)))], PAPER)

    assert cleaned.mask.getbbox() == (80, 10, 100, 40)


def test_each_pixel_has_one_owner_and_the_body_lies_behind() -> None:
    found = [
        PartMask("leg", mask((60, 60, 80, 110))),
        PartMask("body", mask((20, 20, 120, 80))),
        PartMask("head", mask((100, 5, 140, 40))),
    ]

    cleaned = clean_masks(drawn(), found, PAPER)

    assert [part.concept for part in cleaned] == ["body", "head", "leg"]
    body, head, leg = (part.mask for part in cleaned)
    assert count(leg) == 20 * 50 and count(head) == 40 * 35
    assert ImageChops.darker(body, leg).getbbox() is None
    assert ImageChops.darker(body, head).getbbox() is None


def test_masks_of_another_size_are_fitted_to_the_subject() -> None:
    small = mask((10, 10, 30, 30), size=(100, 60))

    (cleaned,) = clean_masks(drawn(), [PartMask("leg", small)], PAPER)

    assert cleaned.mask.size == SIZE and cleaned.mask.getbbox() == (20, 20, 60, 60)


def wheel_with_a_line_through_it() -> Image.Image:
    picture = Image.new("RGBA", SIZE, (*PAPER, 255))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((60, 30, 130, 100), outline=(30, 30, 30, 255), width=5)
    draw.ellipse((88, 58, 102, 72), outline=(30, 30, 30, 255), width=3)
    draw.line((10, 55, 190, 55), fill=(200, 40, 40, 255), width=5)
    draw.line((20, 104, 180, 104), fill=(40, 90, 200, 255), width=4)  # the road touches it
    return picture


def test_a_line_that_runs_through_a_wheel_is_told_apart_from_it() -> None:
    ink = ink_of(wheel_with_a_line_through_it(), PAPER)

    crossing = crossing_lines(ink, (60, 30, 131, 101))

    for x in (70, 95, 120):
        assert crossing.getpixel((x, 55)) == 255
    for point in ((95, 32), (95, 98), (62, 75), (95, 60)):  # tyre and hub stay with the wheel
        assert crossing.getpixel(point) == 0
    assert crossing.getpixel((95, 104)) == 0


def test_a_wheel_mask_keeps_its_drawn_lines_without_the_line_through_it() -> None:
    disc = Image.new("L", SIZE, 0)
    ImageDraw.Draw(disc).ellipse((60, 30, 130, 100), fill=255)

    (cleaned,) = clean_masks(wheel_with_a_line_through_it(), [PartMask("wheel", disc)], PAPER)

    assert cleaned.mask.getpixel((95, 32)) == 255 and cleaned.mask.getpixel((95, 59)) == 255
    assert cleaned.mask.getpixel((75, 55)) == 0
    assert cleaned.mask.getpixel((80, 80)) == 0  # empty paper inside does not turn


def test_one_mask_holding_two_legs_gives_two_and_a_gap_in_a_stroke_does_not() -> None:
    both = mask((20, 20, 30, 80), (60, 20, 70, 80))
    broken = mask((100, 20, 110, 48), (100, 53, 110, 80))

    found = clean_masks(drawn(), [PartMask("leg", both), PartMask("leg", broken)], PAPER)

    assert sorted(part.mask.getbbox() for part in found) == [
        (20, 20, 30, 80), (60, 20, 70, 80), (100, 20, 110, 80)
    ]


def test_the_hub_stays_whole_where_the_line_runs_over_it() -> None:
    picture = wheel_with_a_line_through_it()
    ImageDraw.Draw(picture).line((10, 63, 190, 63), fill=(200, 40, 40, 255), width=5)
    disc = Image.new("L", SIZE, 0)
    ImageDraw.Draw(disc).ellipse((60, 30, 130, 100), fill=255)

    (cleaned,) = clean_masks(picture, [PartMask("wheel", disc)], PAPER)

    for x in (89, 101):  # the two places the line meets the hub
        assert cleaned.mask.getpixel((x, 63)) == 255
    assert cleaned.mask.getpixel((75, 63)) == 0 and cleaned.mask.getpixel((115, 63)) == 0


def test_a_wheel_covered_on_top_keeps_its_whole_round() -> None:
    picture = Image.new("RGBA", SIZE, (*PAPER, 255))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((60, 30, 130, 100), fill=(60, 160, 90, 255))
    draw.rectangle((50, 10, 140, 52), fill=(230, 130, 20, 255))  # a door over its top
    seen = Image.new("L", SIZE, 0)
    ImageDraw.Draw(seen).ellipse((60, 30, 130, 100), fill=255)
    ImageDraw.Draw(seen).rectangle((50, 10, 140, 52), fill=0)

    (cleaned,) = clean_masks(picture, [PartMask("wheel", seen)], PAPER)

    left, top, right, bottom = cleaned.mask.getbbox()
    assert abs(top - 30) <= 2 and abs(bottom - 101) <= 2
    assert cleaned.hidden is not None and cleaned.hidden.getpixel((95, 40)) == 255


def test_a_coloured_wheel_is_left_whole() -> None:
    picture = Image.new("RGBA", SIZE, (*PAPER, 255))
    draw = ImageDraw.Draw(picture)
    draw.rectangle((20, 20, 180, 62), outline=(200, 40, 40, 255), width=5)
    draw.line((40, 62, 40, 110), fill=(200, 40, 40, 255), width=5)
    draw.line((10, 108, 190, 108), fill=(40, 90, 200, 255), width=4)
    draw.ellipse((60, 40, 130, 110), fill=(60, 60, 60, 255))
    disc = Image.new("L", SIZE, 0)
    ImageDraw.Draw(disc).ellipse((60, 40, 130, 110), fill=255)

    (cleaned,) = clean_masks(picture, [PartMask("wheel", disc)], PAPER)

    assert count(cleaned.mask) == count(disc)


def test_a_colouring_beside_a_wheel_is_not_a_line_through_it() -> None:
    picture = Image.new("RGBA", SIZE, (*PAPER, 255))
    draw = ImageDraw.Draw(picture)
    draw.rectangle((10, 20, 190, 70), fill=(90, 170, 230, 255))
    draw.ellipse((60, 40, 130, 110), fill=(60, 60, 60, 255))

    assert crossing_lines(ink_of(picture, PAPER), (60, 40, 131, 111)).getbbox() is None


def test_the_true_wheels_of_a_car_come_out_round_and_alone() -> None:
    car = draw_subject(load_recipe("car"), "outline")
    subject = car.image.convert("RGBA")

    cleaned = clean_masks(subject, car.parts, PAPER)

    wheels = [part for part in cleaned if part.concept == "wheel"]
    assert len(wheels) == 2
    for wheel in wheels:
        left, top, right, bottom = wheel.mask.getbbox()
        assert 0.85 <= (right - left) / (bottom - top) <= 1.18


def test_what_was_behind_a_part_takes_the_colour_around_it() -> None:
    base = Image.new("RGBA", SIZE, (120, 200, 120, 255))
    ImageDraw.Draw(base).line((0, 20, 199, 20), fill=(10, 10, 10, 255), width=3)
    hole = mask((50, 22, 90, 60))
    punched = base.copy()
    punched.paste((0, 0, 0, 0), (50, 22, 90, 60))

    filled = fill_hidden(punched, hole)

    assert filled.getpixel((70, 40)) == (120, 200, 120, 255)
    assert filled.getpixel((55, 23)) == (120, 200, 120, 255)  # the dark line is not smeared in
    assert filled.getpixel((10, 20)) == (10, 10, 10, 255)


def test_nothing_outside_the_hole_changes_and_no_hole_stays_empty() -> None:
    base = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    base.paste((200, 180, 90, 255), (20, 20, 60, 60))
    hole = mask((60, 30, 75, 50))

    filled = fill_hidden(base, hole)

    assert filled.getpixel((70, 40)) == (200, 180, 90, 255)
    assert filled.getpixel((90, 40))[3] == 0
    assert fill_hidden(base, mask()).tobytes() == base.tobytes()
