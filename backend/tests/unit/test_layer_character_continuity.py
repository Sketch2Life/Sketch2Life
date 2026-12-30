"""Measure the drawn body independently of wing projection and rotation padding."""

from dataclasses import replace
from io import BytesIO

import pytest
from PIL import Image, ImageChops, ImageDraw

from sketch2life.application.video_pipeline.age_profile import FPS
from sketch2life.application.video_pipeline.ports import SceneRenderJob
from sketch2life.application.video_pipeline.video_plan import ScenePlan
from sketch2life.domain.layer_scene import Beat
from sketch2life.domain.layer_stage import Proposal, SceneWords
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    LayersSceneRenderer,
)

pytestmark = pytest.mark.usefixtures("without_opening", "in_a_still_world")

def _jobs(actions, size):
    drawing = Image.new("RGB", (220, 140), "white")
    draw = ImageDraw.Draw(drawing)
    for left in (10, 109):
        draw.ellipse((left, 10, left + 100, 129), "purple")
    draw.rectangle((104, 22, 115, 117), "blue")
    png = BytesIO()
    drawing.save(png, "PNG")
    assets, _ = LayersScenePreparation(size=size, reader=object())._made(
        png.getvalue(), "synthetic", (1, 1, 19, 19), "butterfly",
    )
    words = tuple(
        SceneWords(
            i, {"land_on": "Đậu lên bông hoa.", "leave": "Chiều xuống."}.get(action, ""),
            proposed=Proposal(place="garden", light="evening" if action == "leave" else "day",
                              action="stay" if action == "land_on" else action),
            directed=True,
        )
        for i, action in enumerate(actions, 1)
    )
    jobs = []
    for i, action in enumerate(actions, 1):
        props, beats = (), ()
        if action == "cross":
            beats = (Beat("Bay qua vườn.", 400, 2300),)
        if action == "go_to":
            props = (PaintedProp("flower_bush", "right", "medium",
                                 Image.new("RGBA", (130, 100), "green")),)
            beats = (Beat("Bay tới khóm hoa.", 1250, 2850),)
        if action == "land_on":
            props = (PaintedProp("flower", "right", "medium", Image.new("RGBA", (60, 90), "red")),)
            beats = (Beat("Hãy cùng vỗ cánh nhé!", 1500, 3500),)
        sky = "wheat" if action == "leave" else "white"
        pictures = ScenePictures(Image.new("RGB", size, sky), props)
        jobs.append(SceneRenderJob(
            ScenePlan(i, str(i), (i - 1) * 4 * FPS, 4 * FPS, 0, i, "", "", "", (), (), (), ()),
            b"", scene_count=len(words), words=words, beats=beats,
            layers=replace(assets, pictured=pictures),
        ))
    return LayersSceneRenderer()._prepare_crossings(jobs)


def _body(frame):
    red, green, blue = frame.convert("RGB").split()
    return ImageChops.subtract(blue, ImageChops.lighter(red, green)).point(
        lambda v: 255 if v > 135 else 0
    ).getbbox()


@pytest.fixture(scope="module", params=[
    (("enter", "cross", "go_to", "land_on", "leave"), (480, 270)),
    (("cross", "go_to", "land_on", "stay", "stay", "leave"), (384, 216)),
])
def sequence(request):
    actions, size = request.param
    engine = LayersSceneRenderer()
    scenes = []
    for action, job in zip(actions, _jobs(actions, size), strict=True):
        setting = engine._staged(job)[2]
        assert setting.stage.action == action
        renderer, frames = engine.frames_of(job)
        samples = [(_body(frame), renderer._wing_fold, hash(frame.tobytes())) for frame in frames]
        assert renderer.report.zoom == 1
        scenes.append((setting, samples))
    return scenes


def test_body_position_and_scale_at_every_cut(sequence):
    previous = height = None
    for index, (setting, samples) in enumerate(sequence):
        # A change of place can send the traveller off one edge and in by the other.
        # Every cut in these stories stays in one place, including the change of light.
        if index:
            assert previous is not None and previous == samples[0][0]
        previous = samples[-1][0]
        # Ignore the translucent reveal and allow depth only during entry or departure.
        start = 0 if index else FPS
        end = 2 * FPS if setting.stage.action == "leave" else len(samples)
        for body, _, _ in samples[start:end]:
            assert body
            height = height or body[3] - body[1]
            assert abs(body[3] - body[1] - height) <= 2  # rotation and pixel rounding


def test_no_visible_freeze_across_scene_boundaries(sequence):
    last, run = None, 0
    for _, samples in sequence:
        for body, _, pixels in samples:
            run = (run + 1 if last == pixels else 1) if body else 0
            assert run <= .3 * FPS
            last = pixels


def test_descent_flap_invitation_and_rest(sequence):
    setting, landing = next(pair for pair in sequence if pair[0].stage.action == "land_on")
    flower = next(t for t in setting.things if t.name == "flower")
    bottom = [body[3] for body, _, _ in landing]
    assert bottom == sorted(bottom) and bottom[-1] > bottom[0]
    assert all(body == landing[-1][0] for body, _, _ in landing[FPS:])
    left, _, right, _ = landing[-1][0]
    assert abs((left + right) / 2 - flower.corner[0] - flower.picture.width / 2) <= 2
    assert flower.corner[1] < bottom[-1] < flower.corner[1] + flower.picture.height
    invited = [fold for _, fold, _ in landing[round(1.5 * FPS):round(3.5 * FPS)]]
    assert invited[::FPS // 2] == pytest.approx([0, 1, 0, 1])
    _, leaving = sequence[-1]
    assert leaving[0][2] == sequence[-2][1][-1][2]  # same midpoint of the dissolve
    assert all(body == landing[-1][0] and fold <= .55 for body, fold, _ in leaving[:2 * FPS])
    assert leaving[-1][2] != leaving[-2][2]
