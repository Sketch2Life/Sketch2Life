from PIL import Image

from sketch2life.domain.layer_stage import Proposal, SceneWords, Stage, plan_stages
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp
from sketch2life.infrastructure.story_video.layers.core.setting import _standing


def test_props_start_opposite_subject_even_if_director_chooses_left():
    prop = PaintedProp("ball", "left", "small", Image.new("RGBA", (20, 20), "red"))
    stage = Stage("meadow", goal="ball")
    for mirrored in (False, True):
        placed, goal = _standing([prop], stage, (1000, 500), 0.8, mirrored)
        centre = (placed[0].corner[0] + placed[0].picture.width / 2) / 1000
        subject = 0.55 if mirrored else 0.45
        assert abs(centre - subject) >= 0.2
        assert (centre < subject) == mirrored
        assert goal is not None


def test_bob_and_wag_proposals_survive_stage_planning():
    for action in ("bob", "wag"):
        words = SceneWords(1, "", proposed=Proposal(action=action))
        assert plan_stages([words], base_place="meadow", family="legs", subject="dog")[0].action == action
