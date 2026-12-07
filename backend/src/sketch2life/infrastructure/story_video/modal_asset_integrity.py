"""The backend hashes every asset it receives from Modal. A hash declared by Modal is only a
consistency check: a mismatch blocks the video, and a match is never evidence of safety."""

from __future__ import annotations

import hashlib
from typing import Final

ASSET_HASH_MISMATCH: Final = "G3_ASSET_HASH_MISMATCH"


class AssetHashMismatch(BaseException):
    """Deliberately not an ``Exception``: the optional-cut fallbacks of the preparation catch
    those and carry on, and a mismatch must end the whole video."""

    code = ASSET_HASH_MISMATCH


def received_sha256(data: bytes, declared: object = None) -> str:
    """The backend's own hash of ``data``; raises when a declared hash disagrees."""

    digest = hashlib.sha256(data).hexdigest()
    if declared is not None and declared != digest:
        raise AssetHashMismatch()
    return digest


__all__ = ["ASSET_HASH_MISMATCH", "AssetHashMismatch", "received_sha256"]
