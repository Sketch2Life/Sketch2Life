"""Backend check of a worker-declared video manifest against the receipts the backend holds (G4).

Every declared input hash must have eligible PASS evidence for its run, gate, subject kind and
current backend policy. The verifier also checks the manifest structure, required inputs and MP4
digest. The result carries fixed codes only. A worker declaration alone cannot establish which
inputs it actually used.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from hashlib import sha256

from sketch2life.application.ports.safety_receipt import SafetyReceiptRepository
from sketch2life.application.services.safety_receipt_policy import MANIFEST_INPUT_POLICIES
from sketch2life.application.services.video_safety_receipts import (
    FINAL_VIDEO_KIND,
    frame_grid_decision,
)
from sketch2life.domain.safety_receipt import SafetyReceipt, SafetyVerdict, picture_decision
from sketch2life.domain.video_manifest import (
    ASSET_OMITTED,
    DUPLICATE_ORDINAL,
    FRAME_GRID_MISSING,
    INPUT_KINDS,
    MANIFEST_VERSION,
    MP4_HASH_MISMATCH,
    MP4_MISSING,
    OUTPUT_KINDS,
    OUTPUT_UNDECLARED,
    RECEIPT_FOR_KIND,
    RECEIPT_NOT_PASS,
    RECEIPT_POLICY_MISMATCH,
    RECEIPT_REVOKED,
    REQUIRED_KINDS,
    RUN_MISMATCH,
    SECTION_OMITTED,
    UNKNOWN_HASH,
    VERSION_UNSUPPORTED,
    ExpectedInputs,
    ManifestDecision,
    ManifestKind,
    VideoManifest,
)


def verify_video_manifest(
    manifest: VideoManifest,
    *,
    run_id: str,
    generation_id: str,
    expected: ExpectedInputs,
    receipts: SafetyReceiptRepository,
    mp4_bytes: bytes,
    revoked_checkers: Collection[str] = (),
    require_drawn_text: bool = False,
    final_frame_bindings: Sequence[str] | None = None,
) -> ManifestDecision:
    reasons: list[str] = []

    def block(code: str) -> None:
        if code not in reasons:
            reasons.append(code)

    if manifest.version != MANIFEST_VERSION:
        block(VERSION_UNSUPPORTED)
    if manifest.run_id != run_id or manifest.generation_id != generation_id:
        block(RUN_MISMATCH)

    if manifest.frame_grids != expected.frame_grids:
        block(FRAME_GRID_MISSING)

    if REQUIRED_KINDS.difference(manifest.sections):
        block(SECTION_OMITTED)
    if (require_drawn_text or ManifestKind.DRAWN_TEXT in manifest.sections) and len(
        manifest.sections.get(ManifestKind.DRAWN_TEXT, ())
    ) != 1:
        block(OUTPUT_UNDECLARED)
    for entries in manifest.sections.values():
        ordinals = [entry.ordinal for entry in entries]
        if len(set(ordinals)) != len(ordinals):
            block(DUPLICATE_ORDINAL)

    declared = {
        kind: {entry.sha256 for entry in manifest.sections.get(kind, ())} for kind in ManifestKind
    }
    # Inputs the backend knows about must all be accounted for; nothing may be dropped.
    if expected.artwork_sha256 not in declared[ManifestKind.ARTWORK]:
        block(ASSET_OMITTED)
    if expected.story_text_sha256 not in declared[ManifestKind.STORY_TEXT]:
        block(ASSET_OMITTED)
    if any(item not in declared[ManifestKind.G0_INPUT] for item in expected.g0_input_sha256s):
        block(ASSET_OMITTED)
    for kind in OUTPUT_KINDS:
        if kind is not ManifestKind.NARRATION_AUDIO and not manifest.sections.get(kind):
            block(OUTPUT_UNDECLARED)  # narration text and captions always exist

    revoked = frozenset(revoked_checkers)
    for kind in INPUT_KINDS:
        gate, subject_kind = RECEIPT_FOR_KIND[kind]
        policy = MANIFEST_INPUT_POLICIES[(gate, subject_kind)]
        for entry in manifest.sections.get(kind, ()):
            found = [
                item
                for item in receipts.find_by_subject(
                    run_id=run_id, subject_kind=subject_kind, subject_sha256=entry.sha256
                )
                if item.gate == gate
            ]
            if not found:
                block(UNKNOWN_HASH)
                continue

            current = policy.filter_history(found)
            if gate == "G3":
                reason = _picture_receipt_reason(found, current, revoked)
                if reason is not None:
                    block(reason)
            elif any(item.verdict != SafetyVerdict.PASS for item in current):
                block(RECEIPT_NOT_PASS)  # strictest wins: one refusal outweighs any PASS
            elif not current:
                block(RECEIPT_POLICY_MISMATCH)
            elif all(item.checker_version in revoked for item in current):
                block(RECEIPT_REVOKED)

    mp4_digest = sha256(mp4_bytes).hexdigest() if mp4_bytes else None
    final = manifest.sections.get(ManifestKind.FINAL_MP4, ())
    if mp4_digest is None or len(final) != 1:
        block(MP4_MISSING)
    elif final[0].sha256 != mp4_digest:
        block(MP4_HASH_MISMATCH)

    if final_frame_bindings is not None:
        if len(final_frame_bindings) != expected.frame_grids or not final_frame_bindings:
            block(FRAME_GRID_MISSING)
        elif mp4_digest is not None:
            found = [
                item for item in receipts.find_by_subject(
                    run_id=run_id, subject_kind=FINAL_VIDEO_KIND, subject_sha256=mp4_digest,
                ) if item.gate == "G4"
            ]
            for grid, binding in enumerate(final_frame_bindings, start=1):
                if frame_grid_decision(
                    found, grid=grid, binding=binding, revoked_checkers=revoked,
                ).verdict != SafetyVerdict.PASS:
                    block(RECEIPT_NOT_PASS)

    return ManifestDecision(not reasons, tuple(reasons), mp4_digest)


def _picture_receipt_reason(
    found: Sequence[SafetyReceipt], current: Sequence[SafetyReceipt], revoked: Collection[str]
) -> str | None:
    # Keep picture retry ordering and refusals when identifying what blocked the PASS.
    if picture_decision(current, revoked).verdict == SafetyVerdict.PASS:
        return None
    if picture_decision(current).verdict == SafetyVerdict.PASS:
        return RECEIPT_REVOKED
    if len(current) < len(found) and (
        picture_decision(found, revoked).verdict == SafetyVerdict.PASS
        or picture_decision(found).verdict == SafetyVerdict.PASS
    ):
        return RECEIPT_POLICY_MISMATCH
    return RECEIPT_NOT_PASS
