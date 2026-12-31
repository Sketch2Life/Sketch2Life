"""A story video is never drawn from the child's raw cut because the redraw is missing."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from motion_drawings import car_drawing
from PIL import Image, ImageDraw, ImageOps
from test_video_layers_engine import job, png

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.infrastructure.story_video import video_worker
from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation
from sketch2life.infrastructure.story_video.saved_pictures import SavedDrawingDesigner

SIZE = (640, 360)
CODE = "VIDEO_DRAWING_SHEET_UNAVAILABLE"


def test_the_layers_engine_without_a_designer_refuses_the_video() -> None:
    pipeline = video_worker.require_redraw(object(), "layers", None)

    with pytest.raises(VideoPipelineError) as failed:
        pipeline.run(object(), progress=None, cancelled=None)

    assert failed.value.code == CODE


def test_a_designer_or_another_engine_keeps_the_pipeline() -> None:
    pipeline = object()

    assert video_worker.require_redraw(pipeline, "layers", object()) is pipeline
    assert video_worker.require_redraw(pipeline, "cards", None) is pipeline


def shape() -> Image.Image:
    drawing = Image.new("RGB", (300, 200), "white")
    ImageDraw.Draw(drawing).polygon(
        [(70, 105), (135, 67), (172, 94), (227, 85), (220, 117), (107, 135)], fill="blue",
    )
    return drawing


class Sheets:
    """A designer that gives the cut back clean: a model the engine accepts."""

    def sheets(self, cut_png, *, kind, accept, skip=frozenset()):  # type: ignore[no-untyped-def]
        with Image.open(BytesIO(cut_png)) as opened:
            result = png(ImageOps.expand(opened, border=25, fill="white"))
        return {"model": result} if accept("model", result) else {}


class NoSide:
    """A designer whose redraw of a road vehicle never comes."""

    def design(self, cut_png, *, accept):  # type: ignore[no-untyped-def]
        return None


@pytest.mark.parametrize("label", ["airplane", "boat", "fish", "chicken", "train", "car"])
def test_a_subject_that_has_a_redraw_is_refused_without_a_designer(label: str) -> None:
    drawing = car_drawing() if label == "car" else shape()
    request = job(label, drawing)

    # A preparation that may show the cut (previews, the engine's own tests) still does.
    assert LayersScenePreparation(size=SIZE).prepare(request).layers.design is None
    with pytest.raises(VideoPipelineError, match=CODE):
        LayersScenePreparation(size=SIZE, require_redraw=True).prepare(request)


def test_a_designer_that_cannot_draw_the_subject_is_no_redraw() -> None:
    with pytest.raises(VideoPipelineError, match=CODE):  # sheets only: no road vehicle
        LayersScenePreparation(size=SIZE, designer=Sheets(), require_redraw=True).prepare(
            job("car", car_drawing()))
    with pytest.raises(VideoPipelineError, match=CODE):  # a road vehicle only: no sheets
        LayersScenePreparation(size=SIZE, designer=NoSide(), require_redraw=True).prepare(
            job("chicken", shape()))


def test_a_road_vehicle_whose_redraw_does_not_come_is_refused() -> None:
    request = job("car", car_drawing())

    shown = LayersScenePreparation(size=SIZE, designer=NoSide()).prepare(request).layers
    assert shown.design is None
    with pytest.raises(VideoPipelineError, match=CODE):
        LayersScenePreparation(size=SIZE, designer=NoSide(), require_redraw=True).prepare(request)


def test_saved_pictures_serve_the_required_redraw_offline(tmp_path: Path) -> None:
    request = job("chicken", shape())
    LayersScenePreparation(
        size=SIZE, designer=SavedDrawingDesigner(tmp_path, Sheets()),
    ).prepare(request)

    replayed = LayersScenePreparation(  # no painter: the saved model alone
        size=SIZE, designer=SavedDrawingDesigner(tmp_path), require_redraw=True,
    ).prepare(request).layers
    assert replayed.design is not None
    with pytest.raises(VideoPipelineError, match=CODE):  # nothing saved for this drawing
        LayersScenePreparation(
            size=SIZE, designer=SavedDrawingDesigner(tmp_path / "empty"), require_redraw=True,
        ).prepare(request)


def test_a_subject_with_no_redraw_is_made_as_before() -> None:
    tree = Image.new("RGB", (300, 300), "white")
    draw = ImageDraw.Draw(tree)
    draw.rectangle((135, 150, 165, 260), fill="#7a4a1e")
    draw.ellipse((80, 40, 220, 170), fill="#2e8b3d")

    made = LayersScenePreparation(size=SIZE, require_redraw=True).prepare(job("tree", tree))
    assert made.layers.design is None


def test_the_worker_builds_a_pipeline_that_requires_the_redraw() -> None:
    assert video_worker.build_modal_pipeline(
        "off", narration=object(), require_redraw=True,  # type: ignore[arg-type]
    )._preparation._require_redraw is True
    assert video_worker.build_modal_pipeline(
        "off", narration=object(),  # type: ignore[arg-type]
    )._preparation._require_redraw is False
