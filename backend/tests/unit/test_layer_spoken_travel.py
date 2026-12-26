"""A subject travels across the picture while the words say it walks or runs, and stands between."""

from dataclasses import replace

from test_layer_bend import PAPER, animal

from sketch2life.domain.layer_scene import Beat, LayerScene
from sketch2life.domain.layer_stage import Proposal, SceneWords, Stage
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.scene.engine import LayerAssets, setting_of
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

SIZE, FPS = (1280, 720), 24
_SAFE = 0.05


def _renderer(family: str | None = "legs", facing: str = "right") -> LayerRenderer:
    sketch = animal()
    return LayerRenderer(
        SubjectArt(sketch.image, paper=PAPER), family=family,
        masks=sketch.parts if family == "legs" else (), size=SIZE, fps=FPS, facing=facing,
        subject_scale=0.68,
    )


def _told(renderer: LayerRenderer, spans, *, duration=7_000, action="cross", facing="right"):
    setting = replace(
        setting_for(Stage("garden", action=action), 1, SIZE, key="dog", facing=facing),
        travel=tuple(spans),
    )
    scene, count = renderer._ready(LayerScene(duration, "travel", "none", ()), setting)
    middles = []
    for frame in range(count):
        layer, x, _y, _corner = renderer._pose(scene, frame * 1000 / FPS, 1.0)
        left, _top, right, _bottom = layer.getbbox()
        middles.append((x + left, x + right))
    return middles


def _at(middles, ms: float) -> float:
    left, right = middles[min(len(middles) - 1, round(ms * FPS / 1000))]
    return (left + right) / 2


def test_a_walker_goes_while_walking_is_spoken_and_stands_while_it_is_not():
    renderer = _renderer()
    middles = _told(renderer, [(500, 2_500, "walk"), (4_500, 6_500, "walk")])
    assert renderer.report.rig == "ok" and len(renderer._stage_walks) == 2
    assert abs(_at(middles, 0) - _at(middles, 450)) <= 8  # it waits for the verb
    first = _at(middles, 2_700) - _at(middles, 500)
    assert first > 0.15 * SIZE[0]  # a real way across the picture, not a shuffle
    assert abs(_at(middles, 4_300) - _at(middles, 3_000)) <= 8  # it stands; only its tail wags
    second = _at(middles, 6_900) - _at(middles, 4_500)
    assert second > 0.15 * SIZE[0]


def test_running_takes_the_subject_further_than_strolling_in_the_same_time():
    stroll = _told(_renderer(), [(500, 3_000, "stroll")], duration=4_000)
    run = _told(_renderer(), [(500, 3_000, "run")], duration=4_000)
    strolled = _at(stroll, 3_900) - _at(stroll, 0)
    ran = _at(run, 3_900) - _at(run, 0)
    assert strolled > 0.1 * SIZE[0]
    assert ran > 1.8 * strolled


def test_a_runner_takes_quicker_steps_than_a_stroller():
    def steps(pace: str) -> float:
        renderer = _renderer()
        _told(renderer, [(500, 3_000, pace)], duration=4_000)
        (_start, _before, walk), = renderer._stage_walks
        return len(walk.steps[0]) / walk.moving_seconds

    assert steps("run") > 1.3 * steps("stroll")


def test_a_subject_looking_left_travels_to_the_left():
    middles = _told(_renderer(facing="left"), [(500, 3_000, "walk")], duration=4_000, facing="left")
    assert _at(middles, 3_900) < _at(middles, 0) - 0.15 * SIZE[0]


def test_spoken_travel_keeps_the_subject_inside_the_safe_area():
    for pace in ("stroll", "run"):
        middles = _told(_renderer(), [(0, 6_800, pace)])
        assert min(left for left, _right in middles) >= _SAFE * SIZE[0] - 1
        assert max(right for _left, right in middles) <= (1 - _SAFE) * SIZE[0] + 1


def test_a_subject_without_cut_legs_still_travels_while_the_verb_is_spoken():
    middles = _told(_renderer(family=None), [(1_000, 3_000, "walk")], duration=4_000)
    assert abs(_at(middles, 900) - _at(middles, 0)) <= 2
    assert _at(middles, 3_900) - _at(middles, 0) > 0.15 * SIZE[0]


def _assets(family: str | None) -> LayerAssets:
    sketch = animal()
    renderer = _renderer(family)
    return LayerAssets(
        "con chó", SubjectArt(sketch.image, paper=PAPER), tuple(sketch.parts), {}, family,
        "right", "travel", "none", "garden", renderer,
    )


def test_a_scene_set_standing_becomes_a_way_across_when_its_words_say_walk():
    words = [SceneWords(
        1, "Chú Na đi bộ nhẹ nhàng. Chú Na đứng yên nhìn quanh.",
        proposed=Proposal(action="stay"), directed=True,
    )]
    beats = (
        Beat("Chú Na đi bộ nhẹ nhàng.", 300, 2_600),
        Beat("Chú Na đứng yên nhìn quanh.", 2_800, 5_000),
    )
    setting = setting_of(_assets("legs"), words, 1, SIZE, beats, 5_400)
    assert setting.stage.action == "cross"
    assert setting.travel == ((300, 2_600, "stroll"),)


def test_a_scene_whose_words_only_stand_stays_as_it_was_set():
    words = [SceneWords(
        1, "Chú Na đứng yên nhìn quanh.", proposed=Proposal(action="stay"), directed=True,
    )]
    beats = (Beat("Chú Na đứng yên nhìn quanh.", 300, 2_600),)
    setting = setting_of(_assets("legs"), words, 1, SIZE, beats, 3_000)
    assert setting.stage.action == "stay" and setting.travel == ()


def test_a_subject_that_cannot_travel_is_not_sent_across():
    words = [SceneWords(
        1, "Ngôi nhà chạy thật nhanh.", proposed=Proposal(action="stay"), directed=True,
    )]
    beats = (Beat("Ngôi nhà chạy thật nhanh.", 300, 2_600),)
    setting = setting_of(_assets("static"), words, 1, SIZE, beats, 3_000)
    assert setting.stage.action == "stay" and setting.travel == ()


def test_going_to_a_thing_while_told_is_a_real_way_even_when_a_part_is_taught_afterwards():
    from PIL import Image

    from sketch2life.domain.layer_scene import Event
    from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures

    renderer = _renderer()
    flower = Image.new("RGBA", (80, 120), (240, 200, 30, 255))
    pictures = ScenePictures(
        Image.new("RGB", SIZE, (150, 200, 110)), (PaintedProp("flower", "right", "medium", flower),)
    )
    setting = replace(
        setting_for(
            Stage("meadow", action="go_to", goal="flower"), 4, SIZE, key="dog", facing="right",
            painted=pictures,
        ),
        travel=((200, 2_200, "walk"),),
    )
    taught = Event("part", 4_400, 6_200, "đuôi", boxes=((0.0, 0.2, 0.2, 0.6),))
    scene, count = renderer._ready(LayerScene(6_600, "travel", "none", (taught,)), setting)
    middles = []
    for frame in range(count):
        layer, x, _y, _corner = renderer._pose(scene, frame * 1000 / FPS, 1.0)
        left, _top, right, _bottom = layer.getbbox()
        middles.append((x + left, x + right))

    gone = _at(middles, 2_400) - _at(middles, 0)
    assert gone > 0.2 * SIZE[0]  # it comes from the far side while the going is spoken
    assert abs(_at(middles, 6_000) - _at(middles, 2_600)) <= 8  # and stands while its tail is shown
    thing = next(item for item in setting.things if item.name == "flower")
    assert middles[-1][1] <= thing.corner[0]  # beside the flower, not over it


def _rolls(start: float, spans, facing: str) -> list[float]:
    """Where the middle of wheels is, frame by frame, in a crossing begun where they stood."""
    renderer = _renderer("wheels", facing=facing)
    setting = replace(
        setting_for(Stage("farm", action="cross"), 3, SIZE, key="bike", facing=facing),
        travel=tuple(spans),
    )
    scene, count = renderer._ready(
        LayerScene(5_000, "travel", "none", ()), setting,
        start_at=(start, setting.backdrop.ground_y),
    )
    middles = []
    for frame in range(count):
        layer, x, _y, _corner = renderer._pose(scene, frame * 1000 / FPS, 1.0)
        left, _top, right, _bottom = layer.getbbox()
        middles.append(x + (left + right) / 2)
    return middles


def test_wheels_that_stood_in_the_picture_roll_on_and_never_backwards():
    # They stand further on than the short way the words tell would end: they still go on ahead.
    for facing, start, ahead in (("left", 0.55, -1), ("right", 0.45, 1)):
        middles = _rolls(start, [(2_400, 4_200, "stroll")], facing)
        steps = [(b - a) * ahead for a, b in zip(middles, middles[1:], strict=False)]
        assert min(steps) >= -1, facing  # never a step back
        assert (middles[-1] - middles[0]) * ahead > 0.06 * SIZE[0], facing  # a real roll onward
