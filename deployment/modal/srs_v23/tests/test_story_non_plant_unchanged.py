"""Animals, people and objects keep the story they had before plants got an observation story.

The fixture was captured from the code before the plant changes. It is not regenerated to make a
plant change pass: a difference here means a subject that is not a plant was changed.
"""

import hashlib
import json
import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
if str(MODAL) not in sys.path:
    sys.path.insert(0, str(MODAL))

from story_writer.observation import observes
from story_writer.pipeline import safety_fallback
from story_writer.plan import _make_plot_plan
from test_story_review_adapter import _data

_GOLDEN = json.loads((Path(__file__).parent / "fixtures" / "story_non_plant_golden.json").read_text("utf-8"))


def _request(subject):
    return _data(confirmed_subject=subject, visible_features=[], adult_confirmed_idea="", drawing_sha256="3" * 64)


@pytest.mark.parametrize("subject", sorted(_GOLDEN))
def test_a_subject_that_is_not_a_plant_keeps_its_story_byte_for_byte(subject):
    wanted = _GOLDEN[subject]
    assert not observes(_make_plot_plan(_request(subject), (), name_syllables=3))

    story, block = safety_fallback(_request(subject))

    scenes = block["scenes"]
    assert story["title"] == wanted["title"]
    assert block.get("character_name") == wanted["character_name"]
    assert [scene["narration"] for scene in story["scenes"]] == wanted["narrations"]
    assert [scene.get("stage") for scene in scenes] == wanted["stage"]
    assert [scene.get("part") for scene in scenes] == wanted["parts"]
    assert [scene.get("fact_id") for scene in scenes] == wanted["fact_ids"]
    assert [(scene.get("direction") or {}).get("props") for scene in scenes] == wanted["props"]
    whole = json.dumps({"story": story, "block": block}, ensure_ascii=False, sort_keys=True)
    assert hashlib.sha256(whole.encode("utf-8")).hexdigest() == wanted["sha256"]


def test_the_fixture_covers_animals_people_and_objects():
    assert {"con chó", "con chim", "con cá", "bé gái", "ô tô", "chiếc thuyền", "ngôi nhà", "cây cầu"} <= set(_GOLDEN)
