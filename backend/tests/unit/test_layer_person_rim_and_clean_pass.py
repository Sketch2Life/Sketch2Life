"""A person's cut keeps no ring of bare paper round its lines, and two different places meet at
one narrow upright line while a walker goes from one to the other."""

from __future__ import annotations

from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.layers.families.person.cut import (
    without_hair_paper,
    without_paper_rim,
)
from sketch2life.infrastructure.story_video.layers.scene.transitions import overlap, passing


def _figure(ring: tuple[int, int, int]) -> SubjectArt:
    image = Image.new("RGBA", (200, 300), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rectangle((40, 40, 160, 260), fill=(*ring, 255))  # what the cut took in
    draw.rectangle((42, 42, 158, 258), fill=(30, 140, 60, 255))  # the crayon
    draw.rectangle((90, 120, 110, 140), fill=(255, 255, 255, 255))  # a white badge inside
    return SubjectArt(image)


def test_the_paper_ring_is_peeled_and_pale_crayon_inside_stays() -> None:
    art = _figure((255, 255, 255))
    body = PartMask("body", art.image.getchannel("A"))
    trimmed, masks = without_paper_rim(art, [body])
    alpha = trimmed.image.getchannel("A")
    assert alpha.getbbox() == (42, 42, 159, 259)
    assert alpha.getpixel((100, 130)) == 255
    assert masks[0].mask.getbbox() == (42, 42, 159, 259)


def test_a_coloured_edge_is_not_peeled() -> None:
    art = _figure((30, 140, 60))
    trimmed, _masks = without_paper_rim(art, [])
    assert trimmed is art


def test_a_drawing_that_is_mostly_pale_is_kept_whole() -> None:
    image = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
    ImageDraw.Draw(image).rectangle((10, 10, 30, 30), fill=(250, 250, 250, 255))
    art = SubjectArt(image)
    assert without_paper_rim(art, [])[0] is art


def test_two_places_meet_at_one_narrow_line_with_nothing_seen_through() -> None:
    width, height = 960, 540
    old = Image.new("RGB", (width, height), (200, 40, 40))
    new = Image.new("RGB", (width, height), (40, 40, 200))
    assert overlap(width, soft=True) <= round(width * 0.02)
    shown, _own = passing(old, new, 1, 0.5, keep="new", steady=True, soft=True)
    row = [shown.getpixel((x, height // 2)) for x in range(width)]
    mixed = [x for x, dot in enumerate(row) if dot not in ((200, 40, 40), (40, 40, 200))]
    assert mixed and max(mixed) - min(mixed) < overlap(width, soft=True)
    assert row[0] == (200, 40, 40) and row[-1] == (40, 40, 200)


def _head_with_hair() -> SubjectArt:
    image = Image.new("RGBA", (200, 400), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rectangle((40, 20, 160, 380), fill=(235, 235, 235, 255))  # the cut, bare paper in it
    for x in (40, 60, 160):
        draw.line((x, 20, x, 40), fill=(10, 10, 10, 255), width=4)  # hair strands up top
    draw.rectangle((40, 100, 160, 380), fill=(240, 170, 120, 255))  # the body
    draw.rectangle((90, 190, 110, 210), fill=(250, 250, 250, 255))  # a pale spot shut in by it
    return SubjectArt(image)


def test_paper_wedges_between_the_hair_strands_go_and_a_pale_face_stays() -> None:
    art, _ = without_hair_paper(_head_with_hair(), [])
    alpha = art.image.getchannel("A")

    assert alpha.getpixel((50, 30)) == 0  # paper between two strands, open to the outside
    assert alpha.getpixel((100, 200)) == 255  # a pale spot inside the body
    assert alpha.getpixel((40, 30)) == 255  # a strand itself stays
