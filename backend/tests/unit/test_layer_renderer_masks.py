"""FEAT-099 P3: the renderer moving a subject whose parts were found as masks."""

from __future__ import annotations

import pytest
from PIL import ImageChops, ImageDraw
from pinned_recipes import load_recipe

from sketch2life.benchmark.part_masks.scoring_set import draw_subject
from sketch2life.domain.layer_scene import Event, LayerScene
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.art import cut_subject, paper_mask
from sketch2life.infrastructure.story_video.layers.core.parts import cropped, part_boxes_from_masks
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

SIZE, FPS = (640, 360), 12


def prepared(subject: str):
    drawing = draw_subject(load_recipe(subject), "filled")
    mask = paper_mask(drawing.image)
    return cut_subject(drawing.image, mask), cropped(drawing.parts, mask.getbbox())


def renderer(subject: str, family: str, **options) -> LayerRenderer:
    art, found = prepared(subject)
    return LayerRenderer(art, family=family, masks=found, size=SIZE, fps=FPS, **options)


def moving(motion: str, duration_ms: int = 5_000) -> LayerScene:
    return LayerScene(
        duration_ms, motion, "none",
        (Event("move", 300, duration_ms - 100, "đi", motion=motion),),
    )


def test_a_dog_with_found_legs_walks_across() -> None:
    made = renderer("dog", "legs")

    frames = list(made.frames(moving("travel")))

    assert made.report.rig == "ok" and made.report.walked_px > 20
    assert made.report.outside_frame == 0
    assert ImageChops.difference(frames[0], frames[-1]).getbbox() is not None


def test_a_subject_whose_family_does_not_fit_moves_as_a_whole() -> None:
    made = renderer("dog", "wheels")

    list(made.frames(moving("travel", 1_000)))

    assert made.report.rig == "NO_PARTS" and made.report.walked_px == 0


def test_a_direction_from_the_reading_is_used() -> None:
    assert renderer("dog", "legs", facing="front").report.rig == "NO_FACING"
    assert renderer("dog", "legs", facing="left").report.rig == "ok"


def test_the_same_masks_give_the_same_frames() -> None:
    scene = moving("float", 1_000)

    first = [frame.tobytes() for frame in renderer("butterfly", "wings").frames(scene)]
    again = [frame.tobytes() for frame in renderer("butterfly", "wings").frames(scene)]

    assert first == again and len(set(first)) > 1


@pytest.mark.parametrize("template,leaders", [("count", 0), ("part", 1)])
def test_only_a_single_part_is_joined_to_its_label(monkeypatch, template, leaders) -> None:
    """The numbers already point at counted pieces; a line to their middle would end on the body."""

    lines: list[tuple] = []
    drawn = ImageDraw.ImageDraw.line

    def watched(draw, xy, *args, **kwargs):
        if kwargs.get("fill") == (214, 100, 0):  # the engine's orange
            lines.append(xy)
        return drawn(draw, xy, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "line", watched)
    made = renderer("dog", "legs")
    boxes = ((0.15, 0.7, 0.25, 1.0), (0.6, 0.7, 0.7, 1.0))
    event = Event(template, 0, 2_000, "chân", boxes, 2 if template == "count" else 0)

    made.still(LayerScene(2_000, "rest", "none", (event,)), 500)  # a tag leaves once read
    reach = made.report.number_radius + 1
    flat_lines = [
        [v for item in line for v in (item if isinstance(item, tuple) else (item,))]
        for line in lines
    ]
    to_label = [  # a number's own short line starts at the number
        line for line in flat_lines
        if not any(abs(line[0] - x) < 1 and abs(line[1] - y) <= reach
                   for x, y in made.report.number_places.values())
    ]

    assert made.report.labels == 1 and len(to_label) == leaders


def test_masks_take_the_place_of_boxes_for_the_labels() -> None:
    made = renderer("car", "wheels")

    scene = LayerScene(
        2_000, "travel", "none",
        (Event("part", 200, 1_800, "bánh xe", boxes=((0.1, 0.7, 0.35, 1.0),)),),
    )
    list(made.frames(scene))

    assert made.report.rig == "ok" and made.report.rings > 0


def test_count_badges_follow_the_stepping_legs(monkeypatch: pytest.MonkeyPatch) -> None:
    tags = []
    bitmap = ImageDraw.ImageDraw.bitmap

    def record_tag(draw, xy, shape, *args, **kwargs):
        # A tag is a crayon-rimmed paper shape: its box is where its mask is put.
        tags.append((xy[0], xy[1], xy[0] + shape.width, xy[1] + shape.height))
        return bitmap(draw, xy, shape, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "bitmap", record_tag)
    art, masks = prepared("dog")
    made = LayerRenderer(art, family="legs", masks=masks, size=SIZE, fps=FPS)
    legs = tuple(sorted(part_boxes_from_masks(masks, (0, 0, *art.image.size))["chân"]))
    count = Event("count", 0, 2_400, "chân", legs, 4)
    setting = setting_for(Stage("road", action="cross"), 1, SIZE, key="count")
    scene, _ = made._ready(LayerScene(4_000, "travel", "none", (count,)), setting)
    changed = False
    # All four badges are visible during the hold and fade. Afterward the report
    # retains their last visible positions while the dog walks on.
    for ms in (1_150, 1_350, 1_550, 1_750, 1_940, 2_025):
        layer, x, y, corner = made._pose(scene, ms, made.report.motion_scale)
        tags.clear()
        made.report.number_points.clear()
        made._frame(scene, ms, made.report.motion_scale)
        assert list(made.report.number_points) == [1, 2, 3, 4]
        alpha = layer.getchannel("A")
        for index, box in enumerate(legs, 1):
            point = made.report.number_points[index]
            original = made._foot_point(box, corner, None)
            changed |= abs(original[0] - point[0]) > 2
            px, py = round(point[0] - x), round(point[1] - y)
            assert alpha.crop((px - 5, py - 5, px + 6, py + 6)).getbbox()
        [(left, top, right, bottom)] = tags
        assert 0 <= left < right <= SIZE[0]
        assert 0 <= top < bottom <= SIZE[1] * 0.78 + 6  # the tag overshoots its box a little
        assert alpha.crop((int(left - x), int(top - y), int(right - x) + 1,
                           int(bottom - y) + 1)).getbbox() is None
        radius = made.report.number_radius
        for badge_x, badge_y in made.report.number_places.values():
            assert (right < badge_x - radius or left > badge_x + radius
                    or bottom < badge_y - radius or top > badge_y + radius)
    assert changed


def test_stage_travel_plants_feet_and_keeps_the_cut_continuous() -> None:
    from test_layer_bend import BLUE, GREEN, PAPER, RED, animal, where

    from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt

    sketch = animal()
    made = LayerRenderer(
        SubjectArt(sketch.image, paper=PAPER), family="legs", masks=sketch.parts,
        size=SIZE, fps=24, facing="right",
    )
    travel = LayerScene(5_000, "travel", "none", ())
    stage = setting_for(Stage("road", action="cross"), 1, SIZE, key="gait", facing="right")
    scene, count = made._ready(travel, stage)
    assert made.report.rig == "ok" and made._stage_walk is not None
    start, walk = made._stage_walk
    planted = {}
    checks = 0
    previous_corner = None
    for frame in range(count):
        ms = frame * 1000 / made.fps
        seconds = (ms - start) / 1000
        layer, x, y, corner = made._pose(scene, ms, 1.0)
        if previous_corner is not None:
            assert max(abs(a - b) for a, b in zip(corner, previous_corner, strict=True)) <= 5
        previous_corner = corner
        for leg, colour in enumerate((RED, BLUE)):
            offset, lift = walk.foot(leg, seconds)
            if lift > 0:
                planted.pop(leg, None)
                continue
            foot = where(layer, colour)
            _, _, _, bottom = foot.getbbox()
            left, _, right, _ = foot.crop((0, bottom - 3, foot.width, bottom)).getbbox()
            point = ((left + right) / 2 + x, bottom + y)
            if leg in planted and offset == planted[leg][0]:
                assert max(abs(a - b) for a, b in zip(point, planted[leg][1], strict=True)) <= 2
                checks += 1
            planted[leg] = (offset, point)
    assert checks > 60

    last, _, _, last_corner = made._pose(scene, made._last_ms(scene), 1.0)
    end = made.end_position(scene, stage)
    rest = setting_for(Stage("forest", action="stay"), 2, SIZE, key="gait", facing="right")
    rest_scene, _ = made._ready(travel, rest, start_at=end)
    first, _, _, first_corner = made._pose(rest_scene, 0, 1.0)
    assert first_corner == last_corner
    assert first.tobytes() == last.tobytes()
    idle, _, _, idle_corner = made._pose(rest_scene, 800, 1.0)
    assert idle_corner == first_corner
    assert where(idle, GREEN).tobytes() != where(first, GREEN).tobytes()
    # Standing, it breathes (the body sinks a little toward its feet) but takes no step: the
    # feet stay where they were planted.
    for colour in (RED, BLUE):
        still, moved = where(first, colour).getbbox(), where(idle, colour).getbbox()
        assert still is not None and moved is not None
        assert moved[3] == still[3] and abs(moved[0] - still[0]) <= 1
        assert abs(moved[2] - still[2]) <= 1


def test_filling_cutout_holes_matches_edge_connected_flood_fill() -> None:
    from PIL import Image, ImageDraw

    from sketch2life.infrastructure.story_video.layers.core.cutout import filled_in

    mask = Image.new("L", (40, 30))
    draw = ImageDraw.Draw(mask)
    draw.rectangle((0, 3, 11, 18), outline=255)
    draw.rectangle((15, 2, 30, 24), outline=255)
    draw.rectangle((18, 6, 24, 15), outline=255)
    draw.point((0, 3), fill=0)  # diagonal connection still encloses the hole
    draw.point((30, 12), fill=0)  # an edge connection opens the larger hole
    draw.line((37, 0, 37, 20), fill=180)
    draw.point((5, 8), fill=128)

    framed = Image.new("L", (42, 32))
    framed.paste(mask, (1, 1))
    ImageDraw.floodfill(framed, (0, 0), 128)
    expected = framed.crop((1, 1, 41, 31)).point(lambda pixel: 0 if pixel == 128 else 255)

    assert filled_in(mask).tobytes() == expected.tobytes()
