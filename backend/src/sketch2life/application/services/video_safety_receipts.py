"""Receipts of the video gates: G3 (backgrounds and props) and G4 (the final video).

Hashes and fixed codes only. Every answer of the model gets fresh rows;
``domain.safety_receipt.picture_decision`` reads them: UNSAFE stays for the run, and one UNKNOWN
may be replaced by the one re-check.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

from sketch2life.application.ports.safety_receipt import SafetyReceiptRepository
from sketch2life.application.services.safety_receipt_policy import (
    DRAWN_TEXT_POLICY,
    VIDEO_ASSET_POLICY,
)
from sketch2life.application.services.video_frame_sampling import TEXT_FREE_FRAME_POLICY_VERSION
from sketch2life.domain.safety_receipt import (
    PictureDecision,
    SafetyReceipt,
    SafetyVerdict,
    picture_decision,
)

PICTURE_CHECKER = "video_assets_safety_v1"
ASSET_KIND = "ASSET_BYTES"
FINAL_VIDEO_KIND = "FINAL_VIDEO"
FINAL_VIDEO_HASH_FORMAT = "sha256-bytes-v1"


def append_asset_receipts(
    repository: SafetyReceiptRepository,
    *,
    run_id: str,
    verdicts: Sequence[tuple[str, str]],
) -> None:
    """One G3 row for every ``(sha256, verdict)``, in the caller's transaction."""

    now = datetime.now(UTC)
    for digest, verdict in verdicts:
        _append(
            repository, run_id=run_id, gate="G3", kind=ASSET_KIND, digest=digest,
            hash_format=VIDEO_ASSET_POLICY.hash_format, rule_id=VIDEO_ASSET_POLICY.rule_id,
            rule_version=VIDEO_ASSET_POLICY.rule_version,
            verdict=SafetyVerdict(verdict), now=now,
        )


def append_final_video_receipt(
    repository: SafetyReceiptRepository,
    *,
    run_id: str,
    mp4_sha256: str,
    verdict: str,
    policy_version: str,
    grid_png: bytes,
    grid: int = 1,
    text_free_grid_png: bytes | None = None,
) -> None:
    """The G4 check of one frame grid (``grid`` counts from 1), bound to the MP4 the backend
    hashed, with the sampling policy."""

    _append(
        repository, run_id=run_id, gate="G4", kind=FINAL_VIDEO_KIND, digest=mp4_sha256,
        hash_format=FINAL_VIDEO_HASH_FORMAT, rule_id=frame_rule(grid),
        rule_version=frame_rule_version(policy_version, grid_png, text_free_grid_png),
        verdict=SafetyVerdict(verdict), now=datetime.now(UTC),
    )


def append_drawn_text_receipt(
    repository: SafetyReceiptRepository, *, run_id: str, digest: str,
) -> None:
    _append(
        repository, run_id=run_id, gate="G4", kind="DRAWN_TEXT", digest=digest,
        hash_format=DRAWN_TEXT_POLICY.hash_format, rule_id=DRAWN_TEXT_POLICY.rule_id,
        rule_version=DRAWN_TEXT_POLICY.rule_version, verdict=SafetyVerdict.PASS,
        now=datetime.now(UTC), checker_version="drawn-text-check-v1",
    )


def frame_rule(grid: int) -> str:
    return f"video-frames-grid-{grid}"


def frame_rule_version(
    policy_version: str, grid_png: bytes, text_free_grid_png: bytes | None = None,
) -> str:
    if (policy_version == TEXT_FREE_FRAME_POLICY_VERSION) != (text_free_grid_png is not None):
        raise ValueError("G4_FRAME_POLICY_GRID_MISMATCH")
    digest = sha256(grid_png)
    if text_free_grid_png is not None:
        # Hash two fixed-length digests in order to fit rule_version's 128-character column.
        digest = sha256(digest.digest() + sha256(text_free_grid_png).digest())
    return f"{policy_version}:{digest.hexdigest()}"


def frame_grid_decision(
    receipts: Sequence[SafetyReceipt],
    *,
    grid: int,
    binding: str,
    revoked_checkers: Collection[str] = (),
) -> PictureDecision:
    """Read G4 receipts for one run and MP4 with a retry budget per grid number."""

    rule = frame_rule(grid)
    paired_prefix = f"{TEXT_FREE_FRAME_POLICY_VERSION}:"
    paired = binding.startswith(paired_prefix)
    return picture_decision(
        [
            item
            for item in receipts
            if item.verdict == SafetyVerdict.UNSAFE
            or (
                item.rule_id == rule
                and (
                    item.rule_version == binding
                    or (
                        item.verdict == SafetyVerdict.UNKNOWN
                        and item.rule_version.startswith(paired_prefix) == paired
                    )
                )
            )
        ],
        revoked_checkers,
    )


def _append(
    repository: SafetyReceiptRepository,
    *,
    run_id: str,
    gate: str,
    kind: str,
    digest: str,
    hash_format: str,
    rule_id: str,
    rule_version: str,
    verdict: SafetyVerdict,
    now: datetime,
    checker_version: str = PICTURE_CHECKER,
) -> None:
    decision_id = str(uuid4())
    reason = "PASS" if verdict == SafetyVerdict.PASS else f"{gate}_{verdict.value}"
    repository.append_once(SafetyReceipt(
        receipt_id=decision_id, run_id=run_id, decision_id=decision_id, gate=gate,
        subject_kind=kind, subject_sha256=digest, hash_format=hash_format,
        checker_version=checker_version, rule_id=rule_id, rule_version=rule_version,
        verdict=verdict, reason_code=reason, created_at=now,
    ))


__all__ = [
    "ASSET_KIND",
    "FINAL_VIDEO_KIND",
    "PICTURE_CHECKER",
    "append_asset_receipts",
    "append_final_video_receipt",
    "frame_grid_decision",
    "frame_rule",
    "frame_rule_version",
]
