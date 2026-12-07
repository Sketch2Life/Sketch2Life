"""Synthetic activity selections for parent story integration fixtures."""

import hashlib
from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import select

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.infrastructure.persistence.parent_story_repository import _sha256_json
from sketch2life.infrastructure.story_run_lite import tables as story_tables
from sketch2life.infrastructure.uploads.resolvers import parent_scope_ref


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def append_activity_selection(
    db: Any,
    principal: VerifiedPrincipal,
    run_id: str,
    *,
    key: str,
    selection_no: int,
    created_at: datetime,
    activity_snapshot: dict[str, Any] | None = None,
    activity_snapshot_sha256: str | None = None,
) -> tuple[int, dict[str, Any]]:
    actor_scope_ref = parent_scope_ref(principal)
    activity_ref = {
        "lesson_id": str(uuid4()),
        "version_id": str(uuid4()),
        "content_sha256": "f" * 64,
        "activity_index": 0,
    }
    snapshot = activity_snapshot or {
        "schema": "sketch2life.parent-activity-pin.v1",
        "activity_ref": activity_ref,
        "title": "Synthetic plant activity",
        "objective": "Notice leaves",
        "materials_text": "",
        "preparation_text": "",
        "instructions_text": "Look closely",
        "observation_notes": "",
        "safety_notes": "Adult supervision",
        "activity_kind": "outdoor",
        "source": "PUBLIC",
        "lesson_title": "Synthetic lesson",
        "lesson_topic": "Synthetic topic",
        "selected_at": created_at.isoformat(),
    }
    if activity_snapshot is not None:
        activity_ref = dict(activity_snapshot["activity_ref"])
    run = db.execute(
        select(story_tables.story_runs).where(story_tables.story_runs.c.run_id == run_id)
    ).mappings().one()
    understanding_revision = int(run["understanding_revision"])
    expected_revision = int(run["revision"])
    receipt_id = str(uuid4())
    new_version = int(run["version"]) + 1
    key_hash = sha(key.encode("utf-8"))
    fingerprint = _sha256_json(
        {"expected_revision": expected_revision, "activity_ref": activity_ref}
    )
    db.execute(
        story_tables.story_command_receipts.insert().values(
            receipt_id=receipt_id,
            actor_scope_kind="PARENT_ACCOUNT",
            actor_scope_ref=actor_scope_ref,
            operation="SELECT_ACTIVITY",
            idempotency_scope_kind="STORY_RUN",
            idempotency_scope_ref=run_id,
            idempotency_key_sha256=key_hash,
            request_fingerprint_sha256=fingerprint,
            state="FINAL",
            response_status=200,
            response_resource_version=new_version,
            response_body={
                "selection_no": selection_no,
                "activity_ref": activity_ref,
                "understanding_revision": understanding_revision,
            },
            resource_ref=run_id,
            resource_version=new_version,
            state_version=1,
            created_at=created_at,
            finalized_at=created_at,
        )
    )
    db.execute(
        story_tables.activity_selections.insert().values(
            selection_id=str(uuid4()),
            run_id=run_id,
            selection_no=selection_no,
            target_understanding_revision=understanding_revision,
            source_kind="LESSON_ACTIVITY",
            lesson_id=activity_ref["lesson_id"],
            version_id=activity_ref["version_id"],
            content_sha256=activity_ref["content_sha256"],
            activity_index=activity_ref["activity_index"],
            activity_snapshot=snapshot,
            activity_snapshot_sha256=(
                activity_snapshot_sha256 or _sha256_json(snapshot)
            ),
            command_receipt_id=receipt_id,
            actor_scope_kind="PARENT_ACCOUNT",
            actor_scope_ref=actor_scope_ref,
            created_at=created_at,
        )
    )
    return expected_revision, activity_ref

