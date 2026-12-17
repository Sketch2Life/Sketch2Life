"""FEAT-099 S7: parts are cut from the child's own pixels, and only those that pass move."""

from __future__ import annotations

import math

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.domain.layer_rig import plan_walk
from sketch2life.domain.layer_scene import Event, LayerScene
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer
from sketch2life.infrastructure.story_video.layers.core.rig import build_rig

SIZE = (400, 300)
BODY, HEAD = (60, 60, 300, 190), (290, 20, 390, 110)
LEG_COLOUR, BODY_COLOUR = (150, 80, 40, 255), (230, 170, 110, 255)


def share(box):
    return box[0] / SIZE[0], box[1] / SIZE[1], box[2] / SIZE[0], box[3] / SIZE[1]


def animal(legs=(90, 140, 210, 260), inside=False):
    picture = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    top, bottom = (90, 160) if inside else (165, 299)
    draw.ellipse(BODY, fill=BODY_COLOUR)
    draw.ellipse(HEAD, fill=BODY_COLOUR)
    boxes = []
    for left in legs:
        draw.rectangle((left, top, left + 18, bottom), fill=LEG_COLOUR)
        boxes.append(share((left, top, left + 19, bottom + 1)))
    parts = {"thân": (share(BODY),), "đầu": (share(HEAD),), "chân": tuple(boxes)}
    return picture, parts


def car(spoke=False):
    picture = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    draw.rectangle((20, 60, 380, 230), fill=BODY_COLOUR)
    boxes = []
    for left in (60, 240):
        wheel = (left, 180, left + 100, 280)
        draw.ellipse(wheel, fill=(250, 250, 250, 255), outline=(30, 30, 30, 255), width=7)
        draw.ellipse((left + 38, 218, left + 62, 242), outline=(30, 90, 200, 255), width=5)
        if spoke:
            draw.line((left + 50, 230, left + 95, 205), fill=(200, 30, 30, 255), width=9)
            draw.line((left + 50, 230, left + 20, 190), fill=(200, 30, 30, 255), width=9)
        boxes.append(share((left, 180, left + 101, 281)))
    return picture, {"thân xe": (share((20, 60, 380, 230)),), "bánh xe": tuple(boxes)}


def difference(a, b):
    """The share of pixels that clearly differ."""

    grey = ImageChops.difference(a.convert("RGBA"), b.convert("RGBA")).convert("RGBA")
    worst = Image.new("L", a.size, 0)
    for band in grey.split():
        worst = ImageChops.lighter(worst, band)
    return sum(worst.histogram()[40:]) / (a.width * a.height)


def inner(rig, layer):
    return layer.crop((rig.pad, rig.pad, rig.pad + rig.size[0], rig.pad + rig.size[1]))


def test_four_legs_under_a_body_are_cut_and_standing_still_changes_nothing():
    picture, parts = animal()
    rig, status = build_rig(picture, "legs", parts)

    assert status == "ok"
    assert len(rig.pieces) == 4
    assert rig.facing == "right"
    layer = rig.walking(None, 0.0)
    assert layer.size == (SIZE[0] + 2 * rig.pad, SIZE[1] + 2 * rig.pad)
    assert difference(inner(rig, layer), picture) < 0.002


def test_a_walking_leg_leans_while_the_body_and_head_stay_as_drawn():
    picture, parts = animal()
    rig, _status = build_rig(picture, "legs", parts)
    walk = plan_walk(
        distance=120.0, duration=5.0, legs=4, leg_length=rig.leg_length
    )
    moved = inner(rig, rig.walking(walk, 2.0))

    above = (0, 0, SIZE[0], 155)
    assert difference(moved.crop(above), picture.crop(above)) < 0.002
    below = (0, 200, SIZE[0], SIZE[1])
    assert difference(moved.crop(below), picture.crop(below)) > 0.02


def test_only_the_childs_colours_appear_in_a_posed_drawing():
    picture, parts = animal()
    rig, _status = build_rig(picture, "legs", parts)
    walk = plan_walk(distance=120.0, duration=5.0, legs=4, leg_length=rig.leg_length)
    layer = rig.walking(walk, 1.7)
    drawn = [pixel[:3] for _count, pixel in layer.getcolors(100_000) if pixel[3] == 255]

    assert drawn
    for colour in drawn:  # one of the two colours, or a blend of them along an edge
        for value, a, b in zip(colour, BODY_COLOUR, LEG_COLOUR, strict=False):
            assert min(a, b) - 12 <= value <= max(a, b) + 12, colour


@pytest.mark.parametrize(
    ("picture_and_parts", "status"),
    [
        (animal(inside=True), "PART_INSIDE_BODY"),  # lines drawn on the body are not legs to swing
        (animal(legs=(90, 160, 240)), "LEG_COUNT"),
        (({}, {}), "NO_PARTS"),
    ],
)
def test_legs_that_fail_a_check_stay_still(picture_and_parts, status):
    picture, parts = picture_and_parts
    if not parts:
        picture = animal()[0]
    assert build_rig(picture, "legs", parts) == (None, status)


def test_walking_needs_a_body_a_head_that_points_and_feet_on_the_ground():
    picture, parts = animal()
    without_body = {"chân": parts["chân"]}
    assert build_rig(picture, "legs", without_body) == (None, "NO_BODY")
    no_head = {name: boxes for name, boxes in parts.items() if name != "đầu"}
    assert build_rig(picture, "legs", no_head) == (None, "NO_FACING")
    left, top, right, _bottom = parts["chân"][0]
    short = {**parts, "chân": ((left, top, right, 0.7), *parts["chân"][1:])}
    assert build_rig(picture, "legs", short) == (None, "LEG_OFF_GROUND")


def test_a_round_wheel_turns_in_place():
    picture, parts = car()
    rig, status = build_rig(picture, "wheels", parts)

    assert status == "ok"
    assert len(rig.pieces) == 2
    assert difference(inner(rig, rig.rolling(0.0)), picture) < 0.002
    turned = inner(rig, rig.rolling(40.0))
    roof = (0, 0, SIZE[0], 175)
    assert difference(turned.crop(roof), picture.crop(roof)) == 0.0
    assert turned.getchannel("A").getbbox() == picture.getchannel("A").getbbox()


def test_a_wheel_with_the_frame_running_through_it_stays_still():
    picture, parts = car(spoke=True)
    assert build_rig(picture, "wheels", parts) == (None, "WHEEL_HOLDS_OTHER_LINES")


def test_a_box_that_is_not_round_is_no_wheel():
    picture, parts = car()
    flat = {**parts, "bánh xe": (share((60, 220, 200, 280)),)}
    assert build_rig(picture, "wheels", flat) == (None, "WHEEL_NOT_ROUND")


def butterfly():
    picture = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((185, 60, 215, 260), fill=(90, 50, 30, 255))
    wings = ((30, 70, 188, 220), (212, 70, 370, 220))
    for wing in wings:
        draw.ellipse(wing, fill=(240, 120, 160, 255))
    return picture, {
        "thân": (share((185, 60, 216, 261)),),
        "cánh": tuple(share((a, b, c + 1, d + 1)) for a, b, c, d in wings),
    }


def test_side_wings_fold_towards_the_body_and_open_again():
    picture, parts = butterfly()
    rig, status = build_rig(picture, "wings", parts)

    assert status == "ok"
    assert difference(inner(rig, rig.waving(0.0, 1.0)), picture) < 0.002
    folded = rig.waving(0.35, 1.0).getchannel("A").getbbox()
    open_box = rig.waving(0.0, 1.0).getchannel("A").getbbox()
    assert folded[2] - folded[0] < (open_box[2] - open_box[0]) - 40
    assert difference(inner(rig, rig.waving(0.35, 0.0)), picture) < 0.002


def test_a_tail_beats_about_where_it_joins_the_body():
    picture = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((40, 80, 300, 220), fill=(80, 150, 220, 255))
    draw.polygon(((270, 150), (390, 70), (390, 230)), fill=(80, 150, 220, 255))
    parts = {"thân": (share((40, 80, 301, 221)),), "đuôi": (share((270, 70, 391, 231)),)}
    rig, status = build_rig(picture, "swim", parts)

    assert status == "ok"
    beat = inner(rig, rig.waving(0.275, 1.0))
    head = (0, 0, 200, SIZE[1])
    assert difference(beat.crop(head), picture.crop(head)) == 0.0
    tail = (310, 40, SIZE[0], 260)
    assert difference(beat.crop(tail), picture.crop(tail)) > 0.03
    joint = (280, 140, 296, 160)  # no gap opens where the tail joins
    assert beat.crop(joint).getchannel("A").getextrema() == (255, 255)


def test_an_unknown_family_moves_nothing():
    picture, parts = animal()
    assert build_rig(picture, None, parts) == (None, "NO_FAMILY")


# ------------------------------------------------------------- inside the renderer
def renderer_for(picture, parts, family, size=(640, 360)):
    return LayerRenderer(SubjectArt(picture), parts=parts, family=family, size=size, fps=24)


def moving_scene(motion, label, duration=6_000):
    event = Event("move", 400, duration - 200, label, motion=motion)
    return LayerScene(duration, motion, "none", (event,))


def blobs(frame, row, colour):
    """Centres of the runs of one colour along a row."""

    found, run = [], []
    for x in range(frame.width + 1):
        pixel = frame.getpixel((x, row)) if x < frame.width else (0, 0, 0)
        if all(abs(a - b) <= 40 for a, b in zip(pixel, colour[:3], strict=False)):
            run.append(x)
        elif run:
            if len(run) >= 4:
                found.append((run[0] + run[-1]) / 2)
            run = []
    return found


def test_a_walking_animal_goes_forward_and_a_standing_foot_never_slides():
    picture, parts = animal(legs=(80, 250))
    renderer = renderer_for(picture, parts, "legs")
    layer, (_left, top) = renderer.rest_layer()
    ground = top + layer.height - 2
    tracks: list[list[float]] = []
    live: list[list[float]] = []
    for frame in renderer.frames(moving_scene("travel", "chạy")):
        now = []
        for x in blobs(frame, ground, LEG_COLOUR):
            track = next((t for t in live if abs(t[-1] - x) <= 1.5), None)
            if track is None:
                track = []
                tracks.append(track)
            track.append(x)
            now.append(track)
        live = now

    report = renderer.report
    assert report.rig == "ok"
    assert report.walked_px > 40
    assert report.outside_frame == 0
    assert report.subject_boxes[-1][2] > report.subject_boxes[0][2] + 30  # it faces right
    assert len(tracks) >= 4  # it stepped
    for track in tracks:
        assert max(track) - min(track) <= 3.0, track


def test_wheels_turn_by_exactly_the_way_the_car_travels():
    picture, parts = car()
    draw = ImageDraw.Draw(picture)
    draw.ellipse((106, 181, 114, 189), fill=(20, 160, 60, 255))  # a mark on the first tyre
    renderer = renderer_for(picture, parts, "wheels")
    layer, _home = renderer.rest_layer()
    scale = layer.width / SIZE[0]
    edge = layer.getchannel("A").getbbox()
    hub = (110.5 * scale - edge[0], 230.5 * scale - edge[1])  # of the first wheel, from the box

    def mark(frame, box):
        centre = (box[0] + hub[0], box[1] + hub[1])
        reach = 48 * scale
        points = [
            (x + 0.5, y + 0.5)
            for x in range(round(centre[0] - reach), round(centre[0] + reach))
            for y in range(round(centre[1] - reach), round(centre[1] + reach))
            if all(
                abs(a - b) <= 50
                for a, b in zip(frame.getpixel((x, y)), (20, 160, 60), strict=False)
            )
        ]
        assert points
        x = sum(p[0] for p in points) / len(points) - centre[0]
        y = sum(p[1] for p in points) / len(points) - centre[1]
        return math.degrees(math.atan2(y, x))

    frames = list(renderer.frames(moving_scene("travel", "lăn")))
    boxes = renderer.report.subject_boxes
    assert renderer.report.rig == "ok"
    first = mark(frames[0], boxes[0])
    for index in (30, 60, 90):
        travelled = boxes[index][0] - boxes[0][0]
        turned = math.degrees(travelled / (50.5 * scale))
        off = (mark(frames[index], boxes[index]) - first - turned + 180) % 360 - 180
        assert abs(off) <= 8, (index, travelled)


def test_a_floating_butterfly_beats_its_wings():
    picture, parts = butterfly()
    renderer = renderer_for(picture, parts, "wings")
    list(renderer.frames(LayerScene(3_000, "float", "none", ())))
    widths = [right - left for left, _top, right, _bottom in renderer.report.subject_boxes]

    assert renderer.report.rig == "ok"
    assert max(widths) - min(widths) > 25


def test_parts_that_fail_leave_the_video_exactly_as_without_them():
    picture, parts = animal(inside=True)
    scene = moving_scene("travel", "chạy", 3_000)
    failed = renderer_for(picture, parts, "legs")
    plain = renderer_for(picture, parts, None)

    for ours, theirs in zip(failed.frames(scene), plain.frames(scene), strict=True):
        assert ours.tobytes() == theirs.tobytes()
    assert failed.report.rig == "PART_INSIDE_BODY"
    assert failed.report.walked_px == 0


def test_the_same_walk_gives_the_same_frames():
    picture, parts = animal()
    scene = moving_scene("travel", "chạy", 3_500)
    first = [f.tobytes() for f in renderer_for(picture, parts, "legs").frames(scene)]
    again = [f.tobytes() for f in renderer_for(picture, parts, "legs").frames(scene)]

    assert first == again


@pytest.mark.parametrize("edge", [205, 221, 238])
def test_a_wheel_showing_the_edge_of_the_body_through_it_stays_still(edge):
    paper, fill = (247, 244, 236, 255), (255, 215, 170, 255)  # two pale fills, a thin line between
    picture = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    draw.rectangle((20, 60, 380, edge), fill=fill)
    boxes = []
    for left in (60, 240):
        wheel = (left, 180, left + 100, 280)
        below = Image.new("L", SIZE, 0)
        ImageDraw.Draw(below).ellipse(wheel, fill=255)
        ImageDraw.Draw(below).rectangle((0, 0, SIZE[0], edge), fill=0)
        picture.paste(paper, mask=below)
        draw.ellipse(wheel, outline=(200, 30, 30, 255), width=3)
        draw.ellipse((left + 28, 208, left + 72, 252), outline=(30, 90, 200, 255), width=4)
        boxes.append(share((left, 180, left + 101, 281)))
    draw.line((20, edge, 380, edge), fill=LEG_COLOUR, width=3)
    parts = {"thân xe": (share((20, 60, 380, edge + 2)),), "bánh xe": tuple(boxes)}

    assert build_rig(picture, "wheels", parts) == (None, "WHEEL_HOLDS_OTHER_LINES")


def test_a_wing_holding_something_else_keeps_both_wings_still():
    picture, parts = butterfly()
    ImageDraw.Draw(picture).line((200, 240, 390, 60), fill=(40, 40, 40, 255), width=12)
    held = {**parts, "đũa": (share((200, 55, 396, 246)),)}  # reaches far outside the wing

    assert build_rig(picture, "wings", held) == (None, "PART_HOLDS_OTHER_LINES")


def test_a_mark_drawn_on_a_wing_moves_with_it():
    picture, parts = butterfly()
    ImageDraw.Draw(picture).ellipse((80, 110, 130, 160), outline=(60, 40, 160, 255), width=6)
    marked = {**parts, "chấm tròn": (share((80, 110, 131, 161)),)}

    rig, status = build_rig(picture, "wings", marked)
    assert status == "ok"
    assert len(rig.pieces) == 2


def islands(layer):
    """How many separate drawn pieces a layer shows."""

    mask = layer.getchannel("A").point(lambda value: 255 if value > 127 else 0)
    mask = mask.filter(ImageFilter.MaxFilter(3))
    found = 0
    while box := mask.getbbox():
        row = mask.crop((box[0], box[1], box[2], box[1] + 1)).getbbox()
        ImageDraw.floodfill(mask, (box[0] + row[0], box[1]), 0)
        found += 1
    return found


def test_a_tail_at_the_end_of_a_stalk_never_comes_off():
    picture = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    blue = (80, 150, 220, 255)
    draw.ellipse((150, 40, 350, 150), fill=blue)
    draw.line((185, 125, 90, 222), fill=blue, width=16)
    draw.polygon(((90, 212), (20, 285), (90, 262), (160, 285)), fill=blue)
    parts = {"thân": (share((150, 40, 351, 151)),), "đuôi": (share((18, 212, 162, 287)),)}
    rig, status = build_rig(picture, "swim", parts)

    assert status == "ok"
    for index in range(12):
        assert islands(rig.waving(index * 0.1, 1.0)) == 1, index


def test_a_part_that_would_come_off_the_body_stays_still():
    picture = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    blue = (80, 150, 220, 255)
    draw.rectangle((20, 40, 380, 120), fill=blue)
    for x in (45, 355):  # a long fin hanging from two thin ends far apart
        draw.line((x, 115, x, 200), fill=blue, width=6)
    draw.line((42, 197, 358, 197), fill=blue, width=8)
    parts = {"thân": (share((20, 40, 381, 121)),), "vây": (share((40, 122, 362, 203)),)}

    assert build_rig(picture, "swim", parts) == (None, "PART_COMES_OFF")
