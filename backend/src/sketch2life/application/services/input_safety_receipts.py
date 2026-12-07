"""Build content-free, idempotent receipts for backend input decisions."""

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from sketch2life.application.ports.parent_story_inputs import DrawingCheckEvidence
from sketch2life.application.ports.parent_story_runs import ParentStoryRunError
from sketch2life.application.ports.safety_receipt import SafetyReceiptRepository
from sketch2life.application.services.safety_receipt_policy import (
    DRAWING_INPUT_POLICY,
    STORY_INPUT_POLICY,
    versioned_decision_id,
)
from sketch2life.domain.safety_receipt import SafetyReceipt, SafetyVerdict, strictest_verdict


def context_texts(context: Mapping[str, Any]) -> tuple[str, ...]:
    """The nonempty texts of a confirmed context snapshot, as its G0 receipts hash them."""
    fields = ("topic", "interests_summary", "adult_confirmed_idea", "intended_drawing_subject",
              "teacher_direction", "activity_title")
    values = [context.get(field) for field in fields]
    entries = context.get("selected_entries")
    if isinstance(entries, list):
        values += [entry.get("text") for entry in entries if isinstance(entry, Mapping)]
    objectives = context.get("objectives")
    if isinstance(objectives, list):
        values += objectives
    return tuple(value for value in values if isinstance(value, str) and value.strip())


def append_text_receipts(
    repository: SafetyReceiptRepository, *, run_id: str, attempt: str,
    texts: tuple[object, ...], verdict: SafetyVerdict, reason_code: str,
) -> None:
    """Record each nonempty checked field in the caller's transaction."""
    subjects = [
        (ordinal, sha256(value.encode("utf-8")).hexdigest())
        for ordinal, value in enumerate(texts)
        if isinstance(value, str) and value.strip()
    ]
    prior_by_subject = {
        digest: repository.find_by_subject(
            run_id=run_id, subject_kind="STORY_TEXT", subject_sha256=digest
        )
        for _, digest in subjects
    }
    prior = [item for receipts in prior_by_subject.values() for item in receipts]
    if verdict == SafetyVerdict.PASS and prior:
        effective = strictest_verdict([verdict, *(item.verdict for item in prior)])
        if effective != SafetyVerdict.PASS:
            code = "STORY_INPUT_PRIVATE_DATA" if any(
                item.reason_code == "STORY_INPUT_PRIVATE_DATA" for item in prior
            ) else "STORY_INPUT_UNSAFE"
            raise ParentStoryRunError(422, code)
    for ordinal, digest in subjects:
        legacy_id = str(uuid5(NAMESPACE_URL, f"s2l:g0:{run_id}:{attempt}:{ordinal}"))
        decision_id = versioned_decision_id(legacy_id, STORY_INPUT_POLICY.rule_version)
        existing = next(
            (item for item in prior_by_subject[digest] if item.decision_id == decision_id), None
        )
        receipt = SafetyReceipt(
            receipt_id=decision_id, run_id=run_id, decision_id=decision_id, gate="G0",
            subject_kind="STORY_TEXT", subject_sha256=digest,
            hash_format=STORY_INPUT_POLICY.hash_format, checker_version="hard-rules-v1",
            rule_id=STORY_INPUT_POLICY.rule_id, rule_version=STORY_INPUT_POLICY.rule_version,
            verdict=verdict, reason_code=reason_code,
            created_at=existing.created_at if existing else datetime.now(UTC),
        )
        repository.append_once(receipt)


_G1_KINDS = ("DRAWING_MODEL_INPUT", "DRAWING_UPLOAD")


def _g1_hashes(evidence: DrawingCheckEvidence) -> dict[str, str]:
    return {"DRAWING_MODEL_INPUT": evidence.model_input_sha256,
            "DRAWING_UPLOAD": evidence.upload_sha256}


def drawing_prior_refusal(
    repository: SafetyReceiptRepository, *, run_id: str, evidence: DrawingCheckEvidence
) -> str | None:
    """The reason code of an earlier non-PASS decision on the same bytes (strictest wins)."""
    if evidence.verdict != SafetyVerdict.PASS:
        return None
    worst: tuple[SafetyVerdict, str] | None = None
    for kind, digest in _g1_hashes(evidence).items():
        for item in repository.find_by_subject(
            run_id=run_id, subject_kind=kind, subject_sha256=digest
        ):
            if item.gate != "G1" or item.verdict == SafetyVerdict.PASS:
                continue
            if worst is None or item.verdict == SafetyVerdict.UNSAFE and worst[0] != item.verdict:
                worst = (item.verdict, item.reason_code)
    return None if worst is None else worst[1]


def append_drawing_receipts(
    repository: SafetyReceiptRepository, *, run_id: str, evidence: DrawingCheckEvidence
) -> None:
    """Record one G1 decision as two rows of one group: the exact model input and the upload.

    Both rows share the attempt, the verdict, the reason and one timestamp; no pixels or text.
    """
    existing_at: datetime | None = None
    rows = []
    for kind, digest in _g1_hashes(evidence).items():
        legacy_id = str(uuid5(NAMESPACE_URL, f"s2l:g1:{run_id}:{evidence.attempt_id}:{kind}"))
        decision_id = versioned_decision_id(legacy_id, DRAWING_INPUT_POLICY.rule_version)
        prior = next(
            (r for r in repository.find_by_subject(
                run_id=run_id, subject_kind=kind, subject_sha256=digest)
             if r.decision_id == decision_id),
            None,
        )
        if prior is not None:
            existing_at = prior.created_at
        rows.append((kind, digest, decision_id))
    created_at = existing_at or datetime.now(UTC)
    for kind, digest, decision_id in rows:
        repository.append_once(SafetyReceipt(
            receipt_id=decision_id, run_id=run_id, decision_id=decision_id, gate="G1",
            subject_kind=kind, subject_sha256=digest, hash_format=DRAWING_INPUT_POLICY.hash_format,
            checker_version=evidence.checker_version, rule_id=DRAWING_INPUT_POLICY.rule_id,
            rule_version=DRAWING_INPUT_POLICY.rule_version,
            verdict=SafetyVerdict(evidence.verdict), reason_code=evidence.reason_code,
            created_at=created_at,
        ))
