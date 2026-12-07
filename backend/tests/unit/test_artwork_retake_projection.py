from typing import get_args

import pytest

from sketch2life.contracts.schemas.parent_story_runs import ParentStoryRunStateV1
from sketch2life.infrastructure.persistence.parent_story_repository import (
    SqlParentStoryRunRepository,
)


@pytest.mark.parametrize("state", get_args(ParentStoryRunStateV1))
@pytest.mark.parametrize("count", [0, 1, 2])
@pytest.mark.parametrize("retryable", [False, True])
@pytest.mark.parametrize("job_state", ["FAILED", "QUEUED"])
def test_slot_and_projection_matrix(state, count, retryable, job_state):
    run = {"run_state": state, "job_state": job_state, "retryable": retryable,
           "occurrence_ref": "occ"}
    attached = [str(i) for i in range(count)]
    expected = None
    if state == "INPUT_PROCESSING" and count == 0:
        expected = "FIRST"
    elif count == 1 and (state in {"INPUT_REVIEW", "SUBJECT_REVIEW"} or
                         (state == "INPUT_PROCESSING" and job_state == "FAILED" and retryable)):
        expected = "RETAKE"
    assert SqlParentStoryRunRepository._artwork_slot_or_none(run, attached) == expected
    projected = True if expected == "RETAKE" else False if count == 2 else None
    project = SqlParentStoryRunRepository._artwork_retake_available
    assert project(run, attached, is_teacher=False) is projected
    assert project(run, attached, is_teacher=True) is projected
    assert project({**run, "occurrence_ref": None}, attached, is_teacher=True) is None
