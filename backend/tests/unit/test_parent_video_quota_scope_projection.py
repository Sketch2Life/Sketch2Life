"""The SQL video record keeps authorization and commercial owner references separate."""

from sketch2life.infrastructure.story_video.repository import _RECORD_QUERY, _to_record


def test_generation_projects_the_parent_account_without_replacing_the_story_owner() -> None:
    row = {
        "video_generation_id": "generation-1",
        "story_run_id": "run-1",
        "owner_scope_kind": "PARENT_ACCOUNT",
        "owner_scope_ref": "a" * 64,
        "parent_account_id": "parent-account-1",
        "teacher_account_id": None,
        "state": "ADMISSION_PENDING",
        "generation_kind": "INITIAL",
        "generation_no": None,
        "job_ref": None,
        "request_idempotency_key_hash": "b" * 64,
        "request_fingerprint_sha256": "c" * 64,
        "target_script_hash": "d" * 64,
        "story_revision_id": "revision-1",
        "story_review_id": "review-1",
        "quality_reason_code": None,
        "compute_reservation_ref": None,
        "compute_released_at": None,
        "billing_quota_usage_ref": None,
        "safe_failure_code": None,
        "started_at": None,
        "generation_revision": 1,
        "current_run_state": "VIDEO_ADMISSION_PENDING",
        "current_run_revision": 4,
    }
    record = _to_record(row)
    assert record.scope_ref == "a" * 64
    assert record.parent_account_id == "parent-account-1"
    assert "parent_account_id" in _RECORD_QUERY.selected_columns
