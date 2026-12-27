"""The VieNeu cloud narrator: refuses without a key, sends one clause, returns 16-bit WAV."""

from __future__ import annotations

import io
import json
import urllib.error
import wave

import pytest

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.story_video.vieneu_narration import (
    ENDPOINT,
    VieneuNarrationSynthesizer,
    narrator,
)


def _wav() -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(48_000)
        sound.writeframes(b"\x00\x00" * 10)
    return out.getvalue()


def _refused(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(ENDPOINT, code, "refused", None, None)


def test_without_a_key_narration_is_refused_and_nothing_is_sent() -> None:
    with pytest.raises(VideoPipelineError, match="VIDEO_NARRATION_NOT_CONFIGURED"):
        narrator(Settings(_env_file=None)).synthesize("Chào con.")
    keyed = Settings(_env_file=None, vieneu_api_key="vn_test_x")
    assert isinstance(narrator(keyed), VieneuNarrationSynthesizer)


def test_one_clause_and_the_voice_are_sent_and_a_busy_answer_is_retried() -> None:
    sent, answers = [], [_refused(429), _wav()]

    def post(url, headers, body, timeout):
        sent.append((url, headers["Authorization"], json.loads(body)))
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    voice = VieneuNarrationSynthesizer("vn_sk_x", "hai-dang", post=post, sleep=lambda _s: None)
    assert voice.synthesize(" Chào con. ") == _wav()
    assert len(sent) == 2 and sent[0][:2] == (ENDPOINT, "Bearer vn_sk_x")
    assert sent[0][2] == {
        "input": "Chào con.", "voice": "hai-dang",
        "response_format": "wav", "sample_rate": 48_000,
    }


@pytest.mark.parametrize(
    ("answer", "code"),
    [(_refused(401), "VIDEO_NARRATION_FAILED"), (b"not a sound", "VIDEO_NARRATION_OUTPUT_INVALID")],
)
def test_a_refusal_or_a_bad_answer_is_a_narration_error(answer, code) -> None:
    def post(*_):
        if isinstance(answer, Exception):
            raise answer
        return answer

    voice = VieneuNarrationSynthesizer("vn_sk_x", "hai-dang", post=post, sleep=lambda _s: None)
    with pytest.raises(VideoPipelineError, match=code):
        voice.synthesize("Chào con.")
