from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from test_layer_bend import PAPER
from test_layer_legs import BLACK, outlined

from sketch2life.infrastructure.story_video.layers.core.bend import build_bending_rig
from sketch2life.infrastructure.story_video.layers.core.cutout import binary, ink_of
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask

_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "day43_foot"
_PHOTO_PAPER = (204, 203, 207)
_MARK = (30, 20, 70, 255)
_CONCEPTS = ("head", "body", "leg", "leg", "leg", "leg", "tail")
_UNBOXED_CONCEPTS = ("leg", "leg", "leg", "tail", "leg", "head", "beak", "body")


@pytest.fixture
def missed_foot() -> tuple[Image.Image, list[PartMask]]:
    # The subject crop as provided to the rig, with one bit per original part mask.
    with Image.open(_FIXTURE / "subject.png") as subject:
        image = subject.convert("RGBA")
    with Image.open(_FIXTURE / "masks.png") as masks:
        return image, _unpack(masks, _CONCEPTS)


def _unpack(masks: Image.Image, concepts: tuple[str, ...]) -> list[PartMask]:
    return [
        PartMask(concept, masks.point([255 if value & (1 << index) else 0 for value in range(256)]))
        for index, concept in enumerate(concepts)
    ]


@pytest.fixture
def candidate_cut(missed_foot, request) -> tuple[Image.Image, list[PartMask]]:
    # Six bands pack the offered cuts in order, at the size before the rig resizes them.
    image, _ = missed_foot
    index = request.param
    concepts = _UNBOXED_CONCEPTS if index % 3 == 2 else _CONCEPTS
    with Image.open(_FIXTURE / "candidate-masks.png") as masks:
        width, height = masks.width, masks.height // 6
        band = masks.crop((0, index * height, width, (index + 1) * height))
        return image, _unpack(band, concepts)


def _perturb(part: PartMask, change: int | str) -> PartMask:
    if part.concept != "leg" or change == 0:
        return part
    if isinstance(change, int):
        edge = ImageFilter.MaxFilter if change > 0 else ImageFilter.MinFilter
        return PartMask(part.concept, part.mask.filter(edge(1 + 2 * abs(change))))
    mask = part.mask.copy()
    left, _, right, bottom = mask.getbbox()
    ImageDraw.Draw(mask).polygon(((left, bottom), (right, bottom), (right, bottom - 24)), fill=0)
    return PartMask(part.concept, mask)


@pytest.mark.parametrize("candidate_cut", range(6), indirect=True)
@pytest.mark.parametrize("change", (0, -1, -2, -3, 1, 2, 3, "clipped"))
def test_foot_ink_belongs_to_the_moving_leg(candidate_cut, change) -> None:
    image, parts = candidate_cut
    rig, status = build_bending_rig(
        image, "legs", [_perturb(part, change) for part in parts], _PHOTO_PAPER, "left",
    )

    assert status == "ok" and rig is not None
    assert rig.leg_count == 4
    feet = ((76, 245, 124, 294), (127, 245, 170, 294),
            (215, 245, 267, 285), (270, 238, 315, 280))
    solid = binary(image.getchannel("A"))
    premultiplied = image.convert("RGBa")
    legs = sorted((p for p in rig.pieces if p.kind == "leg"), key=lambda p: p.pivot[0])
    for leg, foot in zip(legs, feet, strict=True):
        original = solid.crop(foot)
        assert original.getbbox() is not None
        assert ImageChops.darker(original, rig.base.getchannel("A").crop(foot)).getbbox() is None
        moving = Image.new("RGBa", image.size)
        moving.paste(leg.image, leg.origin)
        difference = ImageChops.difference(premultiplied.crop(foot), moving.crop(foot))
        assert all(ImageChops.darker(original, ch).getbbox() is None for ch in difference.split())


def test_real_outline_rejoins_the_second_leg(missed_foot) -> None:
    image, parts = missed_foot
    rig, status = build_bending_rig(image, "legs", parts, _PHOTO_PAPER)

    assert status == "ok" and rig is not None
    assert rig.leg_count == 4 and rig.stride == 1.0
    lower_outline = (153, 245, 166, 274)
    original = ink_of(image, _PHOTO_PAPER).crop(lower_outline)
    assert original.getbbox() is not None
    stationary = rig.base.getchannel("A").crop(lower_outline)
    assert ImageChops.darker(original, stationary).getbbox() is None

    legs = sorted((piece for piece in rig.pieces if piece.kind == "leg"), key=lambda p: p.pivot[0])
    second = legs[1]
    moving = Image.new("L", image.size)
    moving.paste(second.image.getchannel("a"), second.origin)
    transferred = ImageChops.darker(original, moving.crop(lower_outline))
    original_alpha = ImageChops.darker(original, image.getchannel("A").crop(lower_outline))
    assert ImageChops.difference(transferred, original_alpha).getbbox() is None


def _assert_mark_stays(image: Image.Image, parts: list[PartMask], mark: Image.Image) -> None:
    image.paste(_MARK, mask=mark)
    rig, status = build_bending_rig(image, "legs", parts, _PHOTO_PAPER)

    assert status == "ok" and rig is not None
    changed = ImageChops.difference(image, rig.base)
    assert all(ImageChops.darker(channel, mark).getbbox() is None for channel in changed.split())


def test_body_line_touching_the_leg_stays_with_the_body(missed_foot) -> None:
    image, parts = missed_foot
    mark = Image.new("L", image.size)
    ImageDraw.Draw(mark).line((155, 234, 178, 234, 198, 224), fill=255)
    _assert_mark_stays(image, parts, mark)


def test_separate_object_touching_the_foot_stays_put(missed_foot) -> None:
    image, parts = missed_foot
    mark = Image.new("L", image.size)
    ImageDraw.Draw(mark).ellipse((161, 264, 175, 278), fill=255)
    _assert_mark_stays(image, parts, mark)


@pytest.mark.parametrize("candidate_cut", (3, 4), indirect=True)
@pytest.mark.parametrize("shape", ("body line", "object"))
def test_real2_nearby_ink_stays_put(candidate_cut, shape) -> None:
    image, parts = candidate_cut
    mark = Image.new("L", image.size)
    draw = ImageDraw.Draw(mark)
    if shape == "body line":
        draw.line((166, 234, 178, 234, 198, 224), fill=255)
        boundary = image.getchannel("A").filter(ImageFilter.MaxFilter(3))
        assert ImageChops.darker(boundary, mark).getbbox() is not None
    else:
        draw.ellipse((165, 262, 179, 276), fill=255)
        foreground = image.getchannel("A")
        assert ImageChops.darker(foreground, mark).getbbox() is None
        assert ImageChops.darker(foreground.filter(ImageFilter.MaxFilter(7)), mark).getbbox()
    _assert_mark_stays(image, parts, mark)


def test_missed_connected_foot_outline_moves_but_a_separate_mark_stays():
    image, parts = outlined()
    draw = ImageDraw.Draw(image)
    draw.line((110, 199, 145, 199, 145, 194), fill=(*BLACK, 255), width=3)
    draw.rectangle((150, 195, 153, 199), fill=(*BLACK, 255))

    rig, status = build_bending_rig(image, "legs", parts, PAPER)

    assert status == "ok"
    assert rig.base.getpixel((140, 199))[3] == 0
    assert rig.base.getpixel((151, 197)) == image.getpixel((151, 197))
