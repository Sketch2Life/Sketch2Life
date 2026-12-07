"""Own the lifetime of one Modal attempt's input, including deferred collection."""

from __future__ import annotations

import io
import logging
import threading
from collections.abc import Callable
from typing import Any

_LOG = logging.getLogger(__name__)
_STOP_CHECK_SECONDS = 2.0
_TERMINAL_MODAL_ERRORS = frozenset(
    # Modal 1.6.3 reports terminated function inputs to the caller as RemoteError.
    {"FunctionTimeoutError", "OutputExpiredError", "RemoteError", "InternalFailure"}
)


def _terminal_result_error(error: Exception) -> bool:
    # Modal attaches its remote traceback metadata to deserialized worker exceptions.
    error_type = type(error)
    return hasattr(error, "__line_cache__") or (
        error_type.__module__ == "modal.exception" and error_type.__name__ in _TERMINAL_MODAL_ERRORS
    )


class ScratchInput:
    def __init__(self, resolve_volume: Callable[[], Any], attempt_prefix: str) -> None:
        self._resolve_volume = resolve_volume
        self._path = f"{attempt_prefix}input"
        self._call: Any = None
        self._remove = False

    def __enter__(self) -> ScratchInput:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        """Finish a scope from a caller's finally block or the context manager."""
        if self._remove:
            self._remove = False
            try:
                self._resolve_volume().remove_file(self._path, recursive=True)
            except Exception as exc:  # noqa: BLE001 - cleanup cannot replace a call outcome
                _LOG.warning(
                    "modal_scratch_input_cleanup_failed exception_type=%s", type(exc).__name__
                )

    def upload(self, source: str, asset_name: str, asset: bytes, manifest: bytes) -> None:
        volume = self._resolve_volume()
        # Modal V2 assembles each batch concurrently and commits it on exit. Commit
        # the empty marker alone so even an interrupted payload upload is labelled.
        self._remove = True
        try:
            with volume.batch_upload() as batch:
                batch.put_file(io.BytesIO(), f"/{self._path}/source.{source}")
            with volume.batch_upload() as batch:
                batch.put_file(io.BytesIO(asset), f"/{self._path}/{asset_name}")
                batch.put_file(io.BytesIO(manifest), f"/{self._path}/manifest.json")
        except Exception:
            self.close()
            raise

    def spawn(self, function: Any, payload: dict[str, Any]) -> Any:
        # A failed spawn RPC may have accepted the call before the client lost contact.
        self._remove = False
        self._call = function.spawn(payload)
        return self._call

    def attach(self, call: Any) -> None:
        """Resume ownership from the saved call ID and attempt prefix."""
        self._call = call
        self._remove = False

    def mark_dispatch_rejected(self) -> None:
        """Release staged input after a definite refusal to dispatch."""
        self._remove = True

    def get(self, *, timeout: float, cancel_on_timeout: bool = False) -> Any:
        try:
            result = self._call.get(timeout=timeout)
        except Exception as exc:
            if _terminal_result_error(exc):
                self._remove = True
            elif cancel_on_timeout and isinstance(exc, TimeoutError):
                self.cancel_pending()
            raise
        self._remove = True
        return result

    def cancel_pending(self) -> None:
        if self._call is None or self._remove:
            return
        try:
            self._call.cancel()
            # An acknowledged cancel request alone does not establish that work stopped.
            self.get(timeout=_STOP_CHECK_SECONDS)
        except Exception as exc:  # noqa: BLE001 - an uncertain call stays for the scheduled purge
            if not self._remove:
                _LOG.warning(
                    "modal_scratch_input_stop_unconfirmed exception_type=%s", type(exc).__name__
                )

    def collect_in_background(self, *, timeout: float) -> None:
        """Let speculative preparation finish without holding up the caller."""
        threading.Thread(target=self._collect, kwargs={"timeout": timeout}, daemon=True).start()

    def _collect(self, *, timeout: float) -> None:
        with self:
            try:
                self.get(timeout=timeout, cancel_on_timeout=True)
            except Exception as exc:  # noqa: BLE001 - speculative work is best effort
                _LOG.info(
                    "modal_scratch_background_call_failed exception_type=%s", type(exc).__name__
                )
