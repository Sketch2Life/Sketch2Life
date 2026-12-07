"""FEAT-101 P5: the painter and the voice are warmed when a script is asked for, and a confirmed
subject is looked up while the adult chooses the rest."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from sketch2life.infrastructure.story_video.modal_media_warm_up import (
    StoryMediaWarmUp,
    compose_story_media_warm_up,
)
from sketch2life.interfaces.http.routers import parent_story_inputs, parent_story_runs


class _Function:
    def __init__(self, fail: bool = False) -> None:
        self.sent: list[Any] = []
        self.fail = fail

    def spawn(self, payload: Any) -> None:
        if self.fail:
            raise RuntimeError("down")
        self.sent.append(payload)


def test_the_painter_and_the_voice_are_asked_to_start_once_in_a_while() -> None:
    painter, voice = _Function(), _Function()
    now = [0.0]
    warm = StoryMediaWarmUp(painter=painter, voice=voice, clock=lambda: now[0])

    warm.request()
    warm.request()
    now[0] = 1_000.0
    warm.request()

    assert painter.sent == voice.sent == [{"warmup": True}] * 2


def test_one_worker_that_cannot_be_reached_does_not_stop_the_other() -> None:
    voice = _Function()

    StoryMediaWarmUp(painter=_Function(fail=True), voice=voice).request()

    assert voice.sent == [{"warmup": True}]


def _settings(**changes: Any) -> Any:
    return SimpleNamespace(**{
        "story_pipeline": True, "story_video_warm_up": True, "story_video_engine": "layers",
        "story_video_adapters": "local_test", **changes,
    })


def test_warming_is_composed_only_for_a_painting_pipeline_that_asks_for_it() -> None:
    assert isinstance(compose_story_media_warm_up(_settings()), StoryMediaWarmUp)
    for change in (
        {"story_pipeline": False}, {"story_video_warm_up": False},
        {"story_video_engine": "ltx"}, {"story_video_adapters": "unconfigured"},
    ):
        assert compose_story_media_warm_up(_settings(**change)) is None


class _Background:
    def __init__(self) -> None:
        self.tasks: list[tuple[Any, tuple]] = []

    def add_task(self, task: Any, *args: Any) -> None:
        self.tasks.append((task, args))


def test_scheduling_a_story_warms_the_media_workers_first(monkeypatch: pytest.MonkeyPatch) -> None:
    class Runner:
        def __init__(self, *_args: Any, **_kwargs: Any) -> None:
            self.run = "run"

    monkeypatch.setattr(parent_story_inputs, "ParentStoryRewriteRunner", Runner)
    warm = SimpleNamespace(request=lambda: None)
    state = SimpleNamespace(
        story_generator=object(), be1_runtime=SimpleNamespace(session_factory=object()),
        story_media_warm_up=warm,
    )
    request = SimpleNamespace(app=SimpleNamespace(state=state))
    background = _Background()

    reservation = SimpleNamespace(run_id="r", story_revision_id="s")
    parent_story_inputs.schedule_first_story(request, background, object(), None, [reservation])
    parent_story_inputs.schedule_first_story(request, background, object(), None, [])

    assert [task for task, _args in background.tasks] == [warm.request, "run"]


def test_a_confirmed_subject_is_looked_up_only_while_no_story_is_starting() -> None:
    knowledge = SimpleNamespace(warm=lambda _subject: None)
    state = SimpleNamespace(story_knowledge=knowledge)
    background = _Background()
    outcome = SimpleNamespace(decision="CONFIRMED", replayed=False)

    look = parent_story_runs.look_up_subject_early
    look(state, background, None, outcome, [], "con cá sấu")
    look(state, background, None, outcome, [object()], "con cá sấu")
    look(state, background, SimpleNamespace(is_teacher=True), outcome, [], "con cá sấu")
    look(state, background, None, SimpleNamespace(decision="RERUN_REQUESTED", replayed=False), [],
         "con cá sấu")
    look(state, background, None, SimpleNamespace(decision="CONFIRMED", replayed=True), [],
         "con cá sấu")
    look(SimpleNamespace(), background, None, outcome, [], "con cá sấu")

    assert background.tasks == [(knowledge.warm, ("con cá sấu",))]
