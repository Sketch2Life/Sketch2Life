from motion_drawings import car_drawing
from test_video_layers_engine import Reader, job

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation

def test_unknown_family_car_keeps_headlight_and_turns_the_drawn_wheels():
    drawing = car_drawing()
    layers = LayersScenePreparation(reader=Reader("none"), size=(640, 360)).prepare(
        job(label="car", drawing=drawing)
    ).layers
    assert layers.family == "wheels"
    assert layers.facing == "left"
    assert layers.place == "road"
    assert layers.renderer.report.rig == "ok"
    rig = layers.renderer._rig
    assert [piece.kind for piece in rig.pieces] == ["wheel", "wheel"]
    assert rig.rolling(42).tobytes() != rig.rolling(0).tobytes()
    art = layers.art.image
    assert .45 < art.height / art.width < .59
    yellow = [(x, y) for y in range(art.height) for x in range(art.width)
              if (p := art.getpixel((x, y)))[3] and p[0] > 190 and p[1] > 160 and p[2] < 90]
    assert len(yellow) > 500
    assert max(x for x, _ in yellow) < art.width * .2
    assert min(y for _, y in yellow) > art.height * .3
    below_chassis = (round(art.width * .43), art.height - 70, round(art.width * .59), art.height)
    assert art.getchannel("A").crop(below_chassis).getbbox() is None
    renderer = layers.renderer
    scene = renderer._stage(LayerScene(3500, "travel", "none", ()), None)
    assert renderer._pose(scene, 1500, 1)[3][0] < renderer._pose(scene, 0, 1)[3][0] - 25
