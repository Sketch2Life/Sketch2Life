"""Shared Modal scratch-volume configuration for story video adapters."""

from typing import Any

_ENVIRONMENT = "dev"
_SCRATCH_VOLUME = "sketch2life-dev-job-scratch-v2"
_VOLUME_VERSION = 2
_MAX_OUTPUT_BYTES = 256 * 1024 * 1024
_MAX_MANIFEST_BYTES = 64 * 1024


def _read_volume_file(volume: Any, path: str, *, maximum_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    for chunk in volume.read_file(path):
        if not isinstance(chunk, bytes):
            raise ValueError("MODAL_VOLUME_READ_INVALID")
        total += len(chunk)
        if total > maximum_bytes:
            raise ValueError("MODAL_VOLUME_FILE_LIMIT_EXCEEDED")
        chunks.append(chunk)
    if total == 0:
        raise ValueError("MODAL_VOLUME_FILE_EMPTY")
    return b"".join(chunks)

