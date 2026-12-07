"""FEAT-101: the video asks for its whole voice at once, and asks ahead during script review."""

from __future__ import annotations

from typing import Any

from test_video_pipeline_orchestrator import (
    _learning_source,
    _Narration,
    _pipeline,
    _Prep,
    _Render,
    _source,
    _wav,
)

from sketch2life.application.video_pipeline.orchestrator import prepare_ahead
from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.infrastructure.story_video.prepare_ahead import VideoPrepareAhead


class _Together(_Narration):
    """A narrator that can speak every clause in one call."""

    def __init__(self, *, error: str | None = None, bad: int | None = None) -> None:
        super().__init__()
        self.sets: list[list[str]] = []
        self.asked_ahead: list[list[str]] = []
        self.error, self.bad = error, bad

    def synthesize_many(self, texts):
        self.sets.append(list(texts))
        if self.error:
            raise VideoPipelineError(self.error)
        sounds = [_wav(max(0.6, sum(ch.isalnum() for ch in text) * self.rate)) for text in texts]
        if self.bad is not None:
            sounds[self.bad] = b"not a wav"
        return sounds

    def prepare_ahead(self, texts):
        self.asked_ahead.append(list(texts))


def test_the_whole_voice_is_asked_for_in_one_call() -> None:
    narration, alone = _Together(), _Narration()
    result = _pipeline(narration=narration)[0].run(_source())
    expected = _pipeline(narration=alone)[0].run(_source())

    assert len(narration.sets) == 1 and narration.calls == []
    assert narration.sets[0] == list(dict.fromkeys(alone.calls))
    assert result.cues == expected.cues


def test_a_failed_set_is_spoken_clause_by_clause() -> None:
    narration, alone = _Together(error="VIDEO_NARRATION_FAILED"), _Narration()

    _pipeline(narration=narration)[0].run(_source())
    _pipeline(narration=alone)[0].run(_source())

    assert len(narration.sets) == 1
    assert narration.calls == alone.calls


def test_only_a_clause_that_fails_the_sound_check_is_asked_again() -> None:
    narration = _Together(bad=1)

    _pipeline(narration=narration)[0].run(_source())

    assert narration.calls == [narration.sets[0][1]]


def test_the_voice_asked_for_ahead_is_the_one_the_video_asks_for_later() -> None:
    narration = _Together()

    prepare_ahead(_learning_source(), object(), object(), narration)
    _pipeline(narration=narration)[0].run(_learning_source())

    assert narration.asked_ahead == narration.sets


class _Reader:
    def read(self, _request) -> Any:
        return _learning_source()


def test_a_revision_with_only_a_voice_to_prepare_counts_as_sent() -> None:
    narration = _Together()
    service = VideoPrepareAhead(_Reader(), object(), object(), narration)

    assert service.request("run-1", "rev-1") is True
    assert len(narration.asked_ahead) == 1


def test_a_voice_that_cannot_be_asked_ahead_does_not_stop_the_pictures() -> None:
    class _Down(_Together):
        def prepare_ahead(self, texts):
            raise VideoPipelineError("VIDEO_NARRATION_DISPATCH_UNKNOWN")

    class _Ahead(_Prep):
        def __init__(self) -> None:
            super().__init__()
            self.ahead: list[Any] = []

        def prepare_ahead(self, job):
            self.ahead.append(job)

    class _Primed(_Render):
        def __init__(self) -> None:
            super().__init__()
            self.primed: list[list[str]] = []

        def prime(self, prompts):
            self.primed.append(prompts)

    pictures, renderer = _Ahead(), _Primed()

    sent = VideoPrepareAhead(_Reader(), pictures, renderer, _Down()).request("run-1", "rev-1")

    assert sent is True and len(pictures.ahead) == 5 and len(renderer.primed) == 1
