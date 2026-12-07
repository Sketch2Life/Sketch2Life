import hashlib
import io
from typing import Any

import pytest

from sketch2life.application.ports.lesson_documents import (
    MalwareDetected,
    MalwareScannerUnavailable,
)
from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.documents import modal_clamav_scanner as adapter
from sketch2life.infrastructure.documents.factory import build_document_scanner

DATA = b"synthetic drawing bytes"
VERSION = "ClamAV 1.4.3/27800/Fri Dec  4 08:00:00 2026"


class _Call:
    def __init__(self, outcome: Any) -> None:
        self.outcome = outcome
        self.cancelled = False

    def get(self, timeout: float) -> Any:
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome

    def cancel(self) -> None:
        self.cancelled = True


def _scanner(call: _Call, sent: list[bytes] | None = None) -> adapter.ModalClamAvScanner:
    class Function:
        def spawn(self, data: bytes) -> _Call:
            if sent is not None:
                sent.append(data)
            return call

    return adapter.ModalClamAvScanner(function_factory=Function)


def _answer(**changes: Any) -> dict[str, Any]:
    return {
        "schema": adapter.SCHEMA,
        "sha256": hashlib.sha256(DATA).hexdigest(),
        "verdict": "CLEAN",
        "engine_version": VERSION,
        **changes,
    }


def test_a_clean_answer_passes_with_the_scanner_identity() -> None:
    sent: list[bytes] = []
    upload = io.BytesIO(DATA)
    result = _scanner(_Call(_answer()), sent).scan(upload)
    assert (result.verdict, result.scanner_name, result.scanner_version) == (
        "CLEAN",
        adapter.SCANNER_NAME,
        VERSION,
    )
    assert sent == [DATA]
    assert upload.tell() == 0


def test_an_infected_answer_is_detected() -> None:
    with pytest.raises(MalwareDetected):
        _scanner(_Call(_answer(verdict="INFECTED"))).scan(io.BytesIO(DATA))


@pytest.mark.parametrize(
    "answer",
    [
        None,
        _answer(schema="other"),
        _answer(sha256="0" * 64),
        _answer(verdict="OK"),
        _answer(engine_version=""),
    ],
)
def test_a_malformed_answer_refuses_the_upload(answer: Any) -> None:
    with pytest.raises(MalwareScannerUnavailable):
        _scanner(_Call(answer)).scan(io.BytesIO(DATA))


@pytest.mark.parametrize("error", [TimeoutError(), RuntimeError("remote failure")])
def test_a_failed_call_is_cancelled_and_refuses_the_upload(error: Exception) -> None:
    call = _Call(error)
    with pytest.raises(MalwareScannerUnavailable):
        _scanner(call).scan(io.BytesIO(DATA))
    assert call.cancelled is True


def test_an_unresolved_function_refuses_the_upload() -> None:
    def missing() -> Any:
        raise RuntimeError("app is not deployed")

    with pytest.raises(MalwareScannerUnavailable):
        adapter.ModalClamAvScanner(function_factory=missing).scan(io.BytesIO(DATA))


def test_an_empty_upload_is_never_sent() -> None:
    sent: list[bytes] = []
    with pytest.raises(MalwareScannerUnavailable):
        _scanner(_Call(_answer()), sent).scan(io.BytesIO(b""))
    assert sent == []


def test_the_factory_composes_the_modal_scanner() -> None:
    settings = Settings(_env_file=None, env="test", scanner_adapter="modal_clamav")
    assert isinstance(build_document_scanner(settings), adapter.ModalClamAvScanner)
