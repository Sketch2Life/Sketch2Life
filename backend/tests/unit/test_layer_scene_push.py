import copy
from dataclasses import replace

import pytest
from PIL import Image, ImageDraw
from test_layer_boat_on_water import plate
from test_layer_renderer import _scene

from sketch2life.application.video_pipeline.ports import SceneRenderJob
from sketch2life.application.video_pipeline.video_plan import ScenePlan
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.scene.engine import LayerAssets, LayersSceneRenderer
from sketch2life.infrastructure.story_video.layers.core.painted import ScenePictures
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for


def prepare(monkeypatch, family, pictures, frames=120, *, plant=False):
    art = Image.new("RGBA", (100, 100))
    ImageDraw.Draw(art).rectangle((20, 20, 80, 95), fill="blue")
    subject = SubjectArt(art)
    renderer = LayerRenderer(
        subject, size=(320, 180), fps=24, family=family, facing="right", plant=plant,
    )
    assets = LayerAssets("subject", subject, (), {}, family, "right", "sway", "none",
                         "water", renderer)
    jobs = [SceneRenderJob(ScenePlan(i, str(i), 0, frames, 0, i, "", "", "", (), (), (), ()),
                           b"", scene_count=2, layers=assets) for i in (1, 2)]
    settings = [setting_for(Stage("water", action="stay"), i, (320, 180), key="boat",
                            painted=ScenePictures(pictures[i - 1])) for i in (1, 2)]
    engine = LayersSceneRenderer()

    def staged(job):
        instance = copy.copy(renderer)
        instance._pushes = job.layers.pushes
        return (instance, _scene(duration=frames * 1000 // 24, motion="sway"),
                settings[job.scene.index - 1])

    monkeypatch.setattr(engine, "_staged", staged)
    return engine, jobs


def test_boat_crosses_and_keel_remains_in_water(monkeypatch):
    engine, jobs = prepare(monkeypatch, "boat", [plate(), plate()])
    prepared = engine._prepare_crossings(jobs)
    assert [job.layers.crossings for job in prepared] == [(False, True), (True, False)]
    for job in prepared:
        renderer, scene, setting = engine._staged(job)
        list(renderer.frames(scene, setting, enter=job.layers.crossings[0],
                             leave=job.layers.crossings[1]))
        assert all(70 <= box[3] < 126 for box in renderer.report.subject_boxes)


def test_push_is_paired_and_matches_at_cut(monkeypatch):
    old = Image.new("RGB", (320, 180), (30, 150, 70))
    new = Image.new("RGB", (320, 180), (190, 90, 100))
    engine, jobs = prepare(monkeypatch, "static", [old, new])
    prepared = engine._prepare_crossings(jobs)
    assert prepared[0].layers.pushes[1] and prepared[1].layers.pushes[0]
    frames = []
    for job in prepared:
        renderer, scene, setting = engine._staged(job)
        renderer.hide_text = True
        frames.append(list(renderer.frames(scene, setting)))
    before = frames[0][-1].crop((0, 0, 320, 20)).tobytes()
    after = frames[1][0].crop((0, 0, 320, 20)).tobytes()
    assert before == after
    assert [len(f) for f in frames] == [120, 120]


def test_short_scene_skips_transition(monkeypatch):
    engine, jobs = prepare(monkeypatch, "static", [plate(), plate()], frames=12)
    prepared = engine._prepare_crossings(jobs)
    assert all(job.layers.crossings == (False, False) and job.layers.pushes == (None, None)
               for job in prepared)
    assert [job.scene.target_frames for job in prepared] == [12, 12]


def test_plant_dissolve_shares_one_full_width_backdrop_at_the_cut(monkeypatch):
    old = Image.new("RGB", (320, 180), (30, 150, 70))
    new = Image.new("RGB", (320, 180), (190, 90, 100))
    engine, jobs = prepare(monkeypatch, "static", [old, new], plant=True)
    left, right = engine._prepare_crossings(jobs)
    assert left.layers.pushes[1] and right.layers.pushes[0]

    exiting, scene, setting = engine._staged(left)
    scene, _ = exiting._ready(scene, setting)
    before = exiting._frame(scene, exiting._last_ms(scene), 1.0)
    entering, scene, setting = engine._staged(right)
    scene, _ = entering._ready(scene, setting)
    after = entering._frame(scene, 0, 1.0)

    assert before.crop((0, 0, 320, 20)).getcolors() == [(6400, (110, 120, 85))]
    assert after.crop((0, 0, 320, 20)).tobytes() == before.crop((0, 0, 320, 20)).tobytes()


@pytest.mark.parametrize("view", ["wide", "medium"])
def test_painted_viewports_crop_the_paper_margin(view):
    size = (320, 180)
    painted = Image.new("RGB", size, "green")
    margin = ImageDraw.Draw(painted)
    margin.rectangle((0, 0, 3, 179), fill="ivory")
    margin.rectangle((316, 0, 319, 179), fill="ivory")
    stage = Stage("garden", view=view, action="stay")

    def backdrop(index, plant):
        return setting_for(
            stage, index, size, key="drawing", painted=ScenePictures(painted), plant=plant,
        ).behind(0, 0)

    for index, x in ((3, 0), (1, 319)):
        assert backdrop(index, True).getpixel((x, 90)) == (0, 128, 0)
        assert backdrop(index, False).getpixel((x, 90)) == (0, 128, 0)


def test_boat_without_water_uses_push(monkeypatch):
    dry = Image.new("RGB", (320, 180), (200, 170, 130))
    engine, jobs = prepare(monkeypatch, "boat", [plate(), dry])
    prepared = engine._prepare_crossings(jobs)
    assert all(job.layers.crossings == (False, False) for job in prepared)
    assert prepared[0].layers.pushes[1] and prepared[1].layers.pushes[0]


def test_push_assets_are_picklable_and_labels_stay_fixed(monkeypatch):
    import pickle

    engine, jobs = prepare(monkeypatch, "static", [plate(), plate()])
    prepared = engine._prepare_crossings(jobs)
    job = pickle.loads(pickle.dumps(prepared[0]))
    boxes = []
    for pushes in (job.layers.pushes, (None, None)):
        renderer, scene, setting = engine._staged(job)
        renderer._pushes = pushes
        renderer.record_text_regions = True
        scene = replace(scene, invitation=(0, scene.duration_ms))
        scene, count = renderer._ready(scene, setting)
        renderer._frame(scene, (count - 1) * 1000 / renderer.fps, 1.0)
        boxes.append([region.box for region in renderer.report.text_mask_regions])
    assert boxes[0] and boxes[0] == boxes[1]


def test_traveller_leaves_by_one_edge_and_enters_by_the_other(monkeypatch):
    dry = Image.new("RGB", (320, 180), (200, 170, 130))
    engine, jobs = prepare(monkeypatch, "boat", [plate(), dry])
    prepared = engine._prepare_crossings(jobs)
    assert prepared[0].layers.pushes[1].direction == prepared[1].layers.pushes[0].direction == 1
    frames, boxes = [], []
    for job in prepared:
        renderer, scene, setting = engine._staged(job)
        renderer.hide_text = True
        frames.append(list(renderer.frames(scene, setting)))
        boxes.append(renderer.report.subject_boxes)
    leaving, entering = boxes[0][-24:], boxes[1][:24]
    # Whole in the picture, then out by the right edge and never back.
    assert boxes[0][-30][0] >= 0 and boxes[0][-30][2] <= 320
    assert all(a[0] <= b[0] + 4 for a, b in zip(leaving, leaving[1:], strict=False))  # it rocks
    assert leaving[-1][0] >= 320
    # In from the left edge, the same way, to where the new scene begins.
    assert entering[0][2] <= 0
    assert all(a[0] <= b[0] + 4 for a, b in zip(entering, entering[1:], strict=False))  # it rocks
    assert boxes[1][30][0] >= 0 and boxes[1][30][2] <= 320
    # The place changes only while the traveller is out of the picture.
    changing = [index for index in range(1, 120)
                if frames[1][index].crop((0, 0, 320, 20)).tobytes()
                != frames[1][index - 1].crop((0, 0, 320, 20)).tobytes()]
    assert changing and all(boxes[1][index][2] <= 0 for index in changing)
    assert (frames[0][-1].crop((0, 0, 320, 20)).tobytes()
            == frames[1][0].crop((0, 0, 320, 20)).tobytes())
