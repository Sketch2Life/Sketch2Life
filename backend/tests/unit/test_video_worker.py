"""FEAT-093: the worker advances runnable generations and survives a failing one."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import sketch2life.infrastructure.story_video.video_worker as video_worker
from sketch2life.infrastructure.story_video.video_worker import VideoWorker


class _Session:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _Runner:
    def __init__(self):
        self.calls = []

    def run_to_end(self, generation_id):
        self.calls.append(generation_id)
        if generation_id == "bad":
            raise RuntimeError("provider text must not escape")


def test_every_runnable_generation_is_advanced_even_when_one_fails(monkeypatch) -> None:
    class _Repo:
        def __init__(self, session):
            pass

        def runnable_generations(self, limit):
            return [SimpleNamespace(generation_id=name) for name in ("a", "bad", "c")]

    monkeypatch.setattr(video_worker, "SqlStoryVideoRepository", _Repo)
    runner = _Runner()

    handled = VideoWorker(lambda: _Session(), runner).run_once()

    assert handled == 3 and runner.calls == ["a", "bad", "c"]


def test_the_renderer_setting_defaults_to_the_fixture() -> None:
    from sketch2life.infrastructure.config.settings import Settings

    assert Settings.model_fields["story_video_renderer"].default == "fixture"


def test_the_worker_gives_the_adapters_its_session_factory(monkeypatch) -> None:
    # FEAT-104: without it the billing adapters are not composed and a reservation is never settled.
    seen: dict[str, object] = {}
    sessions = object()

    class _Stop(Exception):
        pass

    def build(settings, **kwargs):
        seen.update(kwargs)
        raise _Stop

    settings = SimpleNamespace(
        story_video_renderer="modal_dev", log_level="info", s3_access_key=None, s3_secret_key=None,
        s3_bucket="bucket", s3_endpoint=None, s3_region="region",
        story_video_text_free_check=False, story_video_picture_store=False,
    )
    monkeypatch.setattr(video_worker, "get_settings", lambda: settings)
    monkeypatch.setattr(video_worker, "create_core_engine", lambda: SimpleNamespace(dispose=lambda: None))
    monkeypatch.setattr(video_worker, "_acquire_lock", lambda engine: SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(video_worker, "create_core_session_factory", lambda engine: sessions)
    monkeypatch.setattr(video_worker, "build_story_video_adapters", build)
    monkeypatch.setattr(
        "sketch2life.infrastructure.storage.s3_compatible.Boto3S3CompatibleObjectStorage",
        lambda **kwargs: object(),
    )

    with pytest.raises(_Stop):
        video_worker.main(["--once"])

    assert seen == {"session_factory": sessions}
