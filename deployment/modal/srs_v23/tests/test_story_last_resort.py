"""The adult-confirmed label is the only input to the last-resort template."""

import json
import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
if str(MODAL) not in sys.path:
    sys.path.insert(0, str(MODAL))

from learning_story import LearningStoryError
from story_writer.pipeline import safety_fallback
from story_writer.safety import check_story_with_fallback


def request(subject):
    return {"confirmed_subject": subject, "label": "untrusted", "visible_features": [],
            "adult_confirmed_idea": "t\u00ean l\u00e0 Na.", "child_age_months": 60}


def test_robot_uses_confirmed_subject_and_static_template():
    story, block = safety_fallback(request("robot"))
    text = " ".join(scene["narration"] for scene in story["scenes"])
    assert "Robot Na " in text
    assert "untrusted" not in text
    assert all(scene["stage"]["move"] in {"stay", "bob"} for scene in block["scenes"])


@pytest.mark.parametrize("subject", [
    "mot hai ba bon", "robot123", "robot!", "<robot>", "robot\nna",
    "\u0111\u00e1nh gi\u1ebft", "1234567890",
])
def test_invalid_last_resort_is_refused(subject):
    with pytest.raises(LearningStoryError):
        safety_fallback(request(subject))


@pytest.mark.parametrize("verdict", ["UNSAFE", "UNKNOWN"])
def test_classifier_refusal_remains_closed(verdict):
    def refuse(_system, _prompt, schema, _limit):
        return json.dumps({"lines": ["C2" if verdict == "UNSAFE" else verdict]
                           * schema["properties"]["lines"]["minItems"]})

    def failed():
        raise LearningStoryError("LEARNING_UNSAFE")

    with pytest.raises(LearningStoryError, match="LEARNING_UNSAFE|LEARNING_SAFETY_UNKNOWN"):
        check_story_with_fallback(failed, lambda: safety_fallback(request("robot")), refuse)
