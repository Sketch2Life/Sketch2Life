from dataclasses import replace

from motion_drawings import girl_drawing
from test_video_layers_engine import Reader, job

from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation


class FrontReader(Reader):
    def read(self, crop):
        return replace(super().read(crop), facing="front")


def _rig():
    return LayersScenePreparation(reader=FrontReader(), size=(640, 360)).prepare(
        job(label="girl", drawing=girl_drawing())
    ).layers.renderer._rig


def _hand_rise(rig, seconds, step, wave):
    """How far each hand is above where it was drawn, the left arm first (pixels)."""

    bent = []
    rig.person_motion(seconds, step, wave, bent=bent)
    rises = []
    for piece, source in sorted(bent, key=lambda pair: pair[0].pivot[0]):
        if piece.kind == "leg":
            continue
        outward = -1 if piece.pivot[0] < rig.size[0] / 2 else 1
        x, y = piece.pivot[0] + outward * .8 * piece.length, piece.pivot[1]
        # Search the drawn hand's new height: the place whose source is the drawn hand.
        best = min(range(-40, 41), key=lambda dy: abs(source(x, y - dy)[1] - y))
        rises.append(best)
    return rises


def test_walking_arms_balance_each_other_instead_of_flapping_together():
    rig = _rig()
    for seconds in (.2125, .6375):  # each foot in turn at its highest
        left, right = _hand_rise(rig, seconds, 1, 0)
        assert left * right < 0
        assert min(abs(left), abs(right)) >= 2


def test_waving_raises_one_hand_and_shakes_it_while_the_other_arm_rests():
    rig = _rig()
    moments = [step / 20 for step in range(10)]
    hands = [_hand_rise(rig, seconds, 0, 1) for seconds in moments]
    raised = [right for _, right in hands]
    resting = [left for left, _ in hands]
    assert min(raised) >= 6  # held up the whole time
    assert max(raised) - min(raised) >= 4  # and shaken
    assert max(abs(rise) for rise in resting) <= 3
