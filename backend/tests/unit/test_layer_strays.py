"""What else the child drew on the page (a round mark, lines under the subject, the table at the
edge) does not stay in the subject's cut once its parts hold most of it; specks and what touches a
part stay."""

from __future__ import annotations

from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.layers.core.strays import without_flecks, without_strays

_SIZE = (600, 400)
_BODY = (120, 120, 420, 300)


def _picture(*extra: tuple[str, tuple[int, ...]]) -> SubjectArt:
    picture = Image.new("RGBA", _SIZE, (0, 0, 0, 0))
    pen = ImageDraw.Draw(picture)
    pen.ellipse(_BODY, fill=(240, 140, 40, 255))
    for shape, box in extra:
        if shape == "ellipse":
            pen.ellipse(box, fill=(240, 230, 60, 255))
        elif shape == "line":
            pen.line(box, fill=(240, 230, 60, 255), width=3)
        else:
            pen.rectangle(box, fill=(60, 160, 220, 255))
    return SubjectArt(picture)


def _body_parts(box: tuple[int, int, int, int] = _BODY) -> list[PartMask]:
    mask = Image.new("L", _SIZE, 0)
    ImageDraw.Draw(mask).ellipse(box, fill=255)
    return [PartMask("body", mask)]


def _shown(art: SubjectArt, point: tuple[int, int], origin: tuple[int, int]) -> bool:
    x, y = point[0] - origin[0], point[1] - origin[1]
    if not (0 <= x < art.image.width and 0 <= y < art.image.height):
        return False
    value = art.image.getchannel("A").getpixel((x, y))
    return isinstance(value, int) and value > 0


def test_a_piece_drawn_apart_from_the_subject_is_left_out_and_the_cut_cropped_again() -> None:
    art = _picture(("band", (100, 360, 500, 375)))  # lines drawn well under the subject
    masks = _body_parts()

    kept, kept_masks = without_strays(art, masks)

    assert kept.image.getchannel("A").getbbox() == (0, 0, *kept.image.size)
    assert kept.image.size == (301, 181)  # the body alone
    assert kept_masks[0].mask.size == kept.image.size
    assert kept_masks[0].mask.getbbox() == (0, 0, 301, 181)


def test_a_broad_blob_on_a_thin_neck_that_holds_no_part_is_left_out() -> None:
    blot = ("ellipse", (470, 20, 570, 120))
    stroke = ("line", (490, 100, 400, 170))  # one crayon stroke that reaches the body
    art = _picture(blot, stroke)

    kept, _masks = without_strays(art, _body_parts())

    origin = (_BODY[0], 20)  # cropped: the body's left edge, still the stroke's top
    assert not _shown(kept, (520, 70), origin)  # the blot's middle
    assert _shown(kept, (270, 210), origin)  # the body


def test_specks_and_what_lies_close_to_the_subject_stay() -> None:
    art = _picture(
        ("band", (10, 10, 14, 14)),  # a speck far away: too small to be something drawn
        ("band", (200, 306, 300, 309)),  # a thin stroke just under the body
    )
    masks = _body_parts()

    kept, kept_masks = without_strays(art, masks)

    assert kept is art and kept_masks is masks


def test_flecks_do_not_set_the_crop_but_larger_detached_marks_stay() -> None:
    art = _picture(("band", (5, 5, 10, 10)), ("ellipse", (250, 45, 280, 72)))
    kept, masks = without_flecks(art, _body_parts())

    assert kept.image.size == (301, 256)
    assert _shown(kept, (265, 55), (120, 45))
    assert masks[0].mask.getbbox() == (0, 75, 301, 256)


def test_nothing_is_left_out_when_the_parts_hold_little_of_the_subject() -> None:
    art = _picture(("band", (100, 360, 500, 375)))
    masks = _body_parts((120, 120, 220, 300))  # a head, say: well under most of the subject

    kept, kept_masks = without_strays(art, masks)

    assert kept is art and kept_masks is masks


def test_a_whole_card_or_a_cut_without_parts_is_kept_as_it_is() -> None:
    art = _picture(("band", (100, 360, 500, 375)))
    card = SubjectArt(art.image, whole_card=True)

    assert without_strays(card, _body_parts())[0] is card
    assert without_strays(art, [])[0] is art


def test_a_dot_that_hangs_on_a_left_out_blob_but_touches_the_subject_stays() -> None:
    blot = ("ellipse", (470, 20, 570, 120))
    neck = ("line", (490, 100, 400, 170))  # the stroke that holds the blot to the body
    dot = ("band", (484, 108, 487, 111))  # beside the blot and right against the stroke
    art = _picture(blot, neck, dot)

    kept, _masks = without_strays(art, _body_parts())

    origin = (_BODY[0], _BODY[3] + 1 - kept.image.height)  # cropped: the body's left and bottom
    assert not _shown(kept, (520, 70), origin)  # the blot still goes
    assert _shown(kept, (486, 111), origin)  # what touches the subject's own outline stays
    assert _shown(kept, (270, 210), origin)
