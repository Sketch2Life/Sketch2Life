"""A ground fowl never leaves the ground: whatever the words tell it to do where it stands
(flap its wings, call, peck, strike, look up), its feet stay on the ground line in every
frame and its wings beat in place."""

from __future__ import annotations

from dataclasses import replace

import pytest
from test_layer_two_legged_bird import SIZE, _renderer

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

SCENE_MS = 4_000


@pytest.mark.parametrize("told", ["flap", "call", "peck", "strike", "look_up"])
@pytest.mark.parametrize("facing", ["right", "left"])
def test_a_ground_fowl_keeps_its_feet_on_the_ground_line(told: str, facing: str) -> None:
    renderer = _renderer("toes", facing, family="legs")
    assert renderer._walking_bird and not renderer._bird
    setting = replace(
        setting_for(Stage("farm", action="stay"), 1, SIZE, key="ground-fowl", facing=facing),
        gestures=((500, 3_500, told),),
    )
    scene, frame_count = renderer._ready(LayerScene(SCENE_MS, "travel", "none", ()), setting)
    soles = set()
    looks = set()
    for frame in range(frame_count):
        layer, _x, y, _corner = renderer._pose(scene, frame * 1_000 / 24, 1)
        box = layer.getchannel("A").getbbox()
        assert box is not None
        soles.add(y + box[3])
        looks.add(hash(layer.tobytes()))
    assert len(looks) > 1  # it does move: the wings beat, the head goes down or up
    assert max(soles) - min(soles) <= 1, sorted(soles)
