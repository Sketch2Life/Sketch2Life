from dataclasses import replace
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw
from test_layer_legs import outlined
from test_layer_renderer import EARS, LEGS, _art, _scene
from test_layer_rig_cutting import SIZE as FISH_SIZE
from test_layer_rig_cutting import share

from sketch2life.domain.layer_scene import Event
from sketch2life.domain.layer_stage import SceneWords, Stage
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.painted import ScenePictures
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayerAssets,
    LayersSceneRenderer,
    _crossings_of,
)
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer


def test_crossings_require_a_different_setting_on_both_sides(monkeypatch):
    art = _art()
    renderer = LayerRenderer(art, size=(320, 180), fps=12, facing="right")
    renderer._rig = SimpleNamespace()
    assets = LayerAssets("dog", art, (), {}, "legs", "right", "travel", "none",
                         "garden", renderer)
    words = (SceneWords(1, ""), SceneWords(2, ""))
    setting = setting_for(Stage("garden"), 1, (320, 180), key="dog")
    job = SimpleNamespace(layers=assets, words=words, scene=SimpleNamespace(index=1),
                          scene_count=2)
    monkeypatch.setattr(
        "sketch2life.infrastructure.story_video.layers.scene.engine.plan_stages",
        lambda *args, **kwargs: (Stage("garden"), Stage("garden")),
    )
    assert _crossings_of(job, setting) == (False, False)
    monkeypatch.setattr(
        "sketch2life.infrastructure.story_video.layers.scene.engine.plan_stages",
        lambda *args, **kwargs: (Stage("garden"), Stage("road")),
    )
    assert _crossings_of(job, setting) == (False, False)
    assert _crossings_of(replace_job(job, 2), setting) == (False, False)


def replace_job(job, index):
    return SimpleNamespace(layers=job.layers, words=job.words,
                           scene=SimpleNamespace(index=index), scene_count=job.scene_count)


def test_mixed_scene_cuts_are_paired_even_with_things(monkeypatch):
    from sketch2life.application.video_pipeline.ports import SceneRenderJob
    from sketch2life.application.video_pipeline.video_plan import ScenePlan

    art, masks = outlined()
    renderer = LayerRenderer(SubjectArt(art), size=(320, 180), fps=24, facing="right",
                             family="legs", masks=masks)
    assets = LayerAssets("dog", SubjectArt(art), masks, {}, "legs", "right", "travel",
                         "none", "garden", renderer)
    jobs = [SceneRenderJob(ScenePlan(i, str(i), 0, frames, 0, i, "", "", "", (), (), (), ()),
                           b"", scene_count=4, layers=assets)
            for i, frames in enumerate((120, 120, 12, 120), 1)]
    stages = [Stage("garden", things=("tree",)), Stage("road", things=("flower",)),
              Stage("forest"), Stage("forest")]
    engine = LayersSceneRenderer()

    def staged(job):
        import copy
        setting = setting_for(stages[job.scene.index - 1], job.scene.index, (320, 180),
                              key="dog", facing="right")
        return copy.copy(renderer), _scene(duration=job.scene.target_frames * 1000 // 24), setting

    monkeypatch.setattr(engine, "_staged", staged)
    prepared = engine._prepare_crossings(jobs)
    choices = [job.layers.crossings for job in prepared]
    assert choices == [(False, True), (True, False), (False, False), (False, False)]
    assert all(choices[i][1] == choices[i + 1][0] for i in range(3))


def test_same_place_scenes_still_cross(monkeypatch):
    from sketch2life.application.video_pipeline.ports import SceneRenderJob
    from sketch2life.application.video_pipeline.video_plan import ScenePlan

    art, masks = outlined()
    renderer = LayerRenderer(SubjectArt(art), size=(320, 180), fps=24, facing="right",
                             family="legs", masks=masks)
    assets = LayerAssets("dog", SubjectArt(art), masks, {}, "legs", "right", "travel",
                         "none", "garden", renderer)
    jobs = [SceneRenderJob(ScenePlan(i, str(i), 0, 120, 0, i, "", "", "", (), (), (), ()),
                           b"", scene_count=3, layers=assets) for i in range(1, 4)]
    stages = [Stage("garden"), Stage("garden", things=("dry_branch",)), Stage("garden")]
    engine = LayersSceneRenderer()

    def staged(job):
        import copy
        stage = stages[job.scene.index - 1]
        drawable = replace(stage, things=("tree",)) if stage.things else stage
        setting = setting_for(drawable, job.scene.index, (320, 180),
                              key="dog", facing="right")
        setting.stage = stage
        if stage.things:
            setting.things = (replace(setting.things[0], name="dry_branch"),)
        return copy.copy(renderer), _scene(duration=job.scene.target_frames * 1000 // 24), setting

    monkeypatch.setattr(engine, "_staged", staged)
    choices = [job.layers.crossings for job in engine._prepare_crossings(jobs)]
    assert choices == [(False, True), (True, True), (True, False)]
    assert all(choices[i][1] == choices[i + 1][0] for i in range(2))


def test_outlined_legged_subject_stays_inside_during_crossings():
    image, masks = outlined()
    size = (320, 180)
    renderer = LayerRenderer(SubjectArt(image), size=size, fps=12, facing="right",
                             family="legs", masks=masks)
    setting = setting_for(Stage("garden"), 1, size, key="dog", facing="right")
    for enter, leave in ((False, True), (True, False)):
        list(renderer.frames(_scene(duration=5000, motion="travel"), setting,
                             enter=enter, leave=leave))
        assert renderer.report.rig == "ok"
        assert any(box[0] >= size[0] or box[2] <= 0 for box in renderer.report.subject_boxes)


@pytest.mark.parametrize("facing,direction", [("right", 1), ("left", -1)])
def test_cut_occurs_offscreen_with_grounded_continuous_crossings(facing, direction):
    size, fps = (320, 180), 12
    renderer = LayerRenderer(_art(), size=size, fps=fps, facing=facing)
    old_plate = Image.new("RGB", size, (20, 150, 80))
    new_plate = Image.new("RGB", size, (160, 90, 130))
    old = setting_for(Stage("garden", action="stay"), 1, size, key="dog", facing=facing,
                      painted=ScenePictures(old_plate))
    new = setting_for(Stage("road", action="stay"), 2, size, key="dog", facing=facing,
                      painted=ScenePictures(new_plate))
    old.backdrop = replace(old.backdrop, front=None)
    new.backdrop = replace(new.backdrop, front=None)
    scene = _scene(duration=5000, motion="travel")
    before = list(renderer.frames(scene, old, leave=True))
    old_boxes = renderer.report.subject_boxes
    after = list(renderer.frames(scene, new, enter=True))
    new_boxes = renderer.report.subject_boxes

    assert len(before) == len(after) == fps * 5
    assert before[-1].tobytes() != after[0].tobytes()
    assert before[-12].tobytes() != old_plate.tobytes()
    assert after[12].tobytes() != new_plate.tobytes()
    ending, opening = old_boxes[-1], new_boxes[0]
    if direction > 0:
        assert ending[0] >= size[0]
        assert opening[2] <= 0
    else:
        assert ending[2] <= 0
        assert opening[0] >= size[0]
    for boxes, setting in [(old_boxes, old), (new_boxes, new)]:
        assert all(abs(box[3] - setting.backdrop.ground_y * size[1]) <= 1 for box in boxes)
        assert all(-2 <= (b[0] - a[0]) * direction < size[0] / 5
                   for a, b in zip(boxes[:-1], boxes[1:], strict=True))
    assert old_boxes[0] == new_boxes[-1]
    assert ending[2] - ending[0] == opening[2] - opening[0]


def test_visual_facts_move_clear_of_crossings_and_keep_the_full_count_visible():
    size, fps = (320, 180), 12
    renderer = LayerRenderer(_art(), size=size, fps=fps, facing="right")
    setting = setting_for(Stage("garden", action="stay"), 2, size, key="dog")
    count = Event("count", 50, 450, "legs", boxes=LEGS, count=4, spoken_end_ms=450)
    label = Event("part", 4400, 4900, "head", boxes=EARS)
    scene = _scene(count, label, duration=5000)

    displays = {"legs": 0, "head": 0}
    for index, _frame in enumerate(renderer.frames(scene, setting, enter=True, leave=True)):
        report = renderer.report
        if index < 18 or index > 41:
            assert report.labels == sum(displays.values())
        elif report.labels > sum(displays.values()):
            if "head" in report.texts:
                displays["head"] += 1
            else:
                assert report.numbers_shown == [1, 2, 3, 4]
                displays["legs"] += 1

    assert displays == {"legs": fps, "head": fps}
    assert scene.events == (count, label)


def test_swimmer_beats_its_tail_and_crosses_at_swimming_depth():
    art = Image.new("RGBA", FISH_SIZE)
    draw = ImageDraw.Draw(art)
    body, tail = (40, 80, 300, 220), (270, 70, 390, 230)
    blue = (80, 150, 220, 255)
    draw.ellipse(body, fill=blue)
    draw.polygon(((270, 150), (390, 70), (390, 230)), fill=blue)
    parts = {"th\u00e2n": (share(body),), "\u0111u\u00f4i": (share(tail),)}
    size, fps = (320, 180), 24
    renderer = LayerRenderer(SubjectArt(art), size=size, fps=fps, family="swim",
                             parts=parts, facing="left")
    setting = setting_for(Stage("water", action="stay"), 2, size, key="fish", facing="left")

    list(renderer.frames(_scene(duration=5000, motion="float"), setting,
                         enter=True, leave=True))

    boxes = renderer.report.subject_boxes
    assert renderer.report.rig == "ok"
    assert boxes[0][0] >= size[0] and boxes[-1][2] <= 0
    assert all(box[3] < setting.backdrop.ground_y * size[1] for box in boxes[:36])
    assert len({box[2] - box[0] for box in boxes[:36]}) > 2


@pytest.mark.parametrize("first", [True, False])
def test_story_opening_and_ending_keep_their_original_frames(first):
    size, fps = (320, 180), 12
    renderer = LayerRenderer(_art(), size=size, fps=fps, facing="right")
    stage = Stage("garden", action="enter" if first else "cross")
    setting = setting_for(stage, 1 if first else 2, size, key="dog")
    scene = _scene(duration=7000, motion="travel", reveal=first)
    original = list(renderer.frames(scene, setting))
    crossing = list(renderer.frames(scene, setting, enter=not first, leave=first))
    unchanged = slice(0, fps) if first else slice(-fps // 2, None)

    assert [frame.tobytes() for frame in original[unchanged]] == [
        frame.tobytes() for frame in crossing[unchanged]
    ]
