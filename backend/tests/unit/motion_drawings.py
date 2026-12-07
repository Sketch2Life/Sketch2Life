"""In-memory drawings for the motion and cutout regressions."""

from PIL import Image, ImageDraw

BIRD_PARTS = {
    "wing": ((265, 197), (315, 185), (387, 202), (418, 225),
             (397, 248), (346, 257), (303, 238)),
    "beak": ((103, 162), (151, 143), (153, 182)),
    "tail": ((419, 217), (506, 166), (530, 194), (508, 247), (443, 254)),
    "leg": ((232, 279), (253, 279), (247, 302), (265, 317),
            (265, 325), (209, 325), (209, 314), (229, 302)),
    "leg2": ((342, 279), (364, 279), (365, 302), (387, 317),
             (387, 325), (328, 325), (328, 315), (343, 302)),
}


def bird_drawing(*, textured: bool = False, foot_drop: int = 0) -> Image.Image:
    picture = Image.new("RGB", (620, 420), "#9b6a46")
    draw = ImageDraw.Draw(picture)
    for y in (24, 78, 164, 250, 341, 397):
        draw.line((0, y, 619, y + 5), fill="#805536", width=3)
    draw.rectangle((28, 18, 592, 401), fill="#f8f4ed")
    draw.ellipse((478, 57, 535, 114), fill="#f7d038")
    for cloud in ((71, 64, 164, 87), (194, 46, 305, 71)):
        draw.ellipse(cloud, fill="#c5deef", outline="#789db5", width=3)
    draw.line((67, 324, 259, 327, 539, 323), fill="#88603f", width=14)
    draw.line((427, 324, 497, 355), fill="#88603f", width=6)

    ink = "#252c43"
    orange = "#ed801c"
    for points in (
        ((243, 279), (237, 305), (214, 317), (259, 317)),
        ((351, 279), (354, 306 + foot_drop), (332, 317 + foot_drop), (382, 317 + foot_drop)),
    ):
        draw.line(points, fill=orange, width=5, joint="curve")
    draw.polygon(BIRD_PARTS["tail"], fill="#397eca", outline=ink, width=5)
    draw.ellipse((158, 159, 463, 288), fill="#559bdd", outline=ink, width=5)
    draw.ellipse((143, 111, 258, 224), fill="#559bdd", outline=ink, width=5)
    draw.polygon(BIRD_PARTS["beak"], fill=orange, outline=ink, width=3)
    draw.ellipse((170, 138, 185, 154), fill=ink)
    if textured:
        # Short diagonal strokes on the blue body, leaving the original outline alone.
        blue = (85, 155, 221)
        for y in range(161, 287, 4):
            for x in range(152, 466, 9):
                end = (x + 8, y - 4)
                if picture.getpixel((x, y)) == blue and picture.getpixel(end) == blue:
                    draw.line(((x, y), end), fill="#bddaf1", width=2)
    draw.polygon(BIRD_PARTS["wing"], fill="#2864ac", outline=ink, width=5)
    draw.arc((300, 203, 397, 242), 10, 148, fill="#aacfed", width=4)
    return picture


def car_drawing() -> Image.Image:
    picture = Image.new("RGB", (650, 420), "#fcf9ee")
    draw = ImageDraw.Draw(picture)
    draw.ellipse((502, 35, 558, 91), fill="#f9d128")
    draw.rectangle((25, 355, 625, 391), fill="#818288")
    draw.line((29, 359, 621, 359), fill="#52555c", width=3)
    for x in (54, 190, 326, 462):
        draw.line((x, 377, x + 63, 377), fill="#f4f2e6", width=4)

    outline = "#282936"
    draw.polygon(((83, 268), (83, 220), (131, 196), (193, 184), (246, 115),
                  (425, 115), (486, 177), (554, 202), (563, 267), (537, 274), (102, 274)),
                 fill="#cf3637", outline=outline, width=5)
    draw.polygon(((204, 183), (251, 127), (329, 127), (329, 181)),
                 fill="#9cd2e7", outline=outline, width=4)
    draw.polygon(((344, 127), (419, 127), (473, 181), (344, 181)),
                 fill="#9cd2e7", outline=outline, width=4)
    draw.ellipse((92, 210, 142, 238), fill="#f6d424", outline=outline, width=3)
    for x in (204, 467):
        draw.ellipse((x - 51, 244, x + 51, 346), fill="#22232b")
        draw.ellipse((x - 20, 275, x + 20, 315), fill="#92939a")
        draw.ellipse((x - 8, 287, x + 8, 303), fill="#bdbec1")
        draw.ellipse((x + 9, 280, x + 15, 286), fill="#bdbec1")
    return picture


def girl_drawing() -> Image.Image:
    picture = Image.new("RGB", (600, 410), "#fcf9ee")
    draw = ImageDraw.Draw(picture)
    draw.ellipse((485, 44, 542, 101), fill="#f6cc33")
    draw.line((512, 296, 510, 353), fill="#378547", width=5)
    draw.ellipse((490, 320, 511, 336), fill="#378547")
    for x, y in ((499, 272), (514, 272), (493, 285), (519, 285), (507, 294)):
        draw.ellipse((x - 9, y - 9, x + 9, y + 9), fill="#cf6580")
    draw.ellipse((500, 277, 514, 291), fill="#e5a62f")

    ink = "#32273f"
    draw.line((96, 207, 170, 212, 264, 201), fill=ink, width=6)
    draw.line((327, 198, 406, 203, 474, 194), fill=ink, width=6)
    draw.line((260, 268, 247, 349), fill=ink, width=6)
    draw.line((329, 269, 341, 349), fill=ink, width=6)
    draw.ellipse((220, 345, 255, 358), fill="#553667", outline=ink, width=3)
    draw.ellipse((334, 345, 368, 358), fill="#553667", outline=ink, width=3)
    draw.polygon(((272, 172), (318, 172), (361, 277), (225, 277)),
                 fill="#bd5685", outline=ink, width=5)
    draw.ellipse((230, 72, 351, 184), fill="#efb98f", outline=ink, width=5)
    for x, y in ((244, 66), (263, 58), (284, 56), (306, 58), (325, 63)):
        draw.line((x, y, x - 12, 107, x - 17, 135), fill="#49304a", width=5)
    for x in (267, 315):
        draw.ellipse((x, 118, x + 7, 125), fill=ink)
    draw.arc((275, 131, 312, 156), 15, 165, fill=ink, width=3)
    return picture
