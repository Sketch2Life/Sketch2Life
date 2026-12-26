from io import BytesIO

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.art import (
    clean_subject_mask,
    cut_subject,
    outlined_subject_mask,
    photo_paper_bounds,
    photo_subject_mask,
    vehicle_subject,
)
from sketch2life.infrastructure.story_video.layers.families.plant.cutout import plant_subject_mask


def test_full_frame_seedling_drawing_keeps_the_whole_image() -> None:
    image = Image.new("RGB", (600, 400), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 201, 599, 399), fill=(140, 70, 40))
    draw.line((0, 200, 599, 200), fill="green", width=3)
    draw.line((300, 200, 300, 110), fill="green", width=5)
    draw.ellipse((260, 125, 300, 145), fill="green")
    draw.ellipse((300, 110, 340, 130), fill="green")
    assert photo_paper_bounds(image) == (0, 0, 600, 400)


def test_blank_strip_falls_back_but_coloured_subject_does_not() -> None:
    image = Image.new("RGB", (600, 400), "white")
    mask = Image.new("L", image.size)
    ImageDraw.Draw(mask).rectangle((570, 0, 599, 399), fill=255)
    assert cut_subject(image, mask).whole_card
    ImageDraw.Draw(image).rectangle((575, 50, 594, 350), fill="green")
    assert not cut_subject(image, mask).whole_card


@pytest.mark.parametrize("colour", [(20, 160, 30), (235, 205, 0)])
def test_photographed_paper_and_coloured_subject(colour):
    image = Image.new("RGB", (200, 160), (70, 45, 25))
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, 10, 189, 149), fill="white")
    draw.rectangle((50, 45, 135, 120), fill=colour, outline="black", width=3)
    draw.ellipse((155, 15, 175, 35), fill="yellow")
    bounds = photo_paper_bounds(image)
    assert bounds[0] > 0 and bounds[1] > 0
    assert bounds[2] < image.width and bounds[3] < image.height
    region = image.crop(bounds)
    mask = clean_subject_mask(photo_subject_mask(region), bounds, image.size,
                              (4, 4, 15, 16), ((15, 1, 19, 5),), 20)
    assert mask.getpixel((90 - bounds[0], 80 - bounds[1])) == 255
    assert mask.getpixel((165 - bounds[0], 25 - bounds[1])) == 0


def test_subject_touching_paper_edge_is_not_discarded_as_a_thin_component():
    image = Image.new("RGB", (100, 100), "white")
    ImageDraw.Draw(image).rectangle((0, 25, 65, 80), fill="green", outline="black", width=3)
    mask = clean_subject_mask(photo_subject_mask(image), (0, 0, 100, 100), image.size,
                              (0, 3, 15, 18), (), 20)
    assert mask.getpixel((10, 50)) == 255


@pytest.mark.parametrize("colour", ["saddlebrown", "royalblue"])
def test_outline_separates_connected_grass_and_distant_marks(colour):
    image = Image.new("RGB", (240, 180), "white")
    draw = ImageDraw.Draw(image)
    draw.ellipse((40, 40, 190, 130), fill=colour, outline="black", width=4)
    draw.line((80, 128, 80, 155), fill="black", width=5)
    draw.line((80, 155, 20, 155), fill="green", width=3)
    draw.ellipse((205, 10, 230, 35), fill="yellow")
    fallback = photo_subject_mask(image)
    mask = outlined_subject_mask(image, fallback)
    assert mask.getpixel((110, 80)) == 255
    assert mask.getpixel((80, 145)) == 255
    assert mask.getpixel((30, 155)) == 0
    assert mask.getpixel((215, 20)) == 0


def test_unoutlined_light_drawing_uses_fallback():
    image = Image.new("RGB", (100, 100), "white")
    ImageDraw.Draw(image).ellipse((15, 15, 85, 85), fill=(230, 180, 20))
    fallback = photo_subject_mask(image)
    assert outlined_subject_mask(image, fallback).tobytes() == fallback.tobytes()


@pytest.mark.parametrize("has_sail", [True, False])
def test_boat_cutout_keeps_yellow_crayon_and_removes_shaded_cream_paper(has_sail: bool) -> None:
    image = Image.new("RGB", (480, 360))
    draw = ImageDraw.Draw(image)
    for y in range(image.height):
        shade = y // 24 + y % 3
        draw.line((0, y, image.width - 1, y), fill=(248 - shade, 232 - shade, 196 - shade))

    if has_sail:
        sail = Image.new("L", image.size)
        ImageDraw.Draw(sail).polygon(((160, 45), (160, 230), (350, 220)), fill=255)
        crayon = Image.new("RGB", image.size, (250, 220, 0))
        texture = ImageDraw.Draw(crayon)
        for x in range(-100, image.width, 11):
            texture.line((x, 60, x + 105, 230), fill=(249, 231, 154), width=4)
        image.paste(crayon, mask=sail)

    draw.line((159, 44, 159, 259), fill="saddlebrown", width=8)
    draw.polygon(
        ((55, 251), (412, 251), (362, 313), (112, 313)),
        fill="royalblue",
        outline="black",
        width=5,
    )
    draw.ellipse((395, 25, 439, 69), fill=(250, 220, 0))
    with BytesIO() as buffer:
        image.save(buffer, "JPEG", quality=82)
        buffer.seek(0)
        with Image.open(buffer) as encoded:
            picture = encoded.convert("RGB")

    fallback = photo_subject_mask(picture)
    mask = outlined_subject_mask(picture, fallback)

    sail_centre = mask.crop((197, 143, 229, 180))
    assert sail_centre.getextrema() == ((255, 255) if has_sail else (0, 0))
    assert mask.getpixel((230, 284)) == 255
    assert mask.crop((250, 59, 305, 112)).getbbox() is None
    assert mask.getpixel((260, 239)) == 0
    assert mask.getpixel((416, 47)) == 0


def test_broken_back_outline_keeps_body_without_nearby_scenery():
    image = Image.new("RGB", (800, 450), "white")
    draw = ImageDraw.Draw(image)
    draw.ellipse((180, 150, 610, 320), fill="saddlebrown", outline="black", width=4)
    draw.line((330, 151, 365, 151), fill="white", width=12)
    draw.line((260, 317, 260, 390), fill="black", width=5)
    draw.line((260, 390, 80, 390), fill="green", width=4)
    draw.ellipse((690, 20, 740, 70), fill="yellow")
    mask = outlined_subject_mask(image, photo_subject_mask(image))
    assert mask.getpixel((350, 170)) == 255
    assert mask.getpixel((260, 370)) == 255
    assert mask.getpixel((100, 390)) == 0
    assert mask.getpixel((710, 40)) == 0


def test_narrow_leg_gaps_remain_transparent():
    image = Image.new("RGB", (800, 500), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((120, 100, 670, 260), fill="saddlebrown", outline="black", width=5)
    draw.rectangle((180, 250, 240, 420), fill="saddlebrown", outline="black", width=5)
    draw.rectangle((275, 250, 335, 420), fill="saddlebrown", outline="black", width=5)
    draw.rectangle((500, 250, 560, 420), fill="saddlebrown", outline="black", width=5)
    draw.rectangle((595, 250, 655, 420), fill="saddlebrown", outline="black", width=5)
    mask = outlined_subject_mask(image, photo_subject_mask(image))
    assert mask.getpixel((400, 150)) == 255
    assert mask.getpixel((210, 350)) == 255
    assert mask.getpixel((257, 350)) == 0
    assert mask.getpixel((577, 350)) == 0


@pytest.mark.parametrize(
    ("width", "jpeg"), [(800, False), (1200, False), (1536, False), (1200, True)]
)
def test_white_cow_body_stays_opaque_through_a_gap(width: int, jpeg: bool) -> None:
    def px(value: int) -> int:
        return round(value * width / 800)

    image = Image.new("RGB", (width, px(500)), "white")
    draw = ImageDraw.Draw(image)
    for x in (260, 305, 480, 525):
        draw.rectangle((px(x), px(280), px(x + 17), px(385)), fill="saddlebrown", outline="black")
    draw.ellipse((px(195), px(125), px(605), px(315)), fill="white", outline="black", width=px(5))
    draw.rectangle((width // 2 - 9, px(120), width // 2 + 8, px(133)), fill="white")
    for left, right in ((295, 388), (412, 505)):
        draw.rounded_rectangle(
            (px(left), px(140), px(right), px(295)), radius=px(16), fill="saddlebrown"
        )
    draw.line((px(260), px(385), px(120), px(385)), fill="green", width=px(4))
    draw.ellipse((px(650), px(50), px(710), px(110)), fill="gold")
    if jpeg:
        with BytesIO() as buffer:
            image.save(buffer, "JPEG", quality=82)
            buffer.seek(0)
            with Image.open(buffer) as encoded:
                image = encoded.convert("RGB")

    mask = outlined_subject_mask(image, photo_subject_mask(image))
    white_body = mask.crop((px(393), px(168), px(408), px(265)))
    hole_ratio = white_body.histogram()[0] / (white_body.width * white_body.height)
    assert hole_ratio < 0.01
    assert mask.getpixel((px(400), px(220))) == 255
    assert mask.getpixel((px(265), px(365))) == 255
    assert mask.getpixel((px(290), px(365))) == 0
    assert mask.getpixel((px(140), px(385))) == 0
    assert mask.getpixel((px(680), px(80))) == 0
    box = mask.getbbox()
    assert box is not None
    alpha = cut_subject(image, mask).image.getchannel("A")
    assert alpha.getbbox() == (0, 0, alpha.width, alpha.height)
    histogram = alpha.histogram()
    assert histogram[0] and histogram[255] and not sum(histogram[1:255])
    assert alpha.tobytes() == mask.crop(box).tobytes()


def test_coloured_body_mask_follows_the_outline_without_a_paper_fringe() -> None:
    image = Image.new("RGB", (1200, 800), "white")
    body = (77, 82, 1121, 720)
    ImageDraw.Draw(image).ellipse(body, fill="#d98639", outline="#402819", width=12)
    expected = Image.new("L", image.size)
    ImageDraw.Draw(expected).ellipse(body, fill=255)

    mask = outlined_subject_mask(image, photo_subject_mask(image))

    changed = sum(ImageChops.difference(mask, expected).histogram()[128:])
    assert changed <= image.width * image.height * 0.003


@pytest.mark.parametrize(("angle", "centre_alpha"), [(24, 0), (2, 255)])
def test_ring_interior_depends_on_whether_the_opening_can_close(
    angle: int, centre_alpha: int
) -> None:
    image = Image.new("RGB", (400, 300), "white")
    draw = ImageDraw.Draw(image)
    draw.arc((70, 40, 315, 265), angle, 360 - angle, fill="black", width=25)
    draw.ellipse((345, 25, 375, 55), fill="gold")
    mask = outlined_subject_mask(image, photo_subject_mask(image))
    assert mask.getpixel((82, 152)) == 255
    assert mask.getpixel((192, 152)) == centre_alpha
    assert mask.getpixel((300, 152)) == centre_alpha
    assert mask.getpixel((360, 40)) == 0


def test_plant_outline_keeps_white_bloom_and_green_stem_without_the_grass() -> None:
    image = Image.new("RGB", (400, 440), "white")
    draw = ImageDraw.Draw(image)
    draw.line((200, 175, 200, 399), fill="forestgreen", width=14)
    draw.ellipse((125, 240, 201, 275), fill="forestgreen")
    draw.ellipse((103, 42, 297, 191), fill="white", outline="black", width=5)
    draw.ellipse((177, 97, 223, 142), fill="gold")
    draw.rectangle((50, 390, 350, 411), fill="forestgreen")
    drawn = photo_subject_mask(image)
    chosen = outlined_subject_mask(image, drawn, attached=False)  # as the engine cuts a plant
    mask = plant_subject_mask(image, drawn, chosen)
    assert mask.getpixel((152, 110)) == 255
    assert mask.getpixel((200, 330)) == 255
    assert mask.getpixel((160, 256)) == 255
    assert mask.getpixel((140, 325)) == 0
    assert mask.getpixel((80, 400)) == 0


def test_vehicle_keeps_wheels_but_leaves_underbody_gap_and_road_transparent() -> None:
    image = Image.new("RGB", (400, 280), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((68, 70, 330, 155), fill="royalblue", outline="black", width=4)
    for x in (111, 285):
        draw.ellipse((x - 26, 129, x + 26, 181), fill="black")
    draw.line((30, 190, 370, 190), fill="black", width=4)
    vehicle = vehicle_subject(image)
    assert vehicle is not None
    mask, wheels, _ = vehicle
    assert len(wheels) == 2
    assert mask.getpixel((198, 110)) == 255
    assert mask.getpixel((111, 155)) == 255
    assert mask.getpixel((198, 174)) == 0
    assert mask.getpixel((198, 190)) == 0


def test_cutout_removes_white_outer_rim_and_keeps_pale_sail():
    image = Image.new("RGB", (100, 100), "white")
    draw = ImageDraw.Draw(image)
    draw.polygon(((30, 15), (30, 75), (80, 75)), fill=(250, 240, 120))
    draw.rectangle((45, 60, 50, 65), fill="white")
    mask = Image.new("L", image.size)
    ImageDraw.Draw(mask).polygon(((28, 13), (28, 77), (83, 77)), fill=255)
    art = cut_subject(image, mask).image
    alpha = art.getchannel("A")
    opaque = alpha.point(lambda value: 255 if value == 255 else 0)
    ring = ImageChops.subtract(opaque, opaque.filter(ImageFilter.MinFilter(3)))
    for rgb, edge in zip(art.convert("RGB").getdata(), ring.getdata(), strict=True):
        assert not (edge and all(channel > 235 for channel in rgb))
    assert art.getpixel((12, 52))[:3] == (250, 240, 120)
    assert art.getpixel((19, 49))[:3] == (255, 255, 255)
    assert art.getpixel((19, 49))[3] == 255
