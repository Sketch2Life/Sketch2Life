"""FEAT-101: the facts are added after the 202 and checked again when the story comes back."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from test_learning_script import FACTS, _learning, _story

from sketch2life.application.ports.parent_story_runs import ParentStoryRevisionReservation
from sketch2life.application.services import story_output
from sketch2life.application.services.story_knowledge import Enriched
from sketch2life.infrastructure.story_inputs import story_generation

SOURCES = {"beak": {"title": "Gà", "url": "https://vi.wikipedia.org/wiki/G", "quote": "mỏ"}}


def reservation(**worker_input: Any) -> ParentStoryRevisionReservation:
    return ParentStoryRevisionReservation(
        run_id="r", story_revision_id="s", revision_no=1, understanding_revision=1,
        context_revision=1, source_asset_sha256="a" * 64, worker_input=worker_input,
        request_sha256="b" * 64, receipt_id=None,
    )


class Knowledge:
    def __init__(self) -> None:
        self.asked: list[dict] = []

    def enrich(self, worker_input):
        self.asked.append(dict(worker_input))
        return Enriched({**worker_input, "learning": {"facts": "added"}}, SOURCES)


def ran(monkeypatch, knowledge) -> tuple[dict, dict]:
    seen: dict[str, Any] = {}

    class Repository:
        def __init__(self, _session) -> None:
            pass

        def start_story_generation(self, **_ids):
            return True

    class Generator:
        def generate(self, worker_input):
            seen["generated"] = worker_input
            return SimpleNamespace(
                story={}, call_id="c", model_id="m", model_revision="v", staging=None,
                staging_issue=None,
            )

    def completed(_repository, **arguments):
        seen["completed"] = arguments

    monkeypatch.setattr(story_generation, "SqlParentStoryRunRepository", Repository)
    monkeypatch.setattr(story_generation, "complete_generated_story", completed)
    runner = story_generation.ParentStoryRewriteRunner(
        lambda: SimpleNamespace(close=lambda: None), Generator(), knowledge=knowledge
    )
    runner.run(SimpleNamespace(), reservation(confirmed_subject="con gà", learning={}))
    return seen["generated"], seen["completed"]


def test_the_generator_and_the_check_see_the_same_added_facts(monkeypatch) -> None:
    knowledge = Knowledge()

    generated, completed = ran(monkeypatch, knowledge)

    assert generated["learning"] == {"facts": "added"} and len(knowledge.asked) == 1
    assert completed["reservation"].worker_input == generated
    assert completed["fact_sources"] == SOURCES


def test_without_a_knowledge_service_the_story_goes_as_before(monkeypatch) -> None:
    generated, completed = ran(monkeypatch, None)

    assert generated == {"confirmed_subject": "con gà", "learning": {}}
    assert completed.get("fact_sources") in (None, {})


@pytest.mark.parametrize("sources", [None, {}, SOURCES])
def test_the_pages_are_stored_with_the_learning_script(sources) -> None:
    stored: dict[str, Any] = {}

    class Repository:
        def complete_story_revision(self, **arguments):
            stored.update(arguments)
            return object()

    learning = _learning()
    request = {
        "scene_count": 5, "scene_seconds": 10, "max_words": 18, "fact_count": 3, "facts": FACTS,
    }
    scenes = [
        {
            "scene_index": s["scene_index"], "title": "t", "action": "Gà đi.",
            "visual_prompt": "A chick walks on grass.", "narration": s["narration"],
            "start_ms": (s["scene_index"] - 1) * 10_000, "duration_ms": 10_000,
            "character_anchors": ["con gà"],
        }
        for s in _story()["scenes"]
    ]
    draft = {
        "schema_version": "sketch2life.story-revision.v1", "language": "vi", "title": "Gà Vàng",
        "story": {"opening": "Gà đi.", "middle": "Gà ăn.", "ending": "Gà ngủ."},
        "duration_ms": 50_000, "scenes": scenes, "_learning": learning,
    }

    story_output.complete_generated_story(
        Repository(), principal=object(),
        reservation=reservation(confirmed_subject="con gà", learning=request),
        raw_story=draft, provider_call_id="c", model_id="m", model_revision="v",
        fact_sources=sources,
    )

    assert stored["learning"].get("sources") == (sources or None)
