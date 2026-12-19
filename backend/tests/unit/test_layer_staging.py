"""FEAT-099 Rev 9: the renderer showing a scene's stage: how near, which light, what is there and
where the subject goes."""

from __future__ import annotations

from dataclasses import replace

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageStat
from test_layer_renderer import LEGS, _art, _event, _scene

from sketch2life.domain.layer_beats import scene_beats
from sketch2life.domain.layer_moves import HOME_X, move_at
from sketch2life.domain.layer_scene import Subject, plan_scene
from sketch2life.domain.layer_stage import ACTIONS, THINGS, Proposal, SceneWords, Stage, plan_stages
from sketch2life.infrastructure.story_video.layers.core.art import cut_subject, paper_mask
from sketch2life.infrastructure.story_video.layers.core.painted import ScenePictures
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.core.things import thing_picture
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

SIZE = (640, 360)


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("grounded", [True, False])
def test_every_movement_stays_in_the_picture_and_a_walker_stays_on_the_ground(
    action: str, grounded: bool
) -> None:
    goal = (0.8, 0.45)
    for step in range(11):
        x, base, scale = move_at(action, step / 10, grounded=grounded, ground=0.79, goal=goal)

        assert 0.1 <= x <= 0.9 and 0.2 <= base <= 0.8 and 0.25 <= scale <= 1.0
        if grounded:
            assert base >= 0.79 - 0.13  # farther back on the ground, never in the air


def test_going_to_a_thing_ends_there_small_and_coming_in_ends_at_home() -> None:
    start = move_at("go_to", 0.0, grounded=False, ground=0.79, goal=(0.8, 0.4))
    end = move_at("go_to", 1.0, grounded=False, ground=0.79, goal=(0.8, 0.4))
    arrived = move_at("enter", 1.0, grounded=False, ground=0.79, goal=None)

    assert start[2] > 0.8 and end[2] <= 0.4
    assert abs(end[0] - 0.8) < 0.05 and abs(end[1] - 0.4) < 0.12
    assert arrived[0] == pytest.approx(HOME_X) and arrived[2] == pytest.approx(1.0)


@pytest.mark.parametrize("thing", THINGS)
def test_every_thing_has_a_picture_with_a_clear_background(thing: str) -> None:
    picture = thing_picture(thing, 200)
    alpha = picture.getchannel("A")

    assert picture.mode == "RGBA" and picture.height == 200
    assert alpha.getbbox() is not None and alpha.getpixel((0, 0)) == 0
    assert thing_picture(thing, 200).tobytes() == picture.tobytes()


def made(stage: Stage, *, facing: str | None = None, **options) -> tuple[LayerRenderer, list]:
    renderer = LayerRenderer(_art(), size=SIZE, fps=12, **options)
    setting = setting_for(stage, 1, SIZE, key="drawing", facing=facing)
    frames = list(renderer.frames(_scene(duration=5_000, motion="float"), setting))
    return renderer, frames


def widths(renderer: LayerRenderer) -> list[int]:
    return [right - left for left, _top, right, _bottom in renderer.report.subject_boxes]


def test_subject_size_is_pinned_across_scenes_and_actions() -> None:
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    sizes = set()
    for index, (view, action) in enumerate(
        (("wide", "enter"), ("medium", "cross"), ("close", "bob")), start=1
    ):
        setting = setting_for(Stage("garden", view=view, action=action), index, SIZE, key="drawing")
        list(renderer.frames(_scene(duration=2_000, motion="float"), setting))
        sizes.update(widths(renderer))
        assert renderer.report.outside_frame == 0

    assert len(sizes) == 1


@pytest.mark.parametrize("action", ACTIONS)
def test_no_staged_scene_lets_the_subject_leave_the_picture(action: str) -> None:
    things = ("hive",) if action in ("go_to", "land_on") else ()
    for view in ("wide", "close"):
        renderer, _frames = made(Stage("meadow", view=view, action=action, things=things,
                                       goal=things[0] if things else None))

        assert renderer.report.outside_frame == 0, view


def test_going_home_the_subject_stays_its_size_beside_the_hive() -> None:
    renderer, _frames = made(
        Stage("garden", view="wide", action="go_to", things=("hive",), goal="hive")
    )
    first, last = renderer.report.subject_boxes[0], renderer.report.subject_boxes[-1]
    hive = setting_for(
        Stage("garden", things=("hive",), goal="hive"), 1, SIZE, key="drawing"
    ).goal

    assert last[2] - last[0] == first[2] - first[0]
    assert last[0] > first[0] + 40  # it went towards the hive
    assert 0 < hive[0] * 640 - last[2] < 0.25 * 640  # and stands beside it, not over it


def test_a_subject_looking_left_travels_to_the_left() -> None:
    renderer, _frames = made(Stage("road", view="wide", action="cross"), facing="left")
    boxes = renderer.report.subject_boxes

    assert boxes[-1][0] < boxes[0][0] - 100


def test_the_light_changes_what_is_behind_and_not_the_drawing() -> None:
    day, shown_day = made(Stage("garden"))
    evening, shown_evening = made(Stage("garden", light="evening"))
    night, shown_night = made(Stage("garden", light="night"))
    corners = [ImageStat.Stat(frames[0].crop((0, 0, 80, 60))).mean
               for frames in (shown_day, shown_evening, shown_night)]
    left, top, right, bottom = day.report.subject_boxes[-1]
    layer, _where = day.rest_layer()

    assert corners[1][0] / max(corners[1][2], 1) > corners[0][0] / max(corners[0][2], 1)
    assert sum(corners[2]) < 0.7 * sum(corners[0])
    assert evening.report.subject_boxes == day.report.subject_boxes
    middle = ((left + right) // 2, (top + bottom) // 2)
    assert shown_day[-1].getpixel(middle) == shown_night[-1].getpixel(middle)


def test_the_things_of_a_scene_are_in_its_picture() -> None:
    _plain, without = made(Stage("meadow"))
    _with, shown = made(Stage("meadow", things=("hive", "flower")))

    assert ImageChops.difference(without[0], shown[0]).getbbox() is not None


def test_numbers_stay_off_a_subject_shown_close() -> None:
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    setting = setting_for(Stage("garden", view="close"), 1, SIZE, key="drawing")
    scene = _scene(_event("count", label="chân", boxes=LEGS, count=4, end=5_000), duration=5_000)

    list(renderer.frames(scene, setting))

    assert renderer.report.numbers_shown == [1, 2, 3, 4]
    assert renderer.report.numbers_over_subject == 0


def test_land_travel_and_leg_count_keep_the_soles_and_shadow_on_the_painted_ground() -> None:
    renderer = LayerRenderer(_art(), size=SIZE, fps=4)
    flat = (150, 190, 125)
    painted = ScenePictures(Image.new("RGB", SIZE, flat))
    count = _event("count", label="chân", boxes=LEGS, count=4, end=2_000)
    scene = _scene(count, duration=2_000, motion="travel")
    start = None

    for index, (place, action) in enumerate(
        (("garden", "enter"), ("road", "stay"), ("forest", "cross"),
         ("meadow", "stay"), ("farm", "wag")), 1
    ):
        setting = setting_for(Stage(place, action=action), index, SIZE, key="dog", painted=painted)
        ground = round(setting.backdrop.ground_y * SIZE[1])
        for frame in renderer.frames(scene, setting, start_at=start):
            left, _top, right, bottom = renderer.report.subject_boxes[-1]
            assert abs(bottom - ground) <= 1
            assert frame.getpixel(((left + right) // 2, ground + 2)) != flat
        start = renderer.end_position(scene, setting, start)


@pytest.mark.parametrize("boxes", [(), LEGS], ids=["unlocated", "located"])
def test_leg_counts_follow_the_legs_without_covering_captions(monkeypatch, boxes) -> None:
    pills = []
    draw_pill = ImageDraw.ImageDraw.rounded_rectangle

    def record_pill(draw, xy, *args, **kwargs):
        if kwargs.get("outline") == (255, 188, 0):
            pills.append(xy)
        return draw_pill(draw, xy, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "rounded_rectangle", record_pill)
    renderer = LayerRenderer(_art(), size=SIZE, fps=8)
    setting = setting_for(Stage("road", action="cross"), 2, SIZE, key="dog")
    count = _event("count", label="chân", boxes=boxes, count=4)

    list(renderer.frames(_scene(count, motion="travel"), setting))

    subjects = renderer.report.subject_boxes
    assert subjects[0][0] != subjects[-1][0]
    assert 0 < len(pills) < len(subjects)  # the small tag fades with the badges
    for (_, top, _, bottom), (x0, y0, x1, y1) in zip(subjects, pills, strict=False):
        assert 0 <= x0 < x1 <= SIZE[0] and 0 <= y0 < y1 <= SIZE[1] * 0.78
        assert (y0 + y1) / 2 >= top + 0.65 * (bottom - top)
    report = renderer.report
    assert report.numbers_shown == [1, 2, 3, 4]
    assert len(report.number_places) == 4


@pytest.mark.parametrize("view", ["medium", "close"])
@pytest.mark.parametrize("motion", ["float", "hop"])
def test_numbers_of_low_pieces_stand_under_a_subject_that_bobs(view: str, motion: str) -> None:
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    setting = setting_for(Stage("garden", view=view), 1, SIZE, key="drawing")
    scene = _scene(_event("count", label="chân", boxes=LEGS, count=4, end=5_000), duration=5_000,
                   motion=motion)

    list(renderer.frames(scene, setting))

    under = renderer.report.subject_boxes[-1][3]
    assert all(y > under for _x, y in renderer.report.number_places.values())


@pytest.mark.parametrize("action", ["land_on", "go_to", "leave"])
def test_parts_are_taught_before_the_subject_sets_off(action: str) -> None:
    things = () if action == "leave" else ("flower",)
    stage = Stage("garden", view="medium", action=action, things=things,
                  goal=things[0] if things else None)
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    scene = _scene(_event("count", label="chân", boxes=LEGS, count=4, end=4_000), duration=8_000)
    setting = setting_for(stage, 1, SIZE, key="drawing")
    labelled: list[int] = []
    for _frame in renderer.frames(scene, setting):
        labelled.append(renderer.report.labels)
    boxes = renderer.report.subject_boxes
    half = len(boxes) // 2

    assert renderer.report.numbers_shown == [1, 2, 3, 4]
    assert labelled[-1] == labelled[half + 3]  # nothing is pointed at on the way
    waiting = boxes[: half - 1]
    assert len(set(waiting)) > 1  # a gentle idle bob while waiting
    assert max(box[0] for box in waiting) == min(box[0] for box in waiting)
    assert 0 < max(box[1] for box in waiting) - min(box[1] for box in waiting) <= 3
    assert boxes[-1] != boxes[0]


def test_a_departing_subject_keeps_late_count_overlays_inside_speech() -> None:
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    setting = setting_for(Stage("garden", action="leave"), 1, SIZE, key="drawing")
    scene = _scene(
        _event("count", start=4_500, end=6_000, label="chân", boxes=LEGS, count=4),
        duration=8_000,
    )

    for ms, visible in [(4_499, False), (5_800, True), (6_000, False)]:
        renderer.still(scene, ms, setting)
        assert bool(renderer.report.labels) is visible
        assert renderer.report.numbers_shown == ([1, 2, 3, 4] if visible else [])


@pytest.mark.parametrize("leg_part", ["chân", "bốn chân đứng thẳng"])
def test_visible_feet_keep_the_count_and_the_lesson_word_nose_is_shown(leg_part: str) -> None:
    clauses = [("Chó có bốn chân đứng thẳng.", 200, 1_800), ("Chó có mũi đen.", 2_000, 3_000)]
    facts = [
        {"kind": "PART", "part": part, "text": clause[0], "key_terms": [part]}
        for part, clause in zip((leg_part, "mũi"), clauses, strict=True)
    ]
    scene = plan_scene(
        beats=scene_beats(clauses, facts, visible_parts=True), subject=Subject("chó"),
        duration_ms=4_000, age_months=60, is_first=False, is_last=False,
    )
    renderer = LayerRenderer(_art(), size=SIZE, fps=24)
    setting = setting_for(Stage("garden"), 1, SIZE, key="drawing")

    renderer.still(scene, 1_750, setting)
    assert renderer.report.texts == {"chân"}
    assert renderer.report.numbers_shown == [1, 2, 3, 4]
    assert len(renderer.report.number_points) == 4
    renderer.still(scene, 2_950, setting)
    assert renderer.report.texts == {"mũi"}  # a lesson word: shown beside the subject
    assert not renderer.report.numbers_shown
    renderer.still(scene, 3_999, setting)
    assert not renderer.report.texts
    renderer.still(scene, 4_000, setting)
    assert not renderer.report.texts


def test_short_count_reaches_four_before_its_spoken_window_closes() -> None:
    renderer = LayerRenderer(_art(), size=SIZE, fps=24)
    setting = setting_for(Stage("garden"), 1, SIZE, key="drawing")
    scene = _scene(
        _event("count", start=901, end=1454, label="chân", boxes=LEGS, count=4),
        duration=2_000,
    )

    renderer.still(scene, 925, setting)
    assert renderer.report.numbers_shown == [1]
    renderer.still(scene, 1420, setting)
    assert renderer.report.numbers_shown == [1, 2, 3, 4]
    renderer.still(scene, 1454, setting)
    assert renderer.report.numbers_shown == []


def test_a_late_part_label_leaves_time_for_departure() -> None:
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    setting = setting_for(Stage("garden", action="leave"), 1, SIZE, key="drawing")
    scene = _scene(_event("part", start=3_000, end=3_960, label="chân", boxes=LEGS), duration=4_000)

    list(renderer.frames(scene, setting))
    first = renderer.report.subject_boxes[0][0]
    moving = [box for box in renderer.report.subject_boxes if abs(box[0] - first) > 2]
    assert len(moving) >= 12


def test_a_scene_with_nothing_to_point_at_sets_off_at_once() -> None:
    renderer, _frames = made(Stage("meadow", action="leave"))
    boxes = renderer.report.subject_boxes

    assert boxes[len(boxes) * 3 // 4] != boxes[0]


@pytest.mark.parametrize("action", ["enter", "land_on", "rise", "descend"])
def test_a_close_subject_on_its_way_still_moves_by_itself(action: str) -> None:
    things = ("flower",) if action == "land_on" else ()
    renderer, _frames = made(
        Stage("meadow", view="close", action=action, things=things,
              goal=things[0] if things else None)
    )

    assert renderer.report.motion_scale > 0 and renderer.report.outside_frame == 0


def test_staged_bob_moves_the_whole_drawing_during_a_part_label() -> None:
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    setting = setting_for(Stage("garden", action="bob"), 1, SIZE, key="drawing")
    count = _event("count", label="chân", boxes=LEGS, count=4, end=2_000)
    scene = _scene(count, duration=2_000, motion="rest")

    list(renderer.frames(scene, setting))

    bottoms = [box[3] for box in renderer.report.subject_boxes]
    assert bottoms[0] - min(bottoms) >= 12
    assert renderer.report.numbers_shown == [1, 2, 3, 4]
    assert renderer.report.outside_frame == 0


def test_the_same_stage_gives_the_same_frames() -> None:
    stage = Stage("pond", action="cross")
    first = [frame.tobytes() for frame in made(stage)[1]]
    again = [frame.tobytes() for frame in made(stage)[1]]
    assert first == again


def _on_painting(stage: Stage, effect: str = "none", events: tuple = (), motion: str = "float"):
    from sketch2life.infrastructure.story_video.layers.core.painted import ScenePictures

    painted = ScenePictures(Image.new("RGB", (1280, 768), (90, 150, 90)))
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    setting = setting_for(stage, 1, SIZE, key="drawing", painted=painted)
    scene = _scene(*events, duration=5_000, motion=motion, effect=effect)
    return renderer, setting, list(renderer.frames(scene, setting))


def test_no_drawn_thing_stands_on_a_painting() -> None:
    _renderer, setting, _frames = _on_painting(Stage("garden", things=("flower", "bush")))

    assert setting.things == ()


@pytest.mark.parametrize(("action", "instead"), [("go_to", "cross"), ("land_on", "enter")])
def test_a_movement_to_a_thing_the_painting_lacks_still_moves(action: str, instead: str) -> None:
    stage = Stage("garden", action=action, things=("flower",), goal="flower")

    renderer, setting, _frames = _on_painting(stage, motion="rest")
    boxes = renderer.report.subject_boxes

    assert setting.stage.action == instead
    assert abs(boxes[-1][0] - boxes[0][0]) > 40


def test_a_painting_is_never_blurred_or_zoomed_far_in_a_close_view() -> None:
    _renderer, close, _frames = _on_painting(Stage("garden", view="close"))
    _other, medium, _more = _on_painting(Stage("garden", view="medium"))

    assert close.blur == 0.0 and close.zoom <= medium.zoom
    assert close.subject_size > medium.subject_size


def test_going_to_a_painted_thing_the_subject_stays_large_enough_to_see() -> None:
    near = move_at("go_to", 1.0, grounded=False, ground=0.79, goal=(0.8, 0.5), near=True)

    assert near[2] == pytest.approx(0.65)


@pytest.mark.parametrize("effect", ["sparkles", "stars", "clouds", "leaves"])
def test_no_decoration_is_drawn_over_a_painting(effect: str) -> None:
    plain = _on_painting(Stage("garden"))[2]
    decorated = _on_painting(Stage("garden"), effect=effect)[2]

    assert ImageChops.difference(plain[-1], decorated[-1]).getbbox() is None


@pytest.mark.parametrize("effect", ["bubbles", "dust", "rain"])
def test_what_belongs_to_the_movement_or_weather_is_still_drawn_on_a_painting(effect: str) -> None:
    plain = _on_painting(Stage("garden"))[2]
    shown = _on_painting(Stage("garden"), effect=effect)[2]

    difference = ImageChops.difference(plain[-1], shown[-1]).getbbox()
    # bubbles rise from water the plate must show; this plain plate has none
    assert (difference is None) == (effect in ("dust", "bubbles"))


# A subject crossing close up leaves no single place free; see the test of one move below.
@pytest.mark.parametrize(("action", "view"), [
    (action, view) for action in ("cross", "enter", "leave", "rise")
    for view in ("medium", "close") if (action, view) != ("cross", "close")
])
def test_a_label_keeps_one_place_while_its_subject_moves(action: str, view: str) -> None:
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    setting = setting_for(Stage("garden", view=view, action=action), 1, SIZE, key="drawing")
    scene = _scene(
        _event("move", label="bay", motion="float", end=5_000), duration=5_000, motion="float"
    )

    list(renderer.frames(scene, setting))
    spots = renderer.report.label_spots

    assert len(spots) > 20
    # The caption margin can force a side change as the subject crosses the frame.
    allowed_changes = int(action == "cross")
    changes = sum(a != b for a, b in zip(spots, spots[1:], strict=False))
    assert changes <= allowed_changes
    assert renderer.report.label_over_subject == 0


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("width", [180, 320])
def test_a_label_moves_once_at_most_and_only_to_stay_off_the_subject(
    action: str, width: int
) -> None:
    drawing = Image.new("RGB", (800, 600), (247, 244, 236))
    ImageDraw.Draw(drawing).ellipse(
        (400 - width, 120, 400 + width, 480), fill=(200, 150, 100), outline=(0, 0, 0), width=8
    )
    renderer = LayerRenderer(cut_subject(drawing, paper_mask(drawing)), size=SIZE, fps=12)
    painted = ScenePictures(Image.new("RGB", (1280, 768), (90, 150, 90)))
    setting = setting_for(
        Stage("garden", view="close", action=action), 1, SIZE, key="drawing", painted=painted
    )

    list(renderer.frames(
        _scene(_event("move", label="bay", motion="float", end=5_000),
               duration=5_000, motion="float"), setting
    ))
    spots = renderer.report.label_spots
    changes = sum(a != b for a, b in zip(spots, spots[1:], strict=False))

    assert spots and changes <= 1
    assert renderer.report.label_over_subject == 0


@pytest.mark.parametrize("action", ["cross", "rise", "enter"])
def test_a_label_stays_beside_a_subject_flying_high(action: str) -> None:
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    painted = ScenePictures(Image.new("RGB", (1280, 768), (90, 150, 90)))
    setting = setting_for(
        Stage("garden", view="close", action=action), 1, SIZE, key="drawing", painted=painted
    )
    renderer._on_ground = False
    setting.backdrop = replace(setting.backdrop, ground_y=0.6)  # nothing free above it

    list(renderer.frames(
        _scene(_event("move", label="bay", motion="float", end=5_000),
               duration=5_000, motion="float"), setting
    ))
    near = {0, 1, 2, 3, 4, 5, 11}

    assert renderer.report.label_spots and set(renderer.report.label_spots) <= near


def test_directed_fish_scenes_keep_the_medium_camera_even_when_a_fact_mentions_water():
    fish = (
        SceneWords(1, "Cá Mít xuất hiện bên rặng đá.", proposed=Proposal("water", view="medium"), directed=True),
        SceneWords(2, "Cá Mít dừng lại. Cá sống dưới nước.", part="vây",
                   proposed=Proposal("pond", view="medium"), directed=True),
    )
    stages = plan_stages(fish, base_place="water", family="swim", subject="cá")
    assert [stage.view for stage in stages] == ["medium", "medium"]


def test_fourth_number_is_visible_during_the_sentence_and_held_for_one_second() -> None:
    text = "Chó có bốn chân đứng thẳng."
    clauses = [(text, 602, 1747)]
    facts = [{"kind": "PART", "part": "chân", "text": text, "key_terms": ["chân"]}]
    scene = plan_scene(
        beats=scene_beats(clauses, facts, visible_parts=True),
        subject=Subject("chó", parts={"chân": LEGS}, countable=frozenset({"chân"})),
        duration_ms=3500, age_months=60, is_first=False, is_last=False,
    )
    (event,) = scene.events
    renderer = LayerRenderer(_art(), size=SIZE, fps=24)
    tick = 1000 / renderer.fps
    window = [index * tick for index in range(84) if event.start_ms <= index * tick < event.end_ms]
    counts = [renderer._numbered(event, ms) for ms in window]

    assert sorted(set(counts)) == [1, 2, 3, 4]
    assert clauses[0][1] <= window[counts.index(4)] <= clauses[0][2] - 250
    assert counts.count(4) >= renderer.fps


@pytest.mark.parametrize("mirrored", [False, True])
def test_rain_subject_travels_and_idles_smoothly_on_the_ground(mirrored) -> None:
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    painted = ScenePictures(Image.new("RGB", SIZE, (150, 190, 125)))
    start = None
    for index, (place, action) in enumerate(
        (("garden", "enter"), ("road", "stay"), ("forest", "cross"),
         ("farm", "stay"), ("room", "stay")), 1,
    ):
        setting = setting_for(
            Stage(place, action=action), index, SIZE, key="dog",
            facing="left" if mirrored else "right", painted=painted,
        )
        scene = _scene(duration=3_000, motion="travel")
        scene, ticks = renderer._ready(scene, setting, start_at=start)
        poses = [renderer._pose(scene, tick * 1000 / renderer.fps, 1) for tick in range(ticks)]
        soles = [layer.getbbox()[3] + y for layer, _x, y, _corner in poses]
        assert set(soles) == {round(setting.backdrop.ground_y * SIZE[1])}
        if action == "stay":
            assert len({x for _layer, x, _y, _corner in poses}) == 1
            masks = [layer.getchannel("A") for layer, _x, _y, _corner in poses]
            motion = [ImageChops.difference(masks[0], mask).getbbox() for mask in masks]
            assert sum(bounds is not None for bounds in motion) > ticks // 2, place
            assert masks[0].tobytes() == masks[-1].tobytes()
        else:
            x_steps = [b[1] - a[1] for a, b in zip(poses, poses[1:], strict=False)]
            assert (poses[-1][1] - poses[0][1]) * (-1 if mirrored else 1) > SIZE[0] * 0.15
            assert max(map(abs, x_steps)) < SIZE[0] * 0.055
        start = renderer.end_position(scene, setting, start)


@pytest.mark.parametrize("painted", [True])  # a drawn foreground is gone: only art has one
@pytest.mark.parametrize(
    ("view", "action"), [("wide", "stay"), ("medium", "stay"), ("medium", "cross")]
)
def test_visible_foreground_strip_matches_the_full_frame_resize(painted, view, action) -> None:
    artwork = ScenePictures(Image.effect_noise(SIZE, 30).convert("RGB")) if painted else None
    setting = setting_for(
        Stage("farm", view=view, action=action), 1, SIZE, key="dog", painted=artwork,
    )
    assert setting.backdrop.front is not None
    for progress in (0, 0.16, 0.31, 0.47, 0.65, 0.84, 1):
        full = setting._viewed(setting.backdrop.front, progress)
        before = Image.new("RGB", SIZE, "purple")
        before.paste(full, (0, 0), full)
        after = Image.new("RGB", SIZE, "purple")
        strip, at = setting.front(progress)
        assert strip.height < SIZE[1] // 8
        after.paste(strip, at, strip)
        assert ImageChops.difference(before, after).getbbox() is None


def test_stay_with_hop_motion_keeps_feet_on_ground():
    renderer = LayerRenderer(_art(), size=SIZE, fps=12, subject_scale=0.58)
    setting = setting_for(Stage("road", action="stay"), 1, SIZE, key="dog")
    scene, ticks = renderer._ready(_scene(duration=3000, motion="hop"), setting)
    for tick in range(ticks):
        layer, _x, y, _corner = renderer._pose(scene, tick * 1000 / renderer.fps, 1)
        assert y + layer.getchannel("A").getbbox()[3] == round(renderer._feet_now)
