from dataclasses import replace

from motion_drawings import girl_drawing
from test_video_layers_engine import Reader, job

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation

class FrontReader(Reader):
    def read(self, crop):
        return replace(super().read(crop), facing="front")


def test_front_facing_girl_keeps_hair_and_stick_limbs_and_walks():
    drawing = girl_drawing()
    assets = LayersScenePreparation(reader=FrontReader(), size=(640, 360)).prepare(
        job(label="girl", drawing=drawing)
    ).layers
    assert (assets.family, assets.facing, assets.motion) == ("person", "front", "travel")
    assert assets.renderer.report.rig == "ok"
    rig = assets.renderer._rig
    assert sorted(piece.kind for piece in rig.pieces) == ["arm", "arm", "leg", "leg"]
    art = assets.art.image
    width, height = art.size
    assert art.getchannel("A").crop((0, 0, width, height // 10)).getbbox()
    assert art.getchannel("A").crop((0, height // 3, width // 12, height * 2 // 3)).getbbox()
    right_hand = (width * 11 // 12, height // 3, width, height * 2 // 3)
    assert art.getchannel("A").crop(right_hand).getbbox()
    bent = []
    rig.person_motion(.22, 1, 1, bent=bent)
    assert len(bent) == 4
    scene = assets.renderer._stage(LayerScene(3500, "travel", "none", ()), None)
    start = assets.renderer._pose(scene, 0, 1)
    mid = assets.renderer._pose(scene, 320, 1)
    assert mid[3][0] != start[3][0]
    assert mid[0].size != start[0].size
