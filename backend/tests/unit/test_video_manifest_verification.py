"""G4 first step: the backend refuses a worker manifest it cannot account for."""

from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

import pytest

from sketch2life.application.services.video_manifest_verification import verify_video_manifest
from sketch2life.domain.safety_receipt import SafetyReceipt, SafetyVerdict
from sketch2life.domain.video_manifest import (
    MANIFEST_VERSION,
    ExpectedInputs,
    ManifestEntry,
    ManifestKind,
    VideoManifest,
)
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    InMemorySafetyReceiptRepository,
)

RUN = "22222222-2222-4222-8222-222222222222"
GEN = "33333333-3333-4333-8333-333333333333"
MP4 = b"\x00\x00\x00\x18ftypmp42 final video bytes"


def _h(text: str) -> str:
    return sha256(text.encode()).hexdigest()


ARTWORK, STORY, IDEA, BG, PROP = (_h(x) for x in ("art", "story", "idea", "bg", "prop"))
INPUTS = (
    ("G0", "STORY_TEXT", IDEA),
    ("G1", "DRAWING_UPLOAD", ARTWORK),
    ("G2", "STORY_DISPLAYED_TEXT", STORY),
    ("G3", "ASSET_BYTES", BG),
    ("G3", "ASSET_BYTES", PROP),
)
RULES = {
    "G0": ("story-input", "utf8-v1"),
    "G1": ("drawing-input", "sha256-bytes-v1"),
    "G2": ("story-output", "story-displayed-v1"),
    "G3": ("video-asset", "composed-rgba-v1"),
    "G4": ("video-drawn-text", "drawn-text-v1"),
}


def _receipt(
    store: InMemorySafetyReceiptRepository, gate: str, kind: str, digest: str, *,
    verdict: SafetyVerdict = SafetyVerdict.PASS, checker: str = "checker-v1", run: str = RUN,
    rule_id: str | None = None, rule_version: str | None = None, hash_format: str | None = None,
) -> None:
    decision = str(uuid4())
    current_rule, current_format = RULES[gate]
    store.append_once(SafetyReceipt(
        receipt_id=decision, run_id=run, decision_id=decision, gate=gate, subject_kind=kind,
        subject_sha256=digest, hash_format=hash_format or current_format, checker_version=checker,
        rule_id=rule_id or current_rule,
        rule_version=rule_version or ("2" if gate == "G2" else "1"), verdict=verdict,
        reason_code="PASS",
        created_at=datetime.now(UTC),
    ))


@pytest.fixture
def store() -> InMemorySafetyReceiptRepository:
    receipts = InMemorySafetyReceiptRepository()
    for entry in INPUTS:
        _receipt(receipts, *entry)
    return receipts


def _manifest(**changes: object) -> VideoManifest:
    sections: dict[ManifestKind, tuple[ManifestEntry, ...]] = {
        ManifestKind.ARTWORK: (ManifestEntry(0, ARTWORK),),
        ManifestKind.G0_INPUT: (ManifestEntry(0, IDEA),),
        ManifestKind.STORY_TEXT: (ManifestEntry(0, STORY),),
        ManifestKind.BACKGROUND: (ManifestEntry(0, BG),),
        ManifestKind.PROP: (ManifestEntry(0, PROP),),
        ManifestKind.NARRATION_TEXT: (ManifestEntry(0, _h("narration")),),
        ManifestKind.NARRATION_AUDIO: (ManifestEntry(0, _h("audio")),),
        ManifestKind.CAPTIONS: (ManifestEntry(0, _h("captions")),),
        ManifestKind.FINAL_MP4: (ManifestEntry(0, sha256(MP4).hexdigest()),),
    }
    sections.update(changes.pop("sections", {}))  # type: ignore[arg-type]
    values: dict[str, object] = {
        "version": MANIFEST_VERSION, "run_id": RUN, "generation_id": GEN, "sections": sections,
    }
    values.update(changes)
    return VideoManifest(**values)  # type: ignore[arg-type]


EXPECTED = ExpectedInputs(artwork_sha256=ARTWORK, story_text_sha256=STORY, g0_input_sha256s=(IDEA,))


def _verify(manifest: VideoManifest, store: InMemorySafetyReceiptRepository, **kwargs: object):
    options: dict[str, object] = {
        "run_id": RUN, "generation_id": GEN, "expected": EXPECTED, "receipts": store,
        "mp4_bytes": MP4,
    }
    options.update(kwargs)
    return verify_video_manifest(manifest, **options)  # type: ignore[arg-type]


def test_drawn_text_requires_one_hash_with_a_current_nonrevoked_receipt(store) -> None:
    drawn = _h("drawn text")
    manifest = _manifest(sections={ManifestKind.DRAWN_TEXT: (ManifestEntry(0, drawn),)})
    missing = _verify(_manifest(), store, require_drawn_text=True)
    assert missing.reasons == ("MANIFEST_OUTPUT_UNDECLARED",)
    assert _verify(manifest, store, require_drawn_text=True).reasons == ("MANIFEST_UNKNOWN_HASH",)
    _receipt(store, "G4", "DRAWN_TEXT", drawn, rule_version="0")
    old = _verify(manifest, store, require_drawn_text=True)
    assert old.reasons == ("MANIFEST_RECEIPT_POLICY_MISMATCH",)
    _receipt(store, "G4", "DRAWN_TEXT", drawn, checker="current")
    assert _verify(manifest, store, require_drawn_text=True).ok
    revoked = _verify(manifest, store, require_drawn_text=True, revoked_checkers={"current"})
    assert revoked.reasons == ("MANIFEST_RECEIPT_REVOKED",)


def test_a_complete_manifest_with_matching_receipts_passes_and_returns_the_backend_mp4_hash(
    store: InMemorySafetyReceiptRepository,
) -> None:
    decision = _verify(_manifest(), store)
    assert decision.ok and decision.reasons == ()
    assert decision.mp4_sha256 == sha256(MP4).hexdigest()


@pytest.mark.parametrize("target", INPUTS, ids=["g0", "g1", "g2", "background", "prop"])
@pytest.mark.parametrize("binding", [
    {"rule_id": "legacy-rule"}, {"rule_version": "0"}, {"hash_format": "legacy-hash"},
], ids=["rule-id", "rule-version", "hash-format"])
def test_each_input_needs_a_current_policy_pass(target, binding) -> None:
    receipts = InMemorySafetyReceiptRepository()
    for entry in INPUTS:
        _receipt(receipts, *entry, **(binding if entry == target else {}))

    assert _verify(_manifest(), receipts).reasons == ("MANIFEST_RECEIPT_POLICY_MISMATCH",)

    _receipt(receipts, *target, checker="current-checker")
    assert _verify(_manifest(), receipts).ok
    assert _verify(_manifest(), receipts, revoked_checkers={"current-checker"}).reasons == (
        "MANIFEST_RECEIPT_REVOKED",
    )


@pytest.mark.parametrize("target", INPUTS, ids=["g0", "g1", "g2", "background", "prop"])
def test_old_policy_refusals_still_win(store: InMemorySafetyReceiptRepository, target) -> None:
    verdict = SafetyVerdict.UNSAFE if target[0] == "G3" else SafetyVerdict.UNKNOWN
    _receipt(store, *target, verdict=verdict, rule_version="0", checker="withdrawn")

    assert _verify(_manifest(), store, revoked_checkers={"withdrawn"}).reasons == (
        "MANIFEST_RECEIPT_NOT_PASS",
    )


def test_an_explicitly_empty_asset_list_is_accepted(store: InMemorySafetyReceiptRepository) -> None:
    decision = _verify(_manifest(sections={ManifestKind.PROP: ()}), store)
    assert decision.ok


def test_an_omitted_section_is_not_the_same_as_an_empty_one(
    store: InMemorySafetyReceiptRepository,
) -> None:
    manifest = _manifest()
    sections = dict(manifest.sections)
    del sections[ManifestKind.PROP]
    decision = _verify(
        VideoManifest(manifest.version, manifest.run_id, manifest.generation_id, sections), store
    )
    assert not decision.ok and "MANIFEST_SECTION_OMITTED" in decision.reasons


def test_a_hash_without_a_receipt_is_blocked(store: InMemorySafetyReceiptRepository) -> None:
    forged = _h("substituted background")
    decision = _verify(_manifest(sections={ManifestKind.BACKGROUND: (ManifestEntry(0, forged),)}),
                       store)
    assert decision.reasons == ("MANIFEST_UNKNOWN_HASH",)


def test_a_receipt_of_another_run_or_gate_does_not_count(
    store: InMemorySafetyReceiptRepository,
) -> None:
    other = _h("other run bg")
    _receipt(store, "G3", "ASSET_BYTES", other, run="99999999-9999-4999-8999-999999999999")
    _receipt(store, "G0", "STORY_TEXT", _h("wrong gate bg"))  # right hash, wrong gate and kind
    for digest in (other, _h("wrong gate bg")):
        decision = _verify(
            _manifest(sections={ManifestKind.BACKGROUND: (ManifestEntry(0, digest),)}), store
        )
        assert "MANIFEST_UNKNOWN_HASH" in decision.reasons


def test_an_omitted_asset_the_backend_knows_about_is_blocked(
    store: InMemorySafetyReceiptRepository,
) -> None:
    for kind in (ManifestKind.ARTWORK, ManifestKind.STORY_TEXT, ManifestKind.G0_INPUT):
        decision = _verify(_manifest(sections={kind: ()}), store)
        assert decision.reasons == ("MANIFEST_ASSET_OMITTED",), kind


def test_a_tampered_artwork_hash_is_blocked_twice_over(
    store: InMemorySafetyReceiptRepository,
) -> None:
    decision = _verify(
        _manifest(sections={ManifestKind.ARTWORK: (ManifestEntry(0, _h("tampered")),)}), store
    )
    assert set(decision.reasons) == {"MANIFEST_ASSET_OMITTED", "MANIFEST_UNKNOWN_HASH"}


def test_duplicate_ordinals_are_blocked(store: InMemorySafetyReceiptRepository) -> None:
    decision = _verify(_manifest(sections={
        ManifestKind.PROP: (ManifestEntry(0, PROP), ManifestEntry(0, PROP)),
    }), store)
    assert decision.reasons == ("MANIFEST_DUPLICATE_ORDINAL",)


def test_a_refusal_outweighs_a_pass_and_an_unknown_blocks_too(
    store: InMemorySafetyReceiptRepository,
) -> None:
    _receipt(store, "G3", "ASSET_BYTES", BG, verdict=SafetyVerdict.UNSAFE)
    assert _verify(_manifest(), store).reasons == ("MANIFEST_RECEIPT_NOT_PASS",)
    unknown = _h("unknown prop")
    _receipt(store, "G3", "ASSET_BYTES", unknown, verdict=SafetyVerdict.UNKNOWN)
    decision = _verify(
        _manifest(sections={ManifestKind.PROP: (ManifestEntry(0, unknown),)}), store
    )
    assert "MANIFEST_RECEIPT_NOT_PASS" in decision.reasons


def test_a_revoked_checker_version_is_rejected_unless_another_pass_stands(
    store: InMemorySafetyReceiptRepository,
) -> None:
    assert _verify(_manifest(), store, revoked_checkers={"checker-v1"}).reasons == (
        "MANIFEST_RECEIPT_REVOKED",
    )
    _receipt(store, "G3", "ASSET_BYTES", BG, checker="checker-v2")
    _receipt(store, "G3", "ASSET_BYTES", PROP, checker="checker-v2")
    _receipt(store, "G1", "DRAWING_UPLOAD", ARTWORK, checker="checker-v2")
    _receipt(store, "G0", "STORY_TEXT", IDEA, checker="checker-v2")
    _receipt(store, "G2", "STORY_DISPLAYED_TEXT", STORY, checker="checker-v2")
    assert _verify(_manifest(), store, revoked_checkers={"checker-v1"}).ok


def test_picture_unknowns_of_a_revoked_checker_do_not_outweigh_a_new_pass(
    store: InMemorySafetyReceiptRepository,
) -> None:
    prop = _h("asked twice by a withdrawn checker")
    manifest = _manifest(sections={ManifestKind.PROP: (ManifestEntry(0, prop),)})
    for _ in range(2):
        _receipt(store, "G3", "ASSET_BYTES", prop, verdict=SafetyVerdict.UNKNOWN, rule_version="0")
    _receipt(store, "G3", "ASSET_BYTES", prop, checker="checker-v2")
    assert "MANIFEST_RECEIPT_NOT_PASS" in _verify(manifest, store).reasons

    decision = _verify(manifest, store, revoked_checkers={"checker-v1"})

    assert "MANIFEST_RECEIPT_NOT_PASS" not in decision.reasons


def test_the_backend_mp4_hash_decides_not_the_worker(
    store: InMemorySafetyReceiptRepository,
) -> None:
    swapped = _verify(_manifest(), store, mp4_bytes=MP4 + b"tampered")
    assert swapped.reasons == ("MANIFEST_MP4_HASH_MISMATCH",)
    assert swapped.mp4_sha256 == sha256(MP4 + b"tampered").hexdigest()
    assert _verify(_manifest(), store, mp4_bytes=b"").reasons == ("MANIFEST_MP4_MISSING",)
    two = _manifest(sections={ManifestKind.FINAL_MP4: (
        ManifestEntry(0, sha256(MP4).hexdigest()), ManifestEntry(1, sha256(MP4).hexdigest()),
    )})
    assert "MANIFEST_MP4_MISSING" in _verify(two, store).reasons


def test_a_wrong_version_run_or_generation_is_blocked(
    store: InMemorySafetyReceiptRepository,
) -> None:
    assert _verify(_manifest(version="v0"), store).reasons == ("MANIFEST_VERSION_UNSUPPORTED",)
    assert _verify(_manifest(run_id="x"), store).reasons == ("MANIFEST_RUN_MISMATCH",)
    assert _verify(_manifest(generation_id="x"), store).reasons == ("MANIFEST_RUN_MISMATCH",)


def test_missing_narration_text_or_captions_is_blocked_but_silent_audio_is_not(
    store: InMemorySafetyReceiptRepository,
) -> None:
    assert _verify(_manifest(sections={ManifestKind.NARRATION_AUDIO: ()}), store).ok
    for kind in (ManifestKind.NARRATION_TEXT, ManifestKind.CAPTIONS):
        decision = _verify(_manifest(sections={kind: ()}), store)
        assert decision.reasons == ("MANIFEST_OUTPUT_UNDECLARED",), kind


def test_entries_reject_malformed_hashes_and_ordinals() -> None:
    for ordinal, digest in ((0, "ABC"), (-1, "a" * 64), (True, "a" * 64), (0, "A" * 64)):
        with pytest.raises(ValueError):
            ManifestEntry(ordinal, digest)  # type: ignore[arg-type]


def test_no_decision_carries_content(store: InMemorySafetyReceiptRepository) -> None:
    decision = _verify(_manifest(sections={ManifestKind.BACKGROUND: (ManifestEntry(0, _h("x")),)}),
                       store)
    assert all(code.startswith("MANIFEST_") for code in decision.reasons)
