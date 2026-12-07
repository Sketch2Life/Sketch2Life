"""The combined service must stop both processes when one exits."""

import importlib.util
import signal
from pathlib import Path
from unittest.mock import patch

_SPEC = importlib.util.spec_from_file_location(
    "service_processes", Path(__file__).resolve().parents[2] / "service_processes.py"
)
assert _SPEC is not None and _SPEC.loader is not None
service_processes = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(service_processes)


class FakeProcess:
    def __init__(self, status=None):
        self.status = status
        self.terminated = False

    def poll(self):
        return self.status

    def terminate(self):
        self.terminated = True
        self.status = -15

    def wait(self, timeout=None):
        return self.status


def test_worker_exit_stops_api() -> None:
    worker, api = FakeProcess(status=2), FakeProcess()
    with patch.object(service_processes.subprocess, "Popen", side_effect=[worker, api]):
        assert service_processes.main() == 1
    assert api.terminated


def test_api_exit_stops_worker() -> None:
    worker, api = FakeProcess(), FakeProcess(status=3)
    with patch.object(service_processes.subprocess, "Popen", side_effect=[worker, api]):
        assert service_processes.main() == 1
    assert worker.terminated


def test_shutdown_signal_stops_both() -> None:
    worker, api = FakeProcess(), FakeProcess()
    handlers = {}

    def register(signum, handler):
        handlers[signum] = handler

    def send_shutdown(_seconds):
        handlers[signal.SIGTERM](signal.SIGTERM, None)

    with patch.object(service_processes.subprocess, "Popen", side_effect=[worker, api]), \
         patch.object(service_processes.signal, "signal", side_effect=register), \
         patch.object(service_processes.time, "sleep", side_effect=send_shutdown):
        assert service_processes.main() == 0
    assert worker.terminated and api.terminated


def _story_environment(monkeypatch) -> None:
    monkeypatch.setattr(service_processes.os, "environ", {service_processes.STORY_FLAG: "true"})


def test_the_story_pipeline_adds_both_workers_and_their_defaults(monkeypatch) -> None:
    _story_environment(monkeypatch)
    api, video, sweep = FakeProcess(status=3), FakeProcess(), FakeProcess()
    children = [api, video, sweep]
    with patch.object(service_processes.subprocess, "Popen", side_effect=children) as run:
        assert service_processes.main() == 1
    modules = [call.args[0][2] for call in run.call_args_list]
    assert modules == ["uvicorn", *service_processes.STORY_WORKERS]
    environment = service_processes.os.environ
    assert environment["SKETCH2LIFE_STORY_VIDEO_RENDERER"] == "modal_dev"
    assert video.terminated and sweep.terminated


def test_an_ended_story_worker_is_started_again_and_the_api_stays(monkeypatch) -> None:
    _story_environment(monkeypatch)
    monkeypatch.setattr(service_processes, "RESTART_SECONDS", 0.0)
    api, video, sweep, second = FakeProcess(), FakeProcess(status=1), FakeProcess(), FakeProcess()
    handlers = {}
    passes = []

    def send_shutdown(_seconds):
        passes.append(1)
        if len(passes) == 2:
            handlers[signal.SIGTERM](signal.SIGTERM, None)

    with patch.object(
        service_processes.subprocess, "Popen", side_effect=[api, video, sweep, second]
    ), patch.object(
        service_processes.signal, "signal", side_effect=handlers.__setitem__
    ), patch.object(service_processes.time, "sleep", side_effect=send_shutdown):
        assert service_processes.main() == 0
    assert second.terminated and api.terminated
