"""FEAT-099 Rev 9 F5: legs of outlined and painted animals. Outline strokes go with the part they
edge, repeated masks count once, legs that touch step together, and a movement is refused only when
its posed frames break the drawing."""

from __future__ import annotations

from PIL import Image, ImageDraw
from test_layer_bend import BROWN, PAPER, RED, SIZE, where

from sketch2life.domain.layer_rig import plan_walk
from sketch2life.infrastructure.story_video.layers.core.bend import build_bending_rig
from sketch2life.infrastructure.story_video.layers.core.cutout import claim_strokes
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask, without_repeats

BLACK = (20, 20, 20)


def box_mask(*boxes: tuple[int, int, int, int]) -> Image.Image:
    mask = Image.new("L", SIZE, 0)
    for box in boxes:
        ImageDraw.Draw(mask).rectangle(box, fill=255)
    return mask


def outlined(legs: tuple[int, ...] = (110, 190), across: bool = False):
    """An animal facing right with thick outlines; each mask holds only the colour inside them."""

    image = Image.new("RGBA", SIZE, (*PAPER, 0))
    draw = ImageDraw.Draw(image)
    parts = []
    for x in legs:
        draw.rectangle((x - 9, 118, x + 9, 200), fill=(*RED, 255), outline=(*BLACK, 255), width=5)
    draw.ellipse((70, 60, 230, 130), fill=(*BROWN, 255), outline=(*BLACK, 255), width=6)
    draw.ellipse((210, 30, 270, 90), fill=(*BROWN, 255), outline=(*BLACK, 255), width=6)
    if across:
        draw.line((40, 172, 160, 172), fill=(*BLACK, 255), width=5)
    for x in legs:
        parts.append(PartMask("leg", box_mask((x - 4, 134, x + 4, 195))))
    body = Image.new("L", SIZE, 0)
    ImageDraw.Draw(body).ellipse((76, 66, 224, 124), fill=255)
    head = Image.new("L", SIZE, 0)
    ImageDraw.Draw(head).ellipse((216, 36, 264, 84), fill=255)
    return image, [PartMask("body", body), PartMask("head", head), *parts]


def test_a_mask_found_twice_counts_once_and_the_first_one_stays() -> None:
    first = PartMask("leg", box_mask((10, 10, 29, 59)))
    again = PartMask("leg", box_mask((12, 12, 29, 55)))
    other = PartMask("leg", box_mask((50, 10, 69, 59)))
    body = PartMask("body", box_mask((12, 12, 29, 55)))

    kept = without_repeats([first, again, other, body])

    assert kept == [first, other, body]


def test_the_outline_beside_a_part_goes_with_it_and_a_far_stroke_does_not() -> None:
    image, parts = outlined()
    ImageDraw.Draw(image).line((20, 20, 20, 210), fill=(*BLACK, 255), width=5)

    grown = claim_strokes(image, parts, PAPER, 16)

    leg = grown[2].mask
    assert leg.getpixel((103, 160)) == 255 and leg.getpixel((117, 160)) == 255  # both outlines
    assert all(part.mask.getpixel((20, 120)) == 0 for part in grown)
    assert [part.concept for part in grown] == [part.concept for part in parts]


def test_legs_with_thick_outlines_around_their_masks_walk() -> None:
    image, parts = outlined()

    rig, status = build_bending_rig(image, "legs", parts, PAPER)

    assert status == "ok"
    walk = plan_walk(distance=90, duration=5.0, legs=2, leg_length=rig.leg_length)
    moved = rig.walking(walk, 1.5)
    assert moved.tobytes() != rig.walking(None, 0.0).tobytes()


def test_a_stroke_that_a_moving_leg_would_tear_keeps_the_legs_still() -> None:
    image, parts = outlined(across=True)

    rig, status = build_bending_rig(image, "legs", parts, PAPER)

    assert status == "ok" and rig.held  # the drawing moves as one piece


def test_legs_that_touch_step_together() -> None:
    image, parts = outlined(legs=(100, 117, 170, 205))

    rig, status = build_bending_rig(image, "legs", parts, PAPER)

    assert status == "ok"
    assert rig.gait[0] == rig.gait[1] and rig.gait[2] != rig.gait[3]
    walk = plan_walk(distance=90, duration=5.0, legs=4, leg_length=rig.leg_length)
    heights = [
        where(rig.walking(walk, frame / 24), RED).getbbox() for frame in range(0, 120, 3)
    ]
    assert all(box is not None for box in heights)


def test_legs_apart_step_one_after_another() -> None:
    image, parts = outlined(legs=(95, 130, 170, 205))

    rig, status = build_bending_rig(image, "legs", parts, PAPER)

    assert status == "ok" and rig.gait == (0, 1, 2, 3)
