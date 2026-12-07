import hashlib
import logging

import pytest

from sketch2life.application.ports.parent_story_inputs import (
    DrawingAnalysisFailure,
    StoryGenerationOutcomeUnknown,
)
from sketch2life.infrastructure.story_inputs import step_timing
from sketch2life.infrastructure.story_inputs.step_timing import StepTiming


def test_steps_share_reference_and_log_only_safe_fields(caplog: pytest.LogCaptureFixture) -> None:
    run_id = "private-run-id"
    with caplog.at_level(logging.INFO, logger="sketch2life.api"):
        with StepTiming("drawing_analysis", run_id):
            pass
        with StepTiming("story_generation", run_id):
            pass
    reference = hashlib.sha256(run_id.encode()).hexdigest()[:12]
    assert len(caplog.records) == 2
    for record, step in zip(caplog.records, ("drawing_analysis", "story_generation"), strict=True):
        fields = record.getMessage().split()
        assert fields[:4] == [
            "story_step", f"step={step}", f"request_ref={reference}", "outcome=OK"
        ]
        assert int(fields[4].removeprefix("duration_ms=")) >= 0
        assert run_id not in record.getMessage()


@pytest.mark.parametrize(
    ("error", "outcome"),
    [
        (DrawingAnalysisFailure("PRIVATE_TEXT"), "FAILED"),
        (StoryGenerationOutcomeUnknown(), "UNKNOWN"),
    ],
)
def test_failure_is_reraised_without_logging_details(
    caplog: pytest.LogCaptureFixture, error: Exception, outcome: str
) -> None:
    with (
        caplog.at_level(logging.INFO, logger="sketch2life.api"),
        pytest.raises(type(error)) as raised,
        StepTiming("drawing_analysis", "run"),
    ):
        raise error
    assert raised.value is error
    assert f"outcome={outcome}" in caplog.text
    assert "PRIVATE_TEXT" not in caplog.text


def test_broken_logger_cannot_change_result(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: object, **kwargs: object) -> None:
        raise RuntimeError("logger broken")

    monkeypatch.setattr(step_timing._LOGGER, "info", broken)
    with StepTiming("story_generation", "run"):
        pass
    error = ValueError("original")
    with pytest.raises(ValueError) as raised, StepTiming("story_generation", "run"):
        raise error
    assert raised.value is error
