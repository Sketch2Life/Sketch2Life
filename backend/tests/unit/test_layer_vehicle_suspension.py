from motion_drawings import car_drawing
from test_video_layers_engine import Reader, job

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation


def _car(size=(1280, 720)):
    return LayersScenePreparation(reader=Reader("none"), size=size).prepare(
        job(label="car", drawing=car_drawing())
    ).layers.renderer


def test_car_body_rides_on_its_springs_while_the_wheels_stay_where_they_are():
    rig = _car()._rig
    level = rig.rolling(0).getchannel("A").getbbox()
    lifted = rig.rolling(0, lift=4).getchannel("A").getbbox()
    assert level[3] - 2 <= lifted[3] <= level[3]  # the tyres did not leave the road
    assert lifted[1] == level[1] - 4  # the roof went up with the body


def test_driving_car_keeps_its_tyres_on_the_road_and_its_body_bounces_gently():
    renderer = _car()
    scene = renderer._stage(LayerScene(3500, "travel", "none", ()), None)
    roofs, tyres = set(), set()
    for ms in range(600, 2600, 125):
        layer, _, y, _ = renderer._pose(scene, ms, 1)
        box = layer.getchannel("A").getbbox()
        roofs.add(y + box[1])
        tyres.add(y + box[3])
    assert len(tyres) == 1
    assert 2 <= max(roofs) - min(roofs) <= 9


def test_car_squats_when_pulling_away_and_dips_its_nose_when_braking():
    renderer = _car()
    scene = renderer._stage(LayerScene(3500, "travel", "none", ()), None)
    direction = -1 if renderer._facing == "left" else 1
    renderer._pose(scene, 300, 1)
    pulling = direction * renderer._sprung[1]
    renderer._pose(scene, 3000, 1)
    braking = direction * renderer._sprung[1]
    assert pulling > .01  # nose up, tail squatting
    assert braking < -.01  # nose down


def test_car_cruising_at_a_steady_speed_only_rocks_a_little():
    renderer = _car()
    scene = renderer._stage(LayerScene(6000, "travel", "none", ()), None)
    renderer._pose(scene, 4500, 1)
    assert abs(renderer._sprung[1]) <= .0085
