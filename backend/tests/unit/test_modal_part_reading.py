"""FEAT-099: asking the vision model where the drawn parts are, with a fake worker."""

from __future__ import annotations

import json
from typing import Any

import pytest
from test_modal_scene_preparation import _Volume

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.infrastructure.story_video.modal_part_reading import (
    WORKLOAD,
    ModalPartReading,
)

CROP = b"\x89PNG\r\n\x1a\ncrop"
READING = {"family": "legs", "facing": "right",
           "parts": [{"concept": "leg", "box": [0.1, 0.6, 0.2, 0.95]}]}


class _Call:
    def __init__(self, result: Any, waits: int = 0) -> None:
        self.result, self.waits = result, waits

    def get(self, timeout: float) -> Any:
        if self.waits:
            self.waits -= 1
            raise TimeoutError
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class _Function:
    def __init__(self, change=None, waits: int = 0) -> None:
        self.change, self.waits, self.sent = change or {}, waits, []

    def spawn(self, payload: dict[str, Any]) -> _Call:
        self.sent.append(payload)
        result = {"job_id": payload["job_id"], "attempt_id": payload["attempt_id"],
                  "reading": READING}
        if isinstance(self.change, Exception):
            return _Call(self.change)
        return _Call({**result, **self.change}, self.waits)


def client(function: _Function, **options: Any) -> tuple[ModalPartReading, _Volume]:
    volume = _Volume()
    reader = ModalPartReading(volume=volume, function=function, sleep=lambda _s: None, **options)
    return reader, volume


def one_part(concept: str, box: list[int]) -> dict:
    return {"family": "legs", "facing": "right", "parts": [{"concept": concept, "box": box}]}


def test_the_crop_is_staged_and_the_reading_returned() -> None:
    function = _Function(waits=2)
    reader, volume = client(function)

    found = reader.read(CROP)

    assert (found.family, found.facing) == ("legs", "right")
    assert found.parts == (("leg", (0.1, 0.6, 0.2, 0.95)),)
    sent = function.sent[0]
    assert sent["workload"] == WORKLOAD == "video.parts.read"
    request = next(data for path, data in volume.files.items() if path.endswith("request.json"))
    assert set(json.loads(request)) == {"drawing_png_b64", "drawing_sha256"}


@pytest.mark.parametrize(
    "change",
    [
        {"job_id": "someone else"},
        {"reading": None},
        {"reading": one_part("hand", [0, 0, 1, 1])},  # not a part the finder knows
        {"reading": one_part("leg", [0, 0, 2, 1])},
        {"reading": {"family": "fly", "facing": "right", "parts": []}},
        RuntimeError("worker detail"),
    ],
)
def test_anything_unexpected_is_one_quiet_error(change: Any) -> None:
    reader, _volume = client(_Function(change))

    with pytest.raises(VideoPipelineError) as raised:
        reader.read(CROP)

    assert raised.value.code == "VIDEO_PARTS_READ_FAILED"


def test_a_worker_that_never_answers_times_out() -> None:
    reader, _volume = client(_Function(waits=10**9), timeout_seconds=0)

    with pytest.raises(VideoPipelineError):
        reader.read(CROP)
