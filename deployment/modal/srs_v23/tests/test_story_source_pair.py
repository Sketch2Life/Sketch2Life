"""Stage S5 (story-source storage addendum): the worker records where each scene's narration came
from, for every path that returns a learning block. Until stage S3 exists: MODEL or TEMPLATE."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

MODAL = Path(__file__).resolve().parents[1]
if str(MODAL) not in sys.path:
    sys.path.insert(0, str(MODAL))

from test_story_review_adapter import Model, _data  # noqa: E402

SPEC = importlib.util.spec_from_file_location(
    "sketch2life_modal_language_audio_app_source_pair", MODAL / "language_audio_app.py"
)
assert SPEC is not None and SPEC.loader is not None
story_worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(story_worker)


def _pair(block):
    return block["script_source"], block["scene_sources"]


def test_an_accepted_model_draft_is_marked_model():
    from story_writer.pipeline import generate_reviewed_story

    _, block = generate_reviewed_story(_data(), (), Model())

    assert _pair(block) == ("MODEL", ["MODEL"] * 5)


def test_the_template_after_a_refused_draft_is_marked_template():
    from story_writer.pipeline import generate_reviewed_story

    _, block = generate_reviewed_story(_data(), (), Model(review={"verdict": "fallback"}))

    assert _pair(block) == ("TEMPLATE", ["TEMPLATE"] * 5)


def test_the_safety_fallback_is_marked_template_and_the_backend_keeps_the_pair():
    from sketch2life.domain.learning_script import check_learning_script
    from story_writer.pipeline import safety_fallback

    data = _data()
    story, block = safety_fallback(data)

    assert _pair(block) == ("TEMPLATE", ["TEMPLATE"] * 5)
    checked = check_learning_script(story, block, request=data["learning"], subject="chó")
    assert _pair(checked) == _pair(block)


def _response(monkeypatch, scene_count, block):
    import learning_story

    story = {"scenes": [{}] * scene_count}
    monkeypatch.setattr(learning_story, "generate_learning_story", lambda *_a, **_k: (story, block))
    monkeypatch.setattr(story_worker, "_parse_story_output", lambda _raw, _data: story)
    request = SimpleNamespace(
        workload="story.generate", job_id="j", generation_id="g", attempt_id="a"
    )
    return story_worker._learning_story_response(request, {"learning": {"plot": True}}, None)


@pytest.mark.parametrize("scene_count", [5, 6, 7])
def test_a_block_without_a_director_is_marked_model_for_every_scene_count(monkeypatch, scene_count):
    block = {"fact_source": "CARD", "scenes": [{}] * scene_count}

    answer = _response(monkeypatch, scene_count, block)

    assert _pair(answer["learning"]) == ("MODEL", ["MODEL"] * scene_count)
    assert answer["staging_issue"] == "STAGING_NOT_USED"
    assert "script_source" not in answer["result"]


def test_a_pair_the_director_wrote_is_not_overwritten(monkeypatch):
    block = {
        "fact_source": "OBSERVATION",
        "scenes": [{}] * 5,
        "script_source": "TEMPLATE",
        "scene_sources": ["TEMPLATE"] * 5,
    }

    assert _response(monkeypatch, 5, block)["learning"] == block
