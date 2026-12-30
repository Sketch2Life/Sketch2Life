"""What the engine does to supporting pictures: openings in a cut prop, stirring plants."""

from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.painted import _cut
from sketch2life.infrastructure.story_video.layers.core.things import stirred


def test_the_white_closed_in_by_a_things_outline_is_cut_out() -> None:
    picture = Image.new("RGB", (200, 200), "white")
    ImageDraw.Draw(picture).rectangle((40, 40, 160, 160), outline=(150, 40, 30), width=14)

    art = _cut(picture, None)

    assert art is not None
    alpha = art.getchannel("A")
    assert alpha.getpixel((art.width // 2, art.height // 2)) == 0
    assert alpha.getpixel((4, art.height // 2)) > 200


def test_a_plant_leans_from_its_foot_and_a_stall_stands_still() -> None:
    picture = Image.new("RGBA", (40, 100), (30, 140, 40, 255))

    assert stirred(picture, (10, 20), "market_stall", 0.7) == (picture, (10, 20))
    leaning, at = stirred(picture, (10, 20), "flower_bush", 0.7)
    side = (leaning.width - picture.width) // 2
    assert at == (10 - side, 20)
    top, foot = (leaning.crop((0, row, leaning.width, row + 1)).getbbox() for row in (0, 99))
    assert top is not None and foot is not None
    assert abs(foot[0] - side) <= 1 < abs(top[0] - side)
