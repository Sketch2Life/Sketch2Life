"""FEAT-101 P3: asking Modal to paint pictures and to look at one, with fake workers."""

from __future__ import annotations

import hashlib
import io
import json
import time
from typing import Any

import pytest
from PIL import Image
from test_modal_scene_preparation import _Volume

from sketch2life.application.video_pipeline.ports import PictureRequest, VideoPipelineError
from sketch2life.infrastructure.story_video.modal_part_cutter import ModalPartCutter
from sketch2life.infrastructure.story_video.modal_picture_check import ModalPictureCheck
from sketch2life.infrastructure.story_video.modal_picture_painter import (
    ModalPicturePainter,
    modal_picture_studio,
)
from sketch2life.infrastructure.story_video.modal_prop_cutter import (
    ModalPropCutter,
    PaintedCutter,
)

PNG = b"\x89PNG\r\n\x1a\nbytes"


def asked(count: int = 2) -> list[PictureRequest]:
    return [PictureRequest("prop", f"thing {index}", "day", index) for index in range(count)]


class _Call:
    def __init__(self, result: Any, waits: int = 0) -> None:
        self.result, self.waits, self.cancelled = result, waits, 0

    def cancel(self) -> None:
        self.cancelled += 1

    def get(self, timeout: float) -> Any:
        if self.waits:
            self.waits -= 1
            raise TimeoutError
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class _Painting:
    def __init__(self, change: Any = None, waits: int = 0) -> None:
        self.change, self.waits, self.sent, self.calls = change, waits, [], []

    def spawn(self, payload: dict[str, Any]) -> _Call:
        self.sent.append(payload)
        count = len(payload.get("pictures", ()))
        result: Any = {"pictures": [PNG + bytes([index]) for index in range(count)]}
        if self.change is not None:
            result = self.change
        self.calls.append(_Call(result, self.waits))
        return self.calls[-1]


def painter(function: _Painting, **options: Any) -> ModalPicturePainter:
    return ModalPicturePainter(function=function, sleep=lambda _s: None, **options)


def test_the_listed_pictures_are_sent_and_come_back_in_order() -> None:
    function = _Painting(waits=2)

    pictures = painter(function).paint(asked())

    assert pictures == [PNG + b"\x00", PNG + b"\x01"]
    assert function.sent == [{"pictures": [
        {"kind": "prop", "text": "thing 0", "light": "day", "seed": 0},
        {"kind": "prop", "text": "thing 1", "light": "day", "seed": 1},
    ]}]



def test_flower_colour_is_sent_to_the_picture_worker() -> None:
    function = _Painting()

    painter(function).paint([PictureRequest("prop", "yellow flower", "day", 3)])

    assert function.sent[0]["pictures"][0]["text"] == "yellow flower"


def test_a_long_list_is_sent_in_parts() -> None:
    function = _Painting()

    pictures = painter(function).paint(asked(30))

    assert [len(payload["pictures"]) for payload in function.sent] == [24, 6]
    assert len(pictures) == 30


def test_nothing_is_sent_for_an_empty_list() -> None:
    function = _Painting()

    assert painter(function).paint([]) == []
    painter(function).paint_ahead([])
    assert function.sent == []


@pytest.mark.parametrize(
    "change",
    [
        {"pictures": [PNG]},
        {"pictures": [PNG, b"JPEG"]},
        {"pictures": None},
        "no",
        RuntimeError("worker detail"),
    ],
)
def test_an_unexpected_painting_is_one_quiet_error(change: Any) -> None:
    with pytest.raises(VideoPipelineError) as raised:
        painter(_Painting(change)).paint(asked())

    assert raised.value.code == "VIDEO_PICTURE_PAINT_FAILED"


def test_a_painting_that_takes_too_long_is_given_up() -> None:
    with pytest.raises(VideoPipelineError):
        painter(_Painting(waits=10**9), timeout_seconds=0).paint(asked())


def test_asking_ahead_does_not_wait_and_says_nothing_when_it_fails() -> None:
    function = _Painting(waits=10**9)
    painter(function).paint_ahead(asked())
    assert len(function.sent) == 1 and function.calls[0].waits == 10**9

    class Down:
        def spawn(self, _payload):
            raise RuntimeError("worker detail")

    ModalPicturePainter(function=Down()).paint_ahead(asked())


class _Looking:
    def __init__(self, check: Any) -> None:
        self.check, self.sent = check, []

    def spawn(self, payload: dict[str, Any]) -> _Call:
        self.sent.append(payload)
        return _Call({"job_id": payload["job_id"], "attempt_id": payload["attempt_id"],
                      "check": self.check})


def looking(check: Any) -> tuple[ModalPictureCheck, _Looking, _Volume]:
    function, volume = _Looking(check), _Volume()
    check = ModalPictureCheck(volume=volume, function=function, sleep=lambda _s: None)
    return check, function, volume


def test_a_picture_is_staged_with_its_kind_and_words() -> None:
    check, function, volume = looking({"problems": ["PERSON"]})

    assert check.check_picture(PNG, "background", "A calm pond.") == ("PERSON",)
    assert function.sent[0]["workload"] == "video.picture.check"
    request = json.loads(
        next(data for path, data in volume.files.items() if path.endswith("request.json"))
    )
    assert request["kind"] == "background" and request["asked"] == "A calm pond."
    assert request["picture_sha256"] == hashlib.sha256(PNG).hexdigest()
    assert set(request) == {"picture_png_b64", "picture_sha256", "kind", "asked"}


@pytest.mark.parametrize("answer", [None, {}, {"problems": "none"}, {"problems": ["whatever"]}])
def test_an_answer_that_cannot_be_read_is_one_quiet_error(answer: Any) -> None:
    check, _function, _volume = looking(answer)

    with pytest.raises(VideoPipelineError) as raised:
        check.check_picture(PNG, "prop", "red flower")

    assert raised.value.code == "VIDEO_PICTURE_CHECK_FAILED"


# ---------------------------------------------------------------------------- cutting by name
def white(side: int = 64) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (side, side), (255, 255, 255)).save(out, "PNG")
    return out.getvalue()


def mask_png(side: int = 64) -> bytes:
    out = io.BytesIO()
    Image.new("1", (side, side), 1).save(out, "PNG")
    return out.getvalue()


class _Cutting:
    def __init__(self, answer: Any) -> None:
        self.answer, self.sent = answer, []

    def spawn(self, payload: dict[str, Any]) -> _Call:
        self.sent.append(payload)
        return _Call(self.answer)


def cutter(answer: Any) -> tuple[ModalPropCutter, _Cutting]:
    function = _Cutting(answer)
    return ModalPropCutter(function=function, sleep=lambda _s: None), function


def test_the_pictures_are_sent_with_their_names_and_masks_come_back() -> None:
    cut, function = cutter({"things": [
        {"png": mask_png(), "score": 0.9, "error": None},
        {"png": None, "score": 0.0, "error": None},
    ]})

    first, second = cut.cut_things([(white(), "red flower"), (white(), "grey rock")])

    assert first.mode == "L" and first.size == (64, 64) and first.getextrema() == (255, 255)
    assert second is None
    assert function.sent == [{"things": [
        {"png": white(), "name": "red flower"}, {"png": white(), "name": "grey rock"},
    ]}]


@pytest.mark.parametrize(
    "answer",
    [
        None, {}, {"things": []}, {"things": [{"png": b"no", "score": 1.0, "error": None}]},
        RuntimeError("worker detail"),
    ],
)
def test_an_unexpected_cut_is_one_quiet_error(answer: Any) -> None:
    cut, _function = cutter(answer)

    with pytest.raises(VideoPipelineError) as raised:
        cut.cut_things([(white(), "red flower")])

    assert raised.value.code == "VIDEO_PICTURE_CUT_FAILED"


def test_nothing_is_sent_to_cut_for_an_empty_list() -> None:
    cut, function = cutter({"things": []})

    assert cut.cut_things([]) == [] and function.sent == []


def test_the_composed_studio_cuts_with_the_painters_masks_and_the_cutter_behind() -> None:
    studio = modal_picture_studio()

    assert isinstance(studio._cutter, PaintedCutter)
    assert studio._cutter._painter is studio._painter
    assert isinstance(studio._cutter._fallback, ModalPropCutter)


# ------------------------------------------------------------- cut where they were painted
def pictured(shade: int) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (64, 64), (shade, 255, 255)).save(out, "PNG")
    return out.getvalue()


def painted_with(cuts: Any, count: int = 2) -> tuple[ModalPicturePainter, list[bytes]]:
    result = {"pictures": [pictured(index) for index in range(count)]}
    if cuts is not ...:
        result["cuts"] = cuts
    made = painter(_Painting(result))
    return made, made.paint(asked(count))


class _Other:
    """The separate cutter: a full mask for whatever it is asked for, or its one error."""

    def __init__(self, error: bool = False) -> None:
        self.error, self.asked = error, []

    def cut_things(self, items):
        self.asked.append([name for _png, name in items])
        if self.error:
            raise VideoPipelineError("VIDEO_PICTURE_CUT_FAILED")
        return [Image.new("L", (64, 64), 255) for _item in items]


def named(pictures: list[bytes]) -> list[tuple[bytes, str]]:
    return [(png, f"thing {index}") for index, png in enumerate(pictures)]


def test_the_painters_masks_are_used_and_nothing_else_is_asked() -> None:
    made, pictures = painted_with([{"png": mask_png()}, {"png": None}])
    other = _Other()

    first, second = PaintedCutter(made, other).cut_things(named(pictures))

    assert first.mode == "L" and first.size == (64, 64) and first.getextrema() == (255, 255)
    assert second is None and other.asked == []


def test_only_what_the_painter_did_not_cut_is_asked_of_the_separate_cutter() -> None:
    made, pictures = painted_with([{"png": mask_png()}, None])
    other = _Other()

    first, second = PaintedCutter(made, other).cut_things(named(pictures))

    assert first is not None and second is not None
    assert other.asked == [["thing 1"]]


def test_a_separate_cutter_that_fails_costs_only_the_cuts_it_was_asked_for() -> None:
    made, pictures = painted_with([{"png": mask_png()}, None])

    first, second = PaintedCutter(made, _Other(error=True)).cut_things(named(pictures))

    assert first is not None and second is None


@pytest.mark.parametrize(
    "cuts",
    [
        ..., None, "no", [None], [{}, {}], [{"png": 3}, {"png": "text"}],
        [{"png": b"no"}, {"png": mask_png(32)}],
    ],
    ids=["older-worker", "none", "text", "short", "empty", "not-bytes", "unreadable"],
)
def test_cuts_that_cannot_be_read_leave_the_painting_and_ask_the_separate_cutter(cuts) -> None:
    made, pictures = painted_with(cuts)
    other = _Other()

    masks = PaintedCutter(made, other).cut_things(named(pictures))

    assert len(pictures) == 2 and all(mask is not None for mask in masks)
    assert other.asked == [["thing 0", "thing 1"]]


def test_a_later_answer_without_a_cut_does_not_forget_the_mask() -> None:
    made, pictures = painted_with([{"png": mask_png()}], count=1)
    made._function.change = {"pictures": pictures, "cuts": [None]}
    made.paint(asked(1))
    other = _Other()

    assert PaintedCutter(made, other).cut_things(named(pictures))[0] is not None
    assert other.asked == []


# ------------------------------------------------------------------------- a bounded wait
class _Never:
    def __init__(self, cancel_fails: bool = False) -> None:
        self.call = _Call(None, waits=10**9)
        if cancel_fails:
            def fail() -> None:
                self.call.cancelled += 1
                raise RuntimeError("provider detail")

            self.call.cancel = fail

    def spawn(self, _payload: dict[str, Any]) -> _Call:
        return self.call


def waited(monkeypatch: pytest.MonkeyPatch, ask: Any) -> float:
    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])

    def sleep(seconds: float) -> None:
        clock[0] += seconds
        assert clock[0] < 1_000, "the wait is not bounded"

    with pytest.raises(VideoPipelineError):
        ask(sleep)
    return clock[0]


@pytest.mark.parametrize("cancel_fails", [False, True])
def test_a_prop_cut_is_waited_for_45_seconds_then_cancelled_once(
    monkeypatch: pytest.MonkeyPatch, cancel_fails: bool
) -> None:
    function = _Never(cancel_fails)

    seconds = waited(monkeypatch, lambda sleep: ModalPropCutter(
        function=function, sleep=sleep
    ).cut_things([(white(), "red flower")]))

    assert 45 <= seconds <= 50 and function.call.cancelled == 1


def test_a_part_cut_is_waited_for_240_seconds_then_cancelled_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    function = _Never()

    seconds = waited(monkeypatch, lambda sleep: ModalPartCutter(
        "sam3_text", function=function, sleep=sleep
    ).cut(white(), [("wing", (0.0, 0.0, 1.0, 1.0))], (0, 0, 64, 64)))

    assert 240 <= seconds <= 246 and function.call.cancelled == 1


def test_a_wait_broken_off_from_outside_also_cancels_the_call() -> None:
    function = _Never()

    def stop(_seconds: float) -> None:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        ModalPropCutter(function=function, sleep=stop).cut_things([(white(), "red flower")])

    assert function.call.cancelled == 1


def test_an_answered_cut_is_not_cancelled() -> None:
    cut, function = cutter({"things": [{"png": None, "score": 0.0, "error": None}]})
    calls: list[_Call] = []
    spawn = function.spawn
    function.spawn = lambda payload: calls.append(spawn(payload)) or calls[-1]

    cut.cut_things([(white(), "red flower")])

    assert calls[0].cancelled == 0


def test_picture_batch_uses_one_staged_call_and_returns_findings_in_order():
    volume = _Volume()

    class Function:
        def __init__(self):
            self.calls = []

        def spawn(self, payload):
            self.calls.append(payload)
            return _Call({"job_id": payload["job_id"], "attempt_id": payload["attempt_id"],
                          "checks": [{"problems": []}, {"problems": ["EXTRA"]}]})

    function = Function()
    check = ModalPictureCheck(volume=volume, function=function)
    result = check.check_pictures([(PNG, "background", "A calm pond."), (PNG, "prop", "red flower")])

    assert result == [(), ("EXTRA",)] and len(function.calls) == 1
    data = json.loads(next(contents for path, contents in volume.files.items() if path.endswith("request.json")))
    assert [item["kind"] for item in data["pictures"]] == ["background", "prop"]
    assert all(item["picture_sha256"] == hashlib.sha256(PNG).hexdigest() for item in data["pictures"])


def test_painter_timeout_cancels_and_logs_without_payload(caplog):
    from sketch2life.infrastructure.story_video.modal_picture_painter import TIMEOUT_SECONDS
    function = _Painting(waits=10**9)
    with caplog.at_level("INFO"), pytest.raises(VideoPipelineError):
        painter(function, timeout_seconds=0).paint(asked())
    assert TIMEOUT_SECONDS == 360.0
    assert function.calls[0].cancelled == 1
    assert "paint-video-pictures" in caplog.text and "timed_out=True" in caplog.text
    assert "thing 0" not in caplog.text
