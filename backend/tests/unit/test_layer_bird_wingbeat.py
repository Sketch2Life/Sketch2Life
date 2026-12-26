import math

from motion_drawings import bird_drawing
from test_layer_bird_motion import BirdCutter
from test_video_layers_engine import Reader, job

from sketch2life.infrastructure.story_video.layers.core.bend import wing_beat
from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation


def _bird():
    drawing = bird_drawing()
    return LayersScenePreparation(
        reader=Reader("wings"), cutter=BirdCutter(drawing), size=(640, 360),
    ).prepare(job(label="bird", drawing=drawing)).layers.renderer


def test_wing_rises_slowly_and_beats_down_quickly():
    opened = [wing_beat(step / 40) for step in range(41)]
    assert opened[0] == opened[-1] == 0.0
    top = opened.index(max(opened))
    assert max(opened) > .99
    assert top >= 23  # the upstroke takes more than half of the beat
    assert all(b >= a for a, b in zip(opened[:top], opened[1:top + 1], strict=False))
    assert all(b <= a for a, b in zip(opened[top:], opened[top + 1:], strict=False))


def test_wing_tip_follows_its_shoulder_instead_of_turning_as_a_plank():
    rig = _bird()._rig
    wing = next(piece for piece in rig.pieces if piece.kind == "wing")
    bent = []
    rig.waving(.2, 1, bent=bent)
    source = next(pose for piece, pose in bent if piece.kind == "wing")
    px, py = wing.pivot
    side = -1 if px > wing.origin[0] + wing.image.width / 2 else 1

    def turned(share):
        x, y = px + side * share * wing.length, py
        sx, sy = source(x, y)
        return abs(math.atan2(sy - py, sx - px) - math.atan2(y - py, x - px))

    assert turned(.9) < turned(.3) - .05  # rising: the tip is still behind the shoulder


def test_flying_bird_holds_its_feet_tucked_instead_of_pedalling():
    rig = _bird()._rig
    rest = rig.waving(0, 0).getchannel("A").getbbox()[3]
    soles = [rig.waving(seconds, 1).getchannel("A").getbbox()[3] for seconds in (.1, .3, .45, .6)]
    assert max(soles) <= rest - 4  # drawn up towards the belly
    assert max(soles) - min(soles) <= 3  # and held there, only a slight dangle


def test_flying_bird_lifts_its_beak_while_it_climbs():
    renderer = _bird()
    renderer._facing = "left"
    unit = 1.0
    _, early, tilt = renderer._gesture("float", .30, unit, 1.0)
    _, later, _ = renderer._gesture("float", .34, unit, 1.0)
    assert later < early  # climbing
    assert tilt < 0  # a left-facing drawing turns clockwise: beak up


def test_flying_body_rises_on_the_downstroke():
    renderer = _bird()

    def glide(seconds):
        return -34 * (1 - math.cos(2 * math.pi * seconds / 1.55))

    up = renderer._gesture("float", .42, 1.0, 1.0)[1] - glide(.42)  # wing at its highest
    down = renderer._gesture("float", .69, 1.0, 1.0)[1] - glide(.69)  # end of the downstroke
    assert down < up - 3
