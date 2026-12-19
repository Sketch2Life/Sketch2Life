"""``NarrationPort`` on the VieNeu cloud API (https://docs.vieneu.io), the only narrator of story
videos. Only the clause to be spoken and the voice id
are sent. Failures are ``VideoPipelineError`` codes; neither the key nor the text is logged.
"""

from __future__ import annotations

import io
import json
import logging
import time
import urllib.error
import urllib.request
import wave
from collections.abc import Callable
from typing import Any, Final

from sketch2life.application.video_pipeline.ports import NarrationPort, VideoPipelineError
from sketch2life.infrastructure.story_video.modal_narration import _clause

ENDPOINT: Final = "https://api.vieneu.io/api/v1/audio/speech"
SAMPLE_RATE: Final = 48_000
TIMEOUT_SECONDS: Final = 120.0
MOST_BYTES: Final = 8 * 1024 * 1024
_RETRIED: Final = (429, 503)
_TRIES: Final = 4
_LOG = logging.getLogger(__name__)


def _post(url: str, headers: dict[str, str], body: bytes, timeout: float) -> bytes:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as answer:  # noqa: S310 - fixed https URL
        data: bytes = answer.read(MOST_BYTES + 1)
    return data


def _pcm16(data: bytes) -> bool:
    try:
        with wave.open(io.BytesIO(data)) as sound:
            return sound.getsampwidth() == 2 and sound.getnframes() > 0
    except (wave.Error, EOFError):
        return False


class VieneuNarrationSynthesizer:
    def __init__(
        self,
        api_key: str,
        voice: str,
        *,
        post: Callable[[str, dict[str, str], bytes, float], bytes] = _post,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "story-video-worker",
        }
        self._key = api_key
        self._voice = voice
        self._post = post
        self._sleep = sleep

    def synthesize(self, spoken_text: str) -> bytes:
        if not self._key:
            raise VideoPipelineError("VIDEO_NARRATION_NOT_CONFIGURED")
        body = json.dumps({
            "input": _clause(spoken_text),
            "voice": self._voice,
            "response_format": "wav",
            "sample_rate": SAMPLE_RATE,
        }).encode("utf-8")
        started = time.monotonic()
        for attempt in range(1, _TRIES + 1):
            try:
                data = self._post(ENDPOINT, self._headers, body, TIMEOUT_SECONDS)
                break
            except urllib.error.HTTPError as refused:
                _LOG.warning("video_narration_refused status=%s", refused.code)
                if refused.code not in _RETRIED or attempt == _TRIES:
                    raise VideoPipelineError("VIDEO_NARRATION_FAILED") from None
                self._sleep(2.0 * attempt)
            except TimeoutError:
                raise VideoPipelineError("VIDEO_NARRATION_TIMEOUT") from None
            except OSError:
                raise VideoPipelineError("VIDEO_NARRATION_FAILED") from None
        if len(data) > MOST_BYTES or not _pcm16(data):
            raise VideoPipelineError("VIDEO_NARRATION_OUTPUT_INVALID")
        _LOG.info("video_narration source=vieneu seconds=%.3f", time.monotonic() - started)
        return data


def narrator(settings: Any) -> NarrationPort:
    """The narrator of this configuration; without a key it refuses at the first clause."""

    key = settings.vieneu_api_key
    secret = "" if key is None else key.get_secret_value().strip()
    return VieneuNarrationSynthesizer(secret, settings.vieneu_voice)


__all__ = ["VieneuNarrationSynthesizer", "narrator"]
