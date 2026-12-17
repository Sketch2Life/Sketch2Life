"""The drawing stays inside the picture: a margin on every side, in every frame of every scene."""

from __future__ import annotations

import pytest
from test_layer_renderer import _art, _scene
from test_video_layers_engine import WORDS, Cutter, Encoder, Reader, prepared, render_job

from sketch2life.domain.layer_stage import ACTIONS, Stage
from sketch2life.infrastructure.story_video.layers.scene.engine import LayersSceneRenderer
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

SIZE = (640, 360)
MARGIN = 0.05


def _outside(boxes, size) -> list[tuple[int, int, int, int]]:
    across, down = MARGIN * size[0], MARGIN * size[1]
    return [
        box for box in boxes
        if box[0] < across - 1 or box[1] < down - 1
        or box[2] > size[0] - across + 1 or box[3] > size[1] - down + 1
    ]


@pytest.mark.parametrize("index", [1, 2, 3])
def test_story_scene_shows_the_subject_inside_the_safe_area_from_first_frame_to_last(
    index: int,
) -> None:
    assets = prepared(Reader(), Cutter()).layers
    renderer = LayersSceneRenderer(encode=Encoder())

    renderer.render(render_job(assets, index=index, words=WORDS))
    boxes = renderer.last_report.subject_boxes

    assert renderer.last_report.outside_frame == 0
    assert _outside(boxes, (1280, 720)) == []


@pytest.mark.parametrize("facing", [None, "left"])
@pytest.mark.parametrize("action", ACTIONS)
def test_staged_movement_keeps_a_margin_to_every_edge(action: str, facing: str | None) -> None:
    things = ("hive",) if action in ("go_to", "land_on") else ()
    stage = Stage("meadow", action=action, things=things, goal=things[0] if things else None)
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    setting = setting_for(stage, 1, SIZE, key="drawing", facing=facing)

    list(renderer.frames(_scene(duration=5_000, motion="float"), setting))

    assert _outside(renderer.report.subject_boxes, SIZE) == []


@pytest.mark.parametrize("motion", ["travel", "float", "hop", "sway", "rest"])
def test_unstaged_movement_keeps_a_margin_to_the_sides(motion: str) -> None:
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)

    list(renderer.frames(_scene(duration=4_000, motion=motion)))
    boxes = renderer.report.subject_boxes

    least, most = MARGIN * SIZE[0] - 1, (1 - MARGIN) * SIZE[0] + 1
    assert all(box[0] >= least and box[2] <= most for box in boxes)
