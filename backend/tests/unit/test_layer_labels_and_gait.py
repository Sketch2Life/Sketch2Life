from PIL import Image, ImageChops, ImageDraw
from test_layer_renderer import _scene

from sketch2life.domain.layer_scene import Event
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for


def test_grounded_count_recovers_feet_and_reveals_badges_individually():
    art = Image.new("RGBA", (300, 170))
    draw = ImageDraw.Draw(art)
    draw.ellipse((0, 10, 299, 120), fill="brown")
    for x in (45, 86, 215, 255):
        draw.rectangle((x - 7, 95, x + 7, 169), fill="brown")
    size = (1280, 720)
    renderer = LayerRenderer(SubjectArt(art), size=size)
    setting = setting_for(Stage("garden", action="stay"), 2, size, key="dog")
    count = Event("count", 100, 2600, "ch\u00e2n", count=4, spoken_end_ms=2000)
    scene = _scene(count, duration=3000, motion="travel")

    for ms, expected in [(110, 1), (399, 1), (405, 2), (705, 3), (1005, 4), (1990, 4)]:
        renderer.still(scene, ms, setting)
        report = renderer.report
        assert list(report.number_places) == list(range(1, expected + 1))
        for number, (x, y) in report.number_places.items():
            foot_x, foot_y = report.number_points[number]
            assert abs(x - foot_x) <= 2
            assert foot_y < y - report.number_radius < y + report.number_radius < 0.86 * size[1]
            assert 0 < x - report.number_radius < x + report.number_radius < size[0]
    before = renderer.still(_scene(duration=3000, motion="travel"), 2260, setting)
    active = renderer.still(scene, 2130, setting)
    assert renderer.report.numbers_shown == [1, 2, 3, 4]
    faded = renderer.still(scene, 2260, setting)
    assert ImageChops.difference(before, active).getbbox()
    assert faded.tobytes() == before.tobytes()


def test_part_labels_point_at_torso_tail_ear_and_nose(monkeypatch):
    art = Image.new("RGBA", (300, 170))
    draw = ImageDraw.Draw(art)
    draw.ellipse((75, 55, 245, 125), fill="brown")
    draw.ellipse((27, 7, 107, 83), fill="brown")
    draw.line((248, 77, 277, 41), fill="brown", width=12)
    draw.rectangle((12, 52, 35, 63), fill="black")
    renderer = LayerRenderer(SubjectArt(art), size=(1280, 720), facing="left", subject_scale=0.5)
    setting = setting_for(Stage("garden"), 2, renderer.size, key="dog")

    leaders = []
    line = ImageDraw.ImageDraw.line

    def record(draw, xy, *args, **kwargs):
        if kwargs.get("fill") == (214, 100, 0):
            leaders.append(xy)
        return line(draw, xy, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "line", record)
    for label, box in [
        ("th\u00e2n h\u00ecnh", (0.25, 0.32, 0.81, 0.74)),
        ("\u0111u\u00f4i", (0.83, 0.24, 0.93, 0.45)),
        ("tai", (0.13, 0.06, 0.24, 0.24)),
        ("m\u0169i", (0.04, 0.30, 0.11, 0.37)),
    ]:
        leaders.clear()
        scene = _scene(Event("part", 0, 2000, label, (box,)))
        renderer.still(scene, 600, setting)
        flat = [v for item in leaders[-1] for v in (item if isinstance(item, tuple) else (item,))]
        (x0, y0), (x1, y1) = (flat[0], flat[1]), (flat[-2], flat[-1])  # a crayon line bends
        _, _, _, (left, top) = renderer._pose(scene, 600, 0)
        width, height = renderer.rest_layer()[0].size
        assert abs(x1 - (left + sum(box[::2]) * width / 2)) < 4
        assert abs(y1 - (top + sum(box[1::2]) * height / 2)) < 4
        # A tag outside the drawing can need a longer leader for an interior part.
        assert (x1 - x0) ** 2 + (y1 - y0) ** 2 <= max(width, height) ** 2


def test_angled_leg_keeps_its_narrow_hip_join_connected():
    from sketch2life.infrastructure.story_video.layers.core.bend import Bend, BendingRig, _leg
    from sketch2life.infrastructure.story_video.layers.core.cutout import components

    base = Image.new("RGBA", (100, 100))
    ImageDraw.Draw(base).rectangle((0, 0, 40, 34), fill="brown")
    leg = Image.new("RGBA", (3, 51), "brown")
    piece = Bend("leg", leg.convert("RGBa"), (40, 35), (40, 30), length=55)
    rig = BendingRig("legs", base.size, base, (piece,), "right", 14)

    for across in (0, 16, -16):
        posed = rig._compose([_leg(piece, across, 0.6, 1)])
        solid = posed.getchannel("A").point(lambda alpha: 255 if alpha >= 128 else 0)
        assert len(components(solid)) == 1, across


def test_walk_uses_diagonals_and_bobs_above_planted_feet():
    from test_layer_bend import animal

    from sketch2life.domain.layer_rig import plan_walk

    sketch = animal()
    size = (1280, 720)
    renderer = LayerRenderer(
        SubjectArt(sketch.image), family="legs", masks=sketch.parts, size=size, subject_scale=0.68
    )
    assert renderer.report.rig == "ok"
    setting = setting_for(Stage("garden", action="enter"), 2, size, key="dog")
    scene, _ = renderer._ready(_scene(duration=6500, motion="travel"), setting)
    assert renderer._stage_walk is not None
    start, walk = renderer._stage_walk
    boxes = []
    for tick in range(24, 72):
        layer, _, y, _ = renderer._pose(scene, start + tick * 1000 / 24, 1)
        _, top, _, bottom = layer.getbbox()
        boxes.append((y + top, y + bottom))
    tops, soles = zip(*boxes, strict=True)
    assert set(soles) == {round(size[1] * setting.backdrop.ground_y)}
    assert max(tops) - min(tops) in (3, 4, 5)  # FEAT-118 P15: a larger rise

    at_stop = [renderer._pose(scene, ms, 1)[0] for ms in (4900, 5250, 5600)]
    assert len({image.tobytes() for image in at_stop}) > 1
    tail_top = renderer._rig.pad + 75
    assert len({image.crop((0, 0, image.width, tail_top)).tobytes() for image in at_stop}) > 1

    four = plan_walk(distance=1000, duration=6, legs=4, leg_length=100)
    assert four is not None
    offsets = []
    for tick in range(36, 96):
        seconds = tick / 24
        first, second, third, fourth = (four.foot(i, seconds) for i in range(4))
        assert first == third and second == fourth
        assert min(first[1], second[1]) == 0
        offsets.extend((abs(first[0] - four.body(seconds)), abs(second[0] - four.body(seconds))))
    assert 21.2 <= max(offsets) <= 26.8  # tan(12–15 degrees) times a 100 px leg


def test_uneven_feet_have_one_clear_badge_row():
    art = Image.new("RGBA", (300, 170))
    draw = ImageDraw.Draw(art)
    draw.ellipse((0, 10, 299, 120), fill="brown")
    boxes = []
    for x, bottom in ((45, 145), (86, 150), (215, 169), (255, 165)):
        draw.rectangle((x - 7, 95, x + 7, bottom), fill="brown")
        boxes.append(((x - 7) / 300, 95 / 170, (x + 8) / 300, (bottom + 1) / 170))
    size = (1280, 720)
    renderer = LayerRenderer(SubjectArt(art), size=size, subject_scale=0.68)
    setting = setting_for(Stage("garden", action="stay"), 2, size, key="dog")
    count = Event("count", 0, 2600, "ch\u00e2n", tuple(boxes), 4)
    renderer.still(_scene(count, duration=3000, motion="travel"), 1300, setting)
    points = list(renderer.report.number_points.values())
    places = list(renderer.report.number_places.values())
    radius = renderer.report.number_radius
    assert len(places) == 4 and len({y for _, y in places}) == 1
    assert min(y - radius for _, y in places) > max(y for _, y in points)
    assert all(abs(x - foot[0]) <= 2 for (x, _), foot in zip(places, points, strict=True))
    assert all(b[0] - a[0] > 2 * radius for a, b in zip(places, places[1:], strict=False))
    assert all(0 < x - radius < x + radius < size[0] and y + radius < 0.862 * size[1] + 1
               for x, y in places)


def test_larger_dog_crosses_at_visible_edges_and_walks_inside_frame():
    from test_layer_bend import animal

    sketch = animal()
    size = (1280, 720)
    for facing in ("left", "right"):
        renderer = LayerRenderer(SubjectArt(sketch.image), family="legs", masks=sketch.parts,
                                 size=size, subject_scale=0.68, facing=facing)
        setting = setting_for(Stage("road", action="cross"), 2, size, key="dog", facing=facing)
        scene, count = renderer._ready(_scene(duration=6500, motion="travel"), setting,
                                       enter=True, leave=True)
        for index in range(count):
            ms = index * 1000 / renderer.fps
            crossing = renderer._entry if ms < renderer._entry_end else None
            if renderer._exit is not None and ms > renderer._exit.start:
                crossing = renderer._exit
            layer, x, y, _ = (renderer._crossing_pose(crossing, ms) if crossing else
                              renderer._pose(scene, ms, renderer.report.motion_scale))
            left, top, right, bottom = layer.getbbox()
            bounds = (left + x, top + y, right + x, bottom + y)
            assert 0 <= bounds[1] < bounds[3] < size[1] * 0.862
            if renderer._entry_end <= ms <= renderer._exit_start:
                assert 0 <= bounds[0] < bounds[2] <= size[0]
            if index == 0 or index == count - 1:
                assert bounds[2] <= 0 or bounds[0] >= size[0]
