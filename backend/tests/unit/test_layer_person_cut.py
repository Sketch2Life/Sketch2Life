"""A person's cut: small see-through holes are shut, the drawn ground under the feet is dropped."""

from __future__ import annotations

from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.layers.families.person.cut import (
    clear_of_ground,
    person_cut,
    small_holes_shut,
)

_SIZE = (200, 300)
_SKIN = (240, 180, 140, 255)


def _mask(*boxes: tuple[int, int, int, int]) -> Image.Image:
    mask = Image.new("L", _SIZE)
    pen = ImageDraw.Draw(mask)
    for box in boxes:
        pen.rectangle(box, fill=255)
    return mask


def _person(*, grass: bool = True, hole: tuple[int, int, int, int] | None = None) -> tuple[
    SubjectArt, list[PartMask]
]:
    head, body = (70, 10, 130, 70), (60, 70, 140, 200)
    arms = ((30, 80, 59, 180), (141, 80, 170, 180))
    legs = ((70, 201, 95, 280), (105, 201, 130, 280))
    image = Image.new("RGBA", _SIZE, (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    for box in (head, body, *arms, *legs):
        pen.rectangle(box, fill=_SKIN)
    if grass:  # a wide drawn grass strip under and beside the shoes
        pen.rectangle((10, 270, 190, 290), fill=(60, 160, 60, 255))
    if hole is not None:
        pen.rectangle(hole, fill=(0, 0, 0, 0))
    masks = [
        PartMask("head", _mask(head)), PartMask("body", _mask(body)),
        *(PartMask("arm", _mask(arm)) for arm in arms),
        *(PartMask("leg", _mask(leg)) for leg in legs),
    ]
    return SubjectArt(image, False, (230, 230, 230)), masks


def test_drawn_grass_beside_the_feet_is_dropped_and_the_legs_stay() -> None:
    art, masks = _person()
    trimmed, cut = clear_of_ground(art, masks)

    alpha = trimmed.image.getchannel("A")
    # Cropped to the person: the grass reached 10..190 across, the arms only 30..170.
    assert trimmed.image.width == 141
    assert all(part.mask.size == trimmed.image.size for part in cut)
    # The legs, down to the shoes, are still there; the grass between them is gone.
    legs = [part.mask.getbbox() for part in cut if part.concept == "leg"]
    for box in legs:
        assert alpha.getpixel(((box[0] + box[2]) // 2, box[3] - 2)) == 255
    between = ((legs[0][2] + legs[1][0]) // 2, legs[0][3] - 2)
    assert alpha.getpixel(between) == 0


def test_grass_drawn_right_under_a_shoe_goes_with_the_rest() -> None:
    art, masks = _person()
    trimmed, cut = clear_of_ground(art, masks)

    alpha = trimmed.image.getchannel("A")
    soles = [part.mask.getbbox() for part in cut if part.concept == "leg"]
    for box in soles:
        middle = (box[0] + box[2]) // 2
        assert alpha.getpixel((middle, box[3] - 1)) == 255  # the sole stays
        assert alpha.getpixel((box[2] + 2, box[3] - 3)) == 255  # the shoe's side edge stays
    # The grass under the shoes went: the picture ends right below the soles.
    assert alpha.height <= max(box[3] for box in soles) + 1


def test_nothing_changes_without_legs_or_drawn_ground_to_drop() -> None:
    art, masks = _person(grass=False)
    trimmed, cut = clear_of_ground(art, masks)
    assert trimmed.image.getchannel("A").histogram()[255] == art.image.getchannel(
        "A"
    ).histogram()[255]

    art, masks = _person()
    no_legs = [part for part in masks if part.concept != "leg"]
    unchanged, kept = clear_of_ground(art, no_legs)
    assert unchanged is art and kept == no_legs


def test_a_small_hole_inside_the_person_is_shut_in_the_drawings_colours() -> None:
    art, _ = _person(grass=False, hole=(95, 30, 100, 35))
    art = SubjectArt(art.image.copy(), False, art.paper)
    # The hole keeps the drawing's colour under its transparent alpha, as a cut does.
    pixels = art.image.load()
    for x in range(95, 101):
        for y in range(30, 36):
            pixels[x, y] = (*_SKIN[:3], 0)

    shut = small_holes_shut(art).image
    assert shut.getpixel((97, 32)) == _SKIN


def test_a_large_gap_closed_by_the_drawing_stays_open() -> None:
    art, _ = _person(grass=False, hole=(70, 90, 130, 190))  # far more than a hundredth
    shut = small_holes_shut(art).image
    assert shut.getpixel((100, 140))[3] == 0


def test_person_cut_does_both() -> None:
    art, masks = _person(hole=(95, 30, 100, 35))
    pixels = art.image.load()
    for x in range(95, 101):
        for y in range(30, 36):
            pixels[x, y] = (*_SKIN[:3], 0)
    made, cut = person_cut(art, masks)
    head = next(part.mask.getbbox() for part in cut if part.concept == "head")
    assert made.image.getpixel(((head[0] + head[2]) // 2, (head[1] + head[3]) // 2))[3] == 255
    assert made.image.width < art.image.width


def _outlined_legs() -> tuple[SubjectArt, list[PartMask]]:
    """Legs drawn as two crayon lines each with paper inside, black shoes, paper between the legs
    (the cut kept it), and leg parts found only roughly: one on the shoe, one on the paper."""

    paper, line, ink = (232, 230, 226, 255), (235, 140, 70, 255), (25, 25, 25, 255)
    head, body = (70, 10, 130, 70), (60, 70, 140, 200)
    arms = ((30, 80, 59, 180), (141, 80, 170, 180))
    image = Image.new("RGBA", _SIZE, (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    for box in (head, body, *arms):
        pen.rectangle(box, fill=_SKIN)
    pen.rectangle((60, 201, 140, 269), fill=paper)  # paper inside and between the legs
    for x in (70, 90, 107, 127):  # each leg: a left and a right crayon line
        pen.rectangle((x, 201, x + 3, 269), fill=line)
    pen.rectangle((60, 270, 95, 280), fill=ink)  # shoes
    pen.rectangle((105, 270, 140, 280), fill=ink)
    masks = [
        PartMask("head", _mask(head)), PartMask("body", _mask(body)),
        *(PartMask("arm", _mask(arm)) for arm in arms),
        PartMask("leg", _mask((58, 268, 85, 280))),  # found on the shoe only
        PartMask("leg", _mask((111, 201, 126, 280))),  # found on the paper between its lines
    ]
    return SubjectArt(image, False, (230, 230, 230)), masks


def test_a_leg_found_roughly_takes_the_lines_it_is_drawn_with() -> None:
    art, masks = _outlined_legs()
    trimmed, cut = clear_of_ground(art, masks)

    head = next(part.mask for part in cut if part.concept == "head").getbbox()
    assert head is not None
    dx, dy = head[0] - 70, head[1] - 10  # the crop moved the picture by this much
    alpha = trimmed.image.getchannel("A")

    def at(x: int, y: int) -> int:
        return int(alpha.getpixel((x + dx, y + dy)))  # type: ignore[arg-type]

    for x in (71, 91, 108, 128):  # every leg line stays, down from the dress
        assert at(x, 215) == 255 and at(x, 260) == 255
    assert at(80, 240) == 255  # the paper inside a leg is the leg's
    assert at(100, 240) == 0  # the paper between the legs is not
    assert at(62, 275) == 255 and at(138, 275) == 255  # both shoes
    legs = [part.mask for part in cut if part.concept == "leg"]
    assert legs[0].getpixel((91 + dx, 240 + dy)) == 255  # the left leg moves its own lines
    assert legs[1].getpixel((91 + dx, 240 + dy)) == 0
