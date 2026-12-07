from __future__ import annotations

import ast
import shutil
from contextlib import contextmanager
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest
from modal.exception import RemoteError

from sketch2life.infrastructure.ai.modal_function_client import (
    ModalDrawingFunctionClient,
    PreparedDrawingInput,
)
from sketch2life.infrastructure.ai.scratch_input import ScratchInput

_PREFIX = "sketch2life/dev/job/generation/attempt/"
_SOURCE = "modal_narration"


class _Volume:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.events: list[str] = []
        self.fail_payload = False
        self.fail_remove = False

    @contextmanager
    def batch_upload(self):
        batch = {}
        yield SimpleNamespace(put_file=lambda body, path: batch.update({path: body.read()}))
        for name, data in batch.items():
            path = self.root / name.lstrip("/")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            if self.fail_payload and path.name == "request.json":
                raise OSError("payload transfer interrupted")
        self.events.append("commit:" + ",".join(Path(name).name for name in batch))

    def remove_file(self, path: str, *, recursive: bool) -> None:
        assert recursive
        self.events.append("remove")
        if self.fail_remove:
            raise OSError("cleanup unavailable")
        shutil.rmtree(self.root / path)


class _Call:
    def __init__(self, events: list[str], *outcomes: object) -> None:
        self.events = events
        self.outcomes = iter(outcomes)

    def get(self, *, timeout: float) -> object:
        self.events.append("get")
        outcome = next(self.outcomes)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    def cancel(self) -> None:
        self.events.append("cancel")


def _upload(scratch: ScratchInput) -> None:
    scratch.upload(_SOURCE, "request.json", b"request", b"manifest")


def test_marker_is_empty_and_committed_before_payload(tmp_path):
    volume = _Volume(tmp_path)
    with ScratchInput(lambda: volume, _PREFIX) as scratch:
        _upload(scratch)
        assert (tmp_path / _PREFIX / "input" / f"source.{_SOURCE}").read_bytes() == b""
        assert (tmp_path / _PREFIX / "input" / "manifest.json").read_bytes() == b"manifest"
    assert volume.events == [
        "commit:source.modal_narration", "commit:request.json,manifest.json", "remove"
    ]


def test_interrupted_payload_upload_removes_partial_input_immediately(tmp_path):
    volume = _Volume(tmp_path)
    volume.fail_payload = True
    with ScratchInput(lambda: volume, _PREFIX) as scratch:
        with pytest.raises(OSError, match="payload transfer interrupted"):
            _upload(scratch)
        assert not (tmp_path / _PREFIX / "input").exists()
    assert volume.events == ["commit:source.modal_narration", "remove"]


@pytest.mark.parametrize(
    "probe_result", ["stopped", RemoteError("input cancelled"), TimeoutError(), OSError()]
)
def test_wait_timeout_cancels_before_removing_only_confirmed_stopped_input(tmp_path, probe_result):
    volume = _Volume(tmp_path)
    call = _Call(volume.events, TimeoutError(), probe_result)
    with ScratchInput(lambda: volume, _PREFIX) as scratch:
        _upload(scratch)
        scratch.spawn(SimpleNamespace(spawn=lambda _: call), {})
        with pytest.raises(TimeoutError):
            scratch.get(timeout=10, cancel_on_timeout=True)
    assert volume.events[2:5] == ["get", "cancel", "get"]
    assert (tmp_path / _PREFIX / "input").exists() == isinstance(
        probe_result, (TimeoutError, OSError)
    )


def test_pending_input_survives_until_a_later_collection_and_output_is_kept(tmp_path):
    volume = _Volume(tmp_path)
    call = _Call(volume.events, TimeoutError(), {"status": "complete"})
    with ScratchInput(lambda: volume, _PREFIX) as scratch:
        _upload(scratch)
        scratch.spawn(SimpleNamespace(spawn=lambda _: call), {})
    assert (tmp_path / _PREFIX / "input").is_dir()
    output = tmp_path / _PREFIX / "output"
    output.mkdir()
    (output / "video.mp4").write_bytes(b"video")
    for pending in (True, False):
        with ScratchInput(lambda: volume, _PREFIX) as scratch:
            scratch.attach(call)
            if pending:
                with pytest.raises(TimeoutError):
                    scratch.get(timeout=0)
            else:
                assert scratch.get(timeout=0) == {"status": "complete"}
        assert (tmp_path / _PREFIX / "input").exists() == pending
    assert (output / "video.mp4").read_bytes() == b"video"
    assert "cancel" not in volume.events


def test_speculative_call_releases_input_in_the_background_when_it_finishes(tmp_path):
    finish, removed = Event(), Event()

    class Volume(_Volume):
        def remove_file(self, path: str, *, recursive: bool) -> None:
            super().remove_file(path, recursive=recursive)
            removed.set()

    volume = Volume(tmp_path)
    call = SimpleNamespace(get=lambda *, timeout: finish.wait(timeout))
    with ScratchInput(lambda: volume, _PREFIX) as scratch:
        _upload(scratch)
        scratch.spawn(SimpleNamespace(spawn=lambda _: call), {})
    scratch.collect_in_background(timeout=5)

    try:
        assert (tmp_path / _PREFIX / "input").is_dir()
    finally:
        finish.set()
    assert removed.wait(5)
    assert not (tmp_path / _PREFIX / "input").exists()


def test_cleanup_failure_leaves_the_call_result_available(tmp_path, caplog):
    volume = _Volume(tmp_path)
    volume.fail_remove = True
    with ScratchInput(lambda: volume, _PREFIX) as scratch:
        _upload(scratch)
        scratch.spawn(SimpleNamespace(spawn=lambda _: _Call(volume.events, "result")), {})
        assert scratch.get(timeout=10) == "result"
    assert "modal_scratch_input_cleanup_failed" in caplog.text
    assert _PREFIX not in caplog.text


def test_drawing_result_survives_an_input_removal_failure(tmp_path):
    volume = _Volume(tmp_path)
    volume.fail_remove = True
    call = _Call(volume.events, {"synthetic": "drawing result"})
    call.object_id = "fc-test-drawing"
    function = SimpleNamespace(spawn=lambda _: call)
    prepared = PreparedDrawingInput(_PREFIX, b"png", b"manifest", "hash", {}, "drawing-hash")

    outcome = ModalDrawingFunctionClient(volume=volume, function=function).invoke(prepared)

    assert outcome.output == {"synthetic": "drawing result"}
    assert volume.events == [
        "commit:source.modal_function_client", "commit:drawing.png,manifest.json", "get", "remove"
    ]


def test_transport_error_does_not_remove_input(tmp_path):
    volume = _Volume(tmp_path)
    call = _Call(volume.events, OSError("provider disconnected"))
    with pytest.raises(OSError), ScratchInput(lambda: volume, _PREFIX) as scratch:
        _upload(scratch)
        scratch.spawn(SimpleNamespace(spawn=lambda _: call), {})
        scratch.get(timeout=10)
    assert (tmp_path / _PREFIX / "input").exists()


def test_attempt_uploads_use_only_the_shared_helper():
    root = Path(__file__).resolve().parents[3]
    helper = root / "backend/src/sketch2life/infrastructure/ai/scratch_input.py"
    violations = []
    for folder in ("backend/src", "deployment", "tools"):
        for path in (root / folder).rglob("*.py"):
            if path == helper or "tests" in path.relative_to(root).parts:
                continue
            for node in ast.walk(ast.parse(path.read_bytes(), filename=str(path))):
                if isinstance(node, ast.Attribute) and node.attr == "batch_upload":
                    violations.append(f"{path.relative_to(root)}:{node.lineno}")
    assert not violations
