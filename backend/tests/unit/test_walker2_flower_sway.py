"""The goal flower sways in the walker2 success scene, which the approved sentence says."""

from __future__ import annotations

import pytest
from PIL import Image
from test_video_layers_engine import Reader, job

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.domain.layer_stage import Proposal, SceneWords
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.core.things import prop_picture
from sketch2life.infrastructure.story_video.layers.scene import renderer as rendering
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    setting_of,
)

SIZE = (1280, 720)


@pytest.mark.parametrize("action", ["wave", "stay"])
def test_the_walker2_success_flower_sways(action, monkeypatch) -> None:
    from dataclasses import replace

    preparation = LayersScenePreparation(reader=Reader("person"), cutter=None)
    prepared = preparation.prepare(job(label="bé gái"))
    assert prepared.layers.family == "person"
    flower = PaintedProp("flower", "right", "medium", prop_picture("flower", 240))
    assets = replace(prepared.layers, pictured=ScenePictures(
        Image.new("RGB", SIZE, (150, 200, 110)), (flower,),
    ))
    said = "Khóm hoa khẽ đung đưa bên cạnh."
    words = (SceneWords(1, said, proposed=Proposal(action=action), directed=True),)
    setting = setting_of(assets, words, 1, SIZE)
    assert setting.stage.action == action
    thing = next(item for item in setting.things if item.name == "flower")
    renderer = assets.renderer
    scene, _ = renderer._ready(LayerScene(3000, "rest", "none", ()), setting)
    angles: list[float] = []
    sway = rendering.swayed

    # The flower leans inside a widened copy of its picture, so the turn is read where it is asked.
    def record(picture, angle, most):
        if picture is thing.picture:
            angles.append(angle)
        return sway(picture, angle, most)

    monkeypatch.setattr(rendering, "swayed", record)
    renderer._frame(scene, 550, 1)
    renderer._frame(scene, 1650, 1)

    assert angles == pytest.approx([4.0, -4.0])
