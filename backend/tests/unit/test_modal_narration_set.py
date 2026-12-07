"""FEAT-101: the narration adapter asks for every clause in one call."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile

import pytest

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.infrastructure.story_video.modal_narration import (
    WORKER_OUTPUT_SCHEMA,
    ModalNarrationSynthesizer,
)
from test_modal_narration import WAV, _Volume


def _zip(sounds: list[bytes], names: list[str] | None = None) -> bytes:
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_STORED) as archive:
        for number, sound in enumerate(sounds):
            archive.writestr(names[number] if names else f"{number:03}.wav", sound)
    return packed.getvalue()


class _SetCall:
    def __init__(self, worker_input, archive, content_type, error):
        self.input, self.archive = worker_input, archive
        self.content_type, self.error = content_type, error

    def get(self, timeout):
        if self.error:
            raise self.error
        return {
            "schema_version": WORKER_OUTPUT_SCHEMA,
            "job_id": self.input["job_id"],
            "attempt_id": self.input["attempt_id"],
            "asset": {
                "content_type": self.content_type,
                "size_bytes": len(self.archive),
                "bytes": self.archive,
                "sha256": hashlib.sha256(self.archive).hexdigest(),
            },
        }


class _SetFunction:
    def __init__(self, archive=b"", content_type="application/zip", error=None):
        self.archive, self.content_type, self.error = archive, content_type, error
        self.inputs: list[dict] = []

    def spawn(self, worker_input):
        self.inputs.append(worker_input)
        return _SetCall(worker_input, self.archive, self.content_type, self.error)


def _synth(function):
    volume = _Volume()
    synth = ModalNarrationSynthesizer(volume=volume, set_function=function, sleep=lambda _s: None)
    return synth, volume


def test_all_clauses_go_in_one_call_and_come_back_in_order() -> None:
    first, second = WAV + b"1", WAV + b"2"
    function = _SetFunction(_zip([first, second]))
    synth, volume = _synth(function)

    assert synth.synthesize_many(["Ong bay.", "Ong đậu."]) == [first, second]

    assert len(function.inputs) == 1
    prefix = function.inputs[0]["attempt_prefix"]
    assert json.loads(volume.files[f"/{prefix}input/request.json"]) == {
        "texts": ["Ong bay.", "Ong đậu."], "voice": "Hải Đăng",
    }
    assert function.inputs[0]["workload"] == "tts.narration.generate"


def test_asking_ahead_sends_the_call_and_waits_for_nothing() -> None:
    function = _SetFunction(error=AssertionError("never waited for"))
    synth, _volume = _synth(function)

    synth.prepare_ahead(["Ong bay."])

    assert len(function.inputs) == 1


def test_no_clause_means_no_call() -> None:
    function = _SetFunction()
    synth, _volume = _synth(function)

    assert synth.synthesize_many([]) == []
    synth.prepare_ahead([])

    assert function.inputs == []


@pytest.mark.parametrize(
    "function",
    [
        _SetFunction(_zip([WAV])),  # one clause short
        _SetFunction(_zip([WAV, WAV], names=["001.wav", "000.wav"])),
        _SetFunction(_zip([WAV, b"text"])),
        _SetFunction(b"not a zip"),
        _SetFunction(_zip([WAV, WAV]), content_type="audio/wav"),
    ],
)
def test_an_answer_that_does_not_match_is_refused(function) -> None:
    synth, _volume = _synth(function)

    with pytest.raises(VideoPipelineError) as error:
        synth.synthesize_many(["Một.", "Hai."])

    assert error.value.code == "VIDEO_NARRATION_OUTPUT_INVALID"


def test_a_clause_that_cannot_be_spoken_is_refused_before_sending() -> None:
    function = _SetFunction()
    synth, _volume = _synth(function)

    with pytest.raises(VideoPipelineError) as error:
        synth.synthesize_many(["Ong bay.", "x" * 101])

    assert error.value.code == "VIDEO_NARRATION_CLAUSE_INVALID"
    assert function.inputs == []


def test_a_failed_call_becomes_a_safe_code() -> None:
    synth, _volume = _synth(_SetFunction(error=RuntimeError("secret")))

    with pytest.raises(VideoPipelineError) as error:
        synth.synthesize_many(["Ong bay."])

    assert error.value.code == "VIDEO_NARRATION_FAILED"
