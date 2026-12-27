"""A person's rig: arms drawn along the body still move (held at the shoulder only), and a cut
with a leg torn in two does not win over a clean one."""

from __future__ import annotations

from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.bend import build_bending_rig
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.layers.scene.making import _moving_cut

PAPER = (247, 244, 236)
SIZE = (200, 300)


def _person() -> tuple[Image.Image, list[PartMask]]:
    """Front-facing: head, a coat, sleeves hanging down touching the coat all along, two legs."""

    image = Image.new("RGBA", SIZE, (*PAPER, 0))
    parts: list[PartMask] = []

    def add(concept: str, colour: tuple[int, int, int], box: tuple[int, int, int, int], *,
            round_: bool = False) -> None:
        mask = Image.new("L", SIZE, 0)
        pen = ImageDraw.Draw(mask)
        (pen.ellipse if round_ else pen.rectangle)(box, fill=255)
        image.paste((*colour, 255), (0, 0), mask)
        for part in parts:
            part.mask.paste(0, (0, 0), mask)
        parts.append(PartMask(concept, mask))

    add("head", (240, 190, 150), (75, 10, 125, 60), round_=True)
    add("body", (235, 235, 240), (70, 60, 130, 190))
    add("arm", (200, 200, 215), (52, 62, 70, 170))  # the sleeve lies against the coat
    add("arm", (200, 200, 215), (130, 62, 148, 170))
    add("leg", (60, 60, 70), (78, 190, 94, 285))
    add("leg", (60, 60, 70), (106, 190, 122, 285))
    # The coat's outline belongs to no part: it is the still drawing the sleeves lie against.
    outline = Image.new("L", SIZE, 0)
    ImageDraw.Draw(outline).rectangle((68, 58, 132, 192), outline=255, width=3)
    image.paste((40, 40, 50, 255), (0, 0), outline)
    for part in parts:
        part.mask.paste(0, (0, 0), outline)
    return image, parts


def test_sleeves_drawn_along_the_body_become_moving_arms() -> None:
    image, parts = _person()
    rig, status = build_bending_rig(image, "person", parts, PAPER, "front")

    assert status == "ok" and rig is not None
    assert sorted(piece.kind for piece in rig.pieces) == ["arm", "arm", "leg", "leg"]
    for arm in (piece for piece in rig.pieces if piece.kind == "arm"):
        assert arm.pivot[1] < 90  # turns at the shoulder, not halfway down the sleeve
    bent: list = []
    rig.person_motion(.3, 0, 1, bent=bent)  # a wave raises one arm
    assert bent


def _torn(parts: list[PartMask]) -> list[PartMask]:
    """The same cut with the left leg torn into an upper and a lower leg mask."""

    out: list[PartMask] = []
    for part in parts:
        box = part.mask.getbbox()
        if part.concept == "leg" and box is not None and box[0] < SIZE[0] // 2:
            middle = (box[1] + box[3]) // 2
            upper, lower = part.mask.copy(), part.mask.copy()
            upper.paste(0, (0, middle, SIZE[0], SIZE[1]))
            lower.paste(0, (0, 0, SIZE[0], middle))
            out += [PartMask("leg", upper), PartMask("leg", lower)]
        else:
            out.append(part)
    return out


def test_a_person_cut_with_a_leg_torn_in_two_does_not_win() -> None:
    image, parts = _person()
    torn = _torn(parts)
    art = SubjectArt(image, False, PAPER)
    rig, _ = build_bending_rig(image, "person", torn, PAPER, "front")
    assert rig is not None and sum(piece.kind == "leg" for piece in rig.pieces) == 3

    for offered in ([parts, torn], [torn, parts]):
        assert _moving_cut(art, "person", offered, "front", image) is parts
