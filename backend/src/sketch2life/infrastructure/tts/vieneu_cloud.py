"""VieNeu Cloud text to speech, used only for the teacher's listen-now button (FEAT-113 amendment 12).

Lesson clips are made by the local worker on the CPU; this is the quick path for one sentence a teacher is typing. The key comes from the
``VIENEU_API_KEY`` environment variable and is never logged or returned.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Final

BASE: Final = os.environ.get("VIENEU_API_BASE", "https://api.vieneu.io/api/v1").rstrip("/")


class CloudVoiceError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def configured() -> bool:
    return bool(os.environ.get("VIENEU_API_KEY", "").strip())


def synthesize(text: str, voice_slug: str, *, timeout: float = 40.0) -> bytes:
    """One sentence as a 24 kHz mono WAV. Raises ``CloudVoiceError`` with a code, never with the key or the service's reply."""

    key = os.environ.get("VIENEU_API_KEY", "").strip()
    if not key:
        raise CloudVoiceError("GUIDE_VOICE_CLOUD_OFF")
    body = json.dumps({"input": text, "voice": voice_slug, "model": "vieneu-v4", "response_format": "wav", "sample_rate": 24000, "speed": 1}).encode()
    request = urllib.request.Request(f"{BASE}/audio/speech", data=body, method="POST",
                                     headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as reply:  # noqa: S310 - the base is fixed by configuration
                return reply.read()
        except urllib.error.HTTPError as error:
            if error.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            raise CloudVoiceError("GUIDE_VOICE_CLOUD_REFUSED" if error.code in (401, 402, 403) else "GUIDE_VOICE_CLOUD_FAILED") from None
        except (urllib.error.URLError, TimeoutError):
            if attempt < 2:
                continue
            raise CloudVoiceError("GUIDE_VOICE_CLOUD_FAILED") from None
    raise CloudVoiceError("GUIDE_VOICE_CLOUD_FAILED")


__all__ = ["CloudVoiceError", "configured", "synthesize"]
