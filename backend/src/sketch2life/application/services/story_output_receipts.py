"""G2 receipts: the backend's own decision about the story text that reaches the adult.

The worker's isolated classifier is untrusted input: it only ever returns a finished story or a
failure code. The backend therefore records (a) its hard-rule decision over every displayed line of
the story it received, bound to a versioned hash of exactly those lines, and (b) the worker's
refusal or UNKNOWN as a decision on the request hash, because no checked bytes came back. No text
is stored: only hashes and fixed codes.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from sketch2life.application.ports.safety_receipt import SafetyReceiptRepository
from sketch2life.application.services.safety_receipt_policy import (
    STORY_OUTPUT_POLICY,
    STORY_SAFETY_CHECKER_VERSION,
    versioned_decision_id,
)
from sketch2life.domain.safety_receipt import SafetyReceipt, SafetyVerdict
from sketch2life.domain.story_input_safety import hard_rule_categories

DISPLAYED_KIND = "STORY_DISPLAYED_TEXT"
REQUEST_KIND = "STORY_REQUEST"
DISPLAYED_HASH_FORMAT = STORY_OUTPUT_POLICY.hash_format
REQUEST_HASH_FORMAT = "sha256-hex-v1"
LEARNING_UNSAFE = "LEARNING_UNSAFE"
LEARNING_SAFETY_UNKNOWN = "LEARNING_SAFETY_UNKNOWN"
# Worker failure codes that are safety verdicts; every other failure code is not one.
WORKER_SAFETY_FAILURES = {
    LEARNING_UNSAFE: SafetyVerdict.UNSAFE,
    LEARNING_SAFETY_UNKNOWN: SafetyVerdict.UNKNOWN,
}


_SECTIONS = ("opening", "middle", "ending")


def _section_rank(key: str) -> tuple[int, str]:
    return (_SECTIONS.index(key) if key in _SECTIONS else len(_SECTIONS), key)


def displayed_fields(
    story: Mapping[str, Any], learning: Mapping[str, Any] | None
) -> list[tuple[str, str]]:
    """Every model-written string that can reach the user, with a stable field name."""
    fields: list[tuple[str, str]] = []

    def add(name: str, value: Any) -> None:
        if isinstance(value, str) and value.strip():
            fields.append((name, value))

    scenes = story.get("scenes") or []
    for index, scene in enumerate(scenes):
        add(f"scene.{index}.narration", scene.get("narration"))
    add("title", story.get("title"))
    for index, scene in enumerate(scenes):
        add(f"scene.{index}.title", scene.get("title"))
    sections = story.get("story") or {}
    # A fixed order: a stored story does not keep the order of its keys.
    for key in sorted(sections, key=_section_rank):
        add(f"story.{key}", sections[key])
    if learning:
        for index, row in enumerate(learning.get("scenes") or []):
            add(f"learning.scene.{index}.key_term", row.get("key_term"))
        for index, fact in enumerate(learning.get("facts") or []):
            add(f"learning.fact.{index}.text", fact.get("text"))
    return fields


def displayed_digest(fields: list[tuple[str, str]]) -> str:
    """Versioned framing: ordered field names and byte lengths, so boundaries cannot collide."""
    framed = bytearray(b"s2l.story-displayed.v1\n")
    for name, value in fields:
        name_bytes, value_bytes = name.encode("utf-8"), value.encode("utf-8")
        framed += b"%d:%b|%d:%b\n" % (len(name_bytes), name_bytes, len(value_bytes), value_bytes)
    return sha256(bytes(framed)).hexdigest()


def decide_displayed(
    story: Mapping[str, Any], learning: Mapping[str, Any] | None
) -> tuple[str, SafetyVerdict, str]:
    """The digest of the displayed text, the backend hard-rule verdict and its reason code."""
    fields = displayed_fields(story, learning)
    digest = displayed_digest(fields)
    if not fields:
        return digest, SafetyVerdict.UNKNOWN, "STORY_TEXT_EMPTY"
    if any(hard_rule_categories(value) for _, value in fields):
        return digest, SafetyVerdict.UNSAFE, LEARNING_UNSAFE
    return digest, SafetyVerdict.PASS, "PASS"


def require_current_checker(
    verdict: SafetyVerdict, reason_code: str, claimed: str | None
) -> tuple[SafetyVerdict, str]:
    """A PASS stands only for a story the current worker question judged, else it is UNKNOWN."""
    if verdict == SafetyVerdict.PASS and claimed != STORY_SAFETY_CHECKER_VERSION:
        return SafetyVerdict.UNKNOWN, LEARNING_SAFETY_UNKNOWN
    return verdict, reason_code


def prior_non_pass(
    repository: SafetyReceiptRepository, *, run_id: str, kind: str, digest: str
) -> SafetyVerdict | None:
    """The strictest earlier non-PASS verdict on the same bytes of this run, if any."""
    found = [
        item.verdict
        for item in repository.find_by_subject(
            run_id=run_id, subject_kind=kind, subject_sha256=digest
        )
        if item.gate == "G2" and item.verdict != SafetyVerdict.PASS
    ]
    if not found:
        return None
    return SafetyVerdict.UNSAFE if SafetyVerdict.UNSAFE in found else SafetyVerdict.UNKNOWN


def append_story_receipt(
    repository: SafetyReceiptRepository,
    *,
    run_id: str,
    attempt: str,
    kind: str,
    digest: str,
    verdict: SafetyVerdict,
    reason_code: str,
) -> None:
    """One immutable G2 row for one attempt; a retried write reuses the first timestamp."""
    rule_version = STORY_OUTPUT_POLICY.rule_version if kind == DISPLAYED_KIND else "1"
    legacy_id = str(uuid5(NAMESPACE_URL, f"s2l:g2:{run_id}:{attempt}:{kind}"))
    decision_id = versioned_decision_id(legacy_id, rule_version)
    existing = next(
        (
            item
            for item in repository.find_by_subject(
                run_id=run_id, subject_kind=kind, subject_sha256=digest
            )
            if item.decision_id == decision_id
        ),
        None,
    )
    repository.append_once(SafetyReceipt(
        receipt_id=decision_id, run_id=run_id, decision_id=decision_id, gate="G2",
        subject_kind=kind, subject_sha256=digest,
        hash_format=DISPLAYED_HASH_FORMAT if kind == DISPLAYED_KIND else REQUEST_HASH_FORMAT,
        checker_version="story-output-hard-rules-v1" if kind == DISPLAYED_KIND
        else STORY_SAFETY_CHECKER_VERSION,
        rule_id=STORY_OUTPUT_POLICY.rule_id if kind == DISPLAYED_KIND else "story-worker-claim",
        rule_version=rule_version,
        verdict=verdict, reason_code=reason_code,
        created_at=existing.created_at if existing else datetime.now(UTC),
    ))
