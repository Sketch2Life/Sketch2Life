"""Current backend policy bindings for receipts used to verify video inputs."""

from collections.abc import Iterable
from dataclasses import dataclass
from uuid import UUID, uuid5

from sketch2life.domain.safety_receipt import SafetyReceipt, SafetyVerdict


def versioned_decision_id(legacy_id: str, version: str) -> str:
    """Preserve stored v1 identities and namespace subsequent policy versions."""
    return legacy_id if version == "1" else str(uuid5(UUID(legacy_id), version))


@dataclass(frozen=True, slots=True)
class SafetyReceiptPolicy:
    rule_id: str
    rule_version: str
    hash_format: str

    def filter_history(self, receipts: Iterable[SafetyReceipt]) -> list[SafetyReceipt]:
        """Require this binding for PASS while keeping all refusal and retry history."""
        return [
            item for item in receipts
            if item.verdict != SafetyVerdict.PASS
            or (item.rule_id, item.rule_version, item.hash_format)
            == (self.rule_id, self.rule_version, self.hash_format)
        ]


STORY_INPUT_POLICY = SafetyReceiptPolicy("story-input", "1", "utf8-v1")
DRAWING_INPUT_POLICY = SafetyReceiptPolicy("drawing-input", "1", "sha256-bytes-v1")
STORY_OUTPUT_POLICY = SafetyReceiptPolicy("story-output", "2", "story-displayed-v1")
# The worker safety question a displayed story must have passed for a version 2 PASS (decision D2).
STORY_SAFETY_CHECKER_VERSION = "story_safety_v2"
VIDEO_ASSET_POLICY = SafetyReceiptPolicy("video-asset", "1", "composed-rgba-v1")
DRAWN_TEXT_POLICY = SafetyReceiptPolicy("video-drawn-text", "1", "drawn-text-v1")

MANIFEST_INPUT_POLICIES = {
    ("G0", "STORY_TEXT"): STORY_INPUT_POLICY,
    ("G1", "DRAWING_UPLOAD"): DRAWING_INPUT_POLICY,
    ("G2", "STORY_DISPLAYED_TEXT"): STORY_OUTPUT_POLICY,
    ("G3", "ASSET_BYTES"): VIDEO_ASSET_POLICY,
    ("G4", "DRAWN_TEXT"): DRAWN_TEXT_POLICY,
}
