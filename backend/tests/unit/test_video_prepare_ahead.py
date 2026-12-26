"""FEAT-098 S2: scene pictures are prepared and the renderer loaded while the adult reads the script."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from test_video_pipeline_orchestrator import _learning_source, _pipeline, _Prep, _source

from sketch2life.application.video_pipeline.orchestrator import prepare_ahead
from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.story_video.prepare_ahead import VideoPrepareAhead


class _Ahead(_Prep):
    def __init__(self) -> None:
        super().__init__()
        self.ahead: list[Any] = []

    def prepare_ahead(self, job):
        self.ahead.append(job)


class _Primed:
    def __init__(self) -> None:
        self.prompts: list[list[str]] = []

    def prime(self, prompts):
        self.prompts.append(prompts)


def test_the_pictures_asked_for_ahead_are_exactly_the_ones_the_video_asks_for_later() -> None:
    ahead, renderer = _Ahead(), _Primed()
    later: list[Any] = []

    class _Seen(_Prep):
        def prepare(self, job):
            later.append(job)
            return super().prepare(job)

    sent = prepare_ahead(_learning_source(), ahead, renderer)
    pipeline, _ = _pipeline(prep=_Seen())
    pipeline.run(_learning_source())

    assert sent == 5 and ahead.ahead == later
    assert renderer.prompts == [[job.scene.visual_prompt for job in later]]


def test_a_story_without_a_learning_script_is_not_prepared_ahead() -> None:
    ahead, renderer = _Ahead(), _Primed()

    assert prepare_ahead(_source(), ahead, renderer) == 0
    assert ahead.ahead == [] and renderer.prompts == []


class _Reader:
    def __init__(self, source: Any) -> None:
        self.source = source
        self.requests: list[Any] = []

    def read(self, request):
        self.requests.append(request)
        return self.source


def test_a_revision_is_prepared_once_and_failures_stay_silent() -> None:
    ahead, renderer = _Ahead(), _Primed()
    reader = _Reader(_learning_source())
    service = VideoPrepareAhead(reader, ahead, renderer)

    assert service.request("run-1", "rev-1") is True
    assert service.request("run-1", "rev-1") is False
    assert len(ahead.ahead) == 5
    assert (reader.requests[0].run_id, reader.requests[0].story_revision_id) == ("run-1", "rev-1")

    class _Down(_Ahead):
        def prepare_ahead(self, job):
            raise VideoPipelineError("VIDEO_SCENE_PREPARE_DISPATCH_UNKNOWN")

    assert VideoPrepareAhead(reader, _Down(), renderer).request("run-1", "rev-2") is False
    assert VideoPrepareAhead(_Reader(None), ahead, renderer).request("run-1", "rev-3") is False


def test_a_revision_that_could_not_be_read_may_be_tried_again() -> None:
    reader = _Reader(None)
    service = VideoPrepareAhead(reader, _Ahead(), _Primed())

    service.request("run-1", "rev-1")
    reader.source = _learning_source()

    assert service.request("run-1", "rev-1") is True


def test_preparing_ahead_is_off_unless_switched_on() -> None:
    assert Settings.model_fields["story_video_prepare_ahead"].default is False


def test_the_video_reuses_five_prepared_backgrounds_and_all_clauses():
    from dataclasses import replace

    from test_video_layers_engine import job, png
    from test_video_pipeline_orchestrator import _Narration
    from PIL import Image

    from sketch2life.infrastructure.story_video.layers.scene.engine import PAINTED, LayersScenePreparation
    from sketch2life.infrastructure.story_video.layers.core.painted import PictureStudio

    class Painter:
        def __init__(self):
            self.kept = {}
            self.reused = []

        def paint_ahead(self, requests):
            self.kept.update({request: png(Image.new("RGB", (64, 64), "green")) for request in requests})

        def paint(self, requests):
            self.reused.extend(requests)
            return [self.kept[request] for request in requests]

    class Checker:
        def __init__(self):
            self.calls = []

        def check_pictures(self, pictures):
            self.calls.append(pictures)
            return [()] * len(pictures)

    class Voice(_Narration):
        def prepare_ahead(self, texts):
            self.kept = {text: super(Voice, self).synthesize(text) for text in texts}

        def synthesize_many(self, texts):
            assert texts == list(self.kept)
            return [self.kept[text] for text in texts]

        def synthesize(self, spoken):
            raise AssertionError("the warmed clause should be reused")

    source = replace(_learning_source(), drawing_png=job().drawing_png)
    # Scenery is painted once per approved place and light: five places make five paintings.
    places = ("A sunny garden.", "A wide meadow.", "A small yard.", "A classroom.", "A calm lake.")
    for n, (scene, place) in enumerate(zip(source.learning["scenes"], places, strict=True), 1):
        scene["direction"] = {"background_en": place, "props": []}
        scene["stage"] = {"light": "evening" if n == 5 else "day"}
    painter, checker, voice = Painter(), Checker(), Voice()
    prep = LayersScenePreparation(studio=PictureStudio(painter, checker))
    service = VideoPrepareAhead(_Reader(source), prep, _Primed(), voice)

    assert service.request("run-1", "rev-1")
    pipeline, _ = _pipeline(prep=prep, narration=voice)
    result = pipeline.run(source)

    assert len(painter.kept) == 5 and set(painter.reused) == set(painter.kept)
    assert len(checker.calls) == 1 and len(checker.calls[0]) == 5
    assert len(voice.kept) >= 5
    assert len(result.backgrounds) == 5 and all(
        background == PAINTED for background in result.backgrounds.values()
    )


def test_first_story_schedules_ahead_after_storage_for_a_teacher(monkeypatch):
    import asyncio

    from starlette.background import BackgroundTasks

    from sketch2life.interfaces.http.routers import parent_story_inputs as inputs

    stored = set()
    prepared = []

    class Runner:
        def __init__(self, *args, **kwargs):
            pass

        def run(self, principal, reservation, actor):
            stored.add(reservation.story_revision_id)

    def prepare(run_id, revision_id):
        assert revision_id in stored
        prepared.append((run_id, revision_id))

    monkeypatch.setattr(inputs, "ParentStoryRewriteRunner", Runner)
    monkeypatch.setattr(inputs, "_warm_story_media", lambda *_: None)
    monkeypatch.setattr(inputs, "_knowledge_of", lambda _: {})
    monkeypatch.setattr(inputs, "job_actor", lambda actor: (actor,))
    state = SimpleNamespace(
        story_generator=object(), be1_runtime=SimpleNamespace(session_factory=object()),
        video_prepare_ahead=SimpleNamespace(request=prepare),
    )
    background = BackgroundTasks()
    inputs.schedule_first_story(
        SimpleNamespace(app=SimpleNamespace(state=state)), background, object(),
        SimpleNamespace(is_teacher=True),
        [SimpleNamespace(run_id="run", story_revision_id="revision")],
    )
    asyncio.run(background())

    assert prepared == [("run", "revision")]
