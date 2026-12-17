from PIL import Image, ImageDraw
from test_video_layers_engine import Reader, job

from sketch2life.infrastructure.story_video.layers.families.plant.cutout import plant_subject_mask
from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation

_RED, _GREEN, _GRASS = (222, 32, 30), (52, 172, 42), (150, 215, 60)


def _flower(*, grass: bool) -> Image.Image:
    """A crayon flower: a red head on a green stem with two leaves, growing from a grass edge."""

    paper = Image.new("RGB", (400, 460), (246, 246, 244))
    draw = ImageDraw.Draw(paper)
    draw.line((200, 150, 200, 420), fill=_GREEN, width=13)
    draw.ellipse((105, 255, 195, 305), fill=_GREEN)
    draw.ellipse((205, 250, 300, 300), fill=_GREEN)
    for x, y in ((200, 75), (140, 110), (260, 110), (160, 170), (240, 170)):
        draw.ellipse((x - 48, y - 48, x + 48, y + 48), fill=_RED)
    draw.ellipse((170, 100, 230, 160), fill=(250, 215, 20))
    if grass:
        blades = [(x, 425 if index % 2 else 400) for index, x in enumerate(range(30, 380, 14))]
        draw.line(blades, fill=_GRASS, width=7)
    return paper


def _art(drawing: Image.Image) -> Image.Image:
    return LayersScenePreparation(reader=Reader("none"), size=(640, 360)).prepare(
        job(label="flower", drawing=drawing)
    ).layers.art.image


def _count(art: Image.Image, colour: tuple[int, int, int]) -> int:
    return sum(
        1 for r, g, b, a in art.getdata()
        if a >= 128 and abs(r - colour[0]) + abs(g - colour[1]) + abs(b - colour[2]) < 40
    )


def test_flower_keeps_its_stem_and_leaves_and_stands_on_its_stem_without_the_grass():
    art = _art(_flower(grass=True))
    assert art.height > art.width * 1.25  # the head alone is about as wide as it is tall
    assert _count(art, _GREEN) > 6000  # stem and both leaves
    assert _count(art, _RED) > 15000
    assert _count(art, _GRASS) < 150
    foot = art.getchannel("A").crop((0, art.height - 6, art.width, art.height)).point(
        [0] * 128 + [255] * 128
    ).getbbox()
    assert foot is not None and foot[2] - foot[0] < art.width * .2  # it stands on its stem


def test_flower_cutout_has_no_rim_of_bare_paper_around_it():
    art = _art(_flower(grass=True))
    paper = sum(1 for r, g, b, a in art.getdata() if a >= 128 and min(r, g, b) > 225)
    drawn = sum(1 for pixel in art.getdata() if pixel[3] >= 128)
    assert paper < drawn * .04


def test_flower_without_grass_keeps_its_whole_stem():
    art = _art(_flower(grass=False))
    assert art.height > art.width * 1.6
    assert _count(art, _GREEN) > 6500


def test_plant_cutout_trims_exterior_paper_and_keeps_enclosed_texture():
    drawing = _flower(grass=False)
    draw = ImageDraw.Draw(drawing)
    draw.ellipse((175, 67, 186, 78), fill=(246, 246, 244))
    padded = Image.new("L", drawing.size)
    outline = ImageDraw.Draw(padded)
    outline.rectangle((85, 22, 314, 225), fill=255)
    outline.rectangle((188, 220, 212, 427), fill=255)
    outline.rectangle((101, 246, 304, 309), fill=255)

    mask = plant_subject_mask(drawing, padded, padded)

    assert mask.getpixel((192, 350)) == 0
    assert mask.getpixel((200, 350)) == 255
    assert mask.getpixel((180, 72)) == 255
