"""ClamAV on Modal for the staging story pipeline (FEAT-108, D-108-06); synthetic data only.

Fail closed: only a well-formed CLEAN answer for the exact bytes passes. A cold container loads
its signatures first, so the wait is long.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable
from typing import Any, BinaryIO

from sketch2life.application.ports.lesson_documents import (
    MalwareDetected,
    MalwareScannerUnavailable,
    MalwareScanResult,
)

APP_NAME = "sketch2life-srs23-dev-malware-scan"
FUNCTION_NAME = "scan_upload"
ENVIRONMENT_NAME = "dev"
SCHEMA = "sketch2life.modal.malware-scan.v1"
SCANNER_NAME = "clamav-modal-instream"
MAX_BYTES = 64 * 1024 * 1024

_LOG = logging.getLogger(__name__)


def _deployed_function() -> Any:
    import modal

    return modal.Function.from_name(APP_NAME, FUNCTION_NAME, environment_name=ENVIRONMENT_NAME)


class ModalClamAvScanner:
    def __init__(
        self,
        *,
        timeout_seconds: float = 240.0,
        function_factory: Callable[[], Any] = _deployed_function,
    ) -> None:
        self._timeout = timeout_seconds
        self._function_factory = function_factory

    def scan(self, file_obj: BinaryIO) -> MalwareScanResult:
        file_obj.seek(0)
        data = file_obj.read(MAX_BYTES + 1)
        file_obj.seek(0)
        if not 0 < len(data) <= MAX_BYTES:
            raise MalwareScannerUnavailable("the upload is outside the scanner size limit")
        answer = self._call(data)
        if (
            not isinstance(answer, dict)
            or answer.get("schema") != SCHEMA
            or answer.get("sha256") != hashlib.sha256(data).hexdigest()
        ):
            raise MalwareScannerUnavailable("malware scanner answer does not match the upload")
        if answer.get("verdict") == "INFECTED":
            raise MalwareDetected("MALWARE_DETECTED")
        version = answer.get("engine_version")
        if answer.get("verdict") != "CLEAN" or not isinstance(version, str):
            raise MalwareScannerUnavailable("malware scanner did not return a clean verdict")
        if not 0 < len(version) <= 128:
            raise MalwareScannerUnavailable("malware scanner did not report its version")
        return MalwareScanResult(
            scanner_name=SCANNER_NAME, scanner_version=version, verdict="CLEAN"
        )

    def _call(self, data: bytes) -> Any:
        call = None
        try:
            call = self._function_factory().spawn(data)
            return call.get(timeout=self._timeout)
        except Exception as exc:  # noqa: BLE001 - any provider failure refuses the upload
            _LOG.warning("modal malware scan failed: cause=%s", type(exc).__name__)
            if call is not None:
                try:
                    call.cancel()
                except Exception:  # noqa: BLE001 - the upload is refused either way
                    _LOG.warning("modal malware scan cancel failed")
            raise MalwareScannerUnavailable("malware scanner is unavailable") from None


__all__ = ["ModalClamAvScanner"]
