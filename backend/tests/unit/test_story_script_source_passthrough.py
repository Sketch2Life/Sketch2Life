"""The script choice of a confirmation reaches the repository through the service."""

from __future__ import annotations

import pytest

from sketch2life.application.services.parent_story_runs import ParentStoryRunService


class _Repository:
    def __init__(self) -> None:
        self.calls: dict[str, dict] = {}

    def confirm_context(self, **kwargs):
        self.calls["context"] = kwargs

    def confirm_subject(self, **kwargs):
        self.calls["subject"] = kwargs


@pytest.mark.parametrize("choice", [None, "AI", "READY"])
def test_both_confirmations_hand_on_the_script_choice(choice: str | None) -> None:
    repository = _Repository()
    service = ParentStoryRunService.__new__(ParentStoryRunService)
    service._repository = repository

    service.confirm_context(
        principal=None, run_id="run", expected_context_revision=1,
        expected_context_snapshot_sha256="0" * 64, idempotency_key="key", script_source=choice,
    )
    service.confirm_subject(
        principal=None, run_id="run", expected_understanding_revision=1,
        confirmed_subject="con mèo", idempotency_key="key", script_source=choice,
    )

    assert repository.calls["context"]["script_source"] == choice
    assert repository.calls["subject"]["script_source"] == choice
