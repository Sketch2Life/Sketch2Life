"""The video manifest the worker declares and the backend checks (G4, first step).

The worker declares the hash of every input it used and of the outputs it made. The declaration is
untrusted: the backend accepts it only after matching each input hash to a receipt it holds and
after computing the MP4 hash itself (``application/services/video_manifest_verification``). Nothing
here stores or carries content: only kinds, ordinals and SHA-256 hex strings. Empty sections are
declared explicitly (an empty tuple), so an omitted section cannot pass as an empty one.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

MANIFEST_VERSION = "s2l.video-manifest.v1"
_SHA256 = re.compile(r"[0-9a-f]{64}")


class ManifestKind(StrEnum):
    ARTWORK = "ARTWORK"                  # the drawing bytes the video was made from
    G0_INPUT = "G0_INPUT"                # one checked text input of the run
    STORY_TEXT = "STORY_TEXT"            # the displayed story text bundle (G2)
    BACKGROUND = "BACKGROUND"            # every background actually used
    PROP = "PROP"                        # every prop actually used
    NARRATION_TEXT = "NARRATION_TEXT"    # the complete narration text
    NARRATION_AUDIO = "NARRATION_AUDIO"  # each narration audio
    CAPTIONS = "CAPTIONS"                # all caption text and cues
    DRAWN_TEXT = "DRAWN_TEXT"            # checked composition text, when enabled
    FINAL_MP4 = "FINAL_MP4"              # the assembled video


# The receipt each input kind must have: (gate, subject kind). Output kinds have no receipt: they
# bind the output that the later final checks examine (design: "they do not pretend that a G0-G3
# receipt exists for an unchecked MP4").
RECEIPT_FOR_KIND: Mapping[ManifestKind, tuple[str, str]] = {
    ManifestKind.ARTWORK: ("G1", "DRAWING_UPLOAD"),
    ManifestKind.G0_INPUT: ("G0", "STORY_TEXT"),
    ManifestKind.STORY_TEXT: ("G2", "STORY_DISPLAYED_TEXT"),
    ManifestKind.BACKGROUND: ("G3", "ASSET_BYTES"),
    ManifestKind.PROP: ("G3", "ASSET_BYTES"),
    ManifestKind.DRAWN_TEXT: ("G4", "DRAWN_TEXT"),
}
REQUIRED_KINDS = frozenset(ManifestKind) - {ManifestKind.DRAWN_TEXT}
INPUT_KINDS = frozenset(RECEIPT_FOR_KIND)
OUTPUT_KINDS = frozenset(ManifestKind) - INPUT_KINDS - {ManifestKind.FINAL_MP4}


@dataclass(frozen=True, slots=True)
class ManifestEntry:
    ordinal: int
    sha256: str

    def __post_init__(self) -> None:
        if isinstance(self.ordinal, bool) or not isinstance(self.ordinal, int) or self.ordinal < 0:
            raise ValueError("ordinal must be a non-negative integer")
        if not isinstance(self.sha256, str) or not _SHA256.fullmatch(self.sha256):
            raise ValueError("hash must be lowercase SHA-256 hex")


@dataclass(frozen=True, slots=True)
class VideoManifest:
    """A worker declaration: one tuple per kind, present even when empty."""

    version: str
    run_id: str
    generation_id: str
    sections: Mapping[ManifestKind, tuple[ManifestEntry, ...]]
    frame_grids: int = 1  # the grids of sampled frames the final video is checked with


@dataclass(frozen=True, slots=True)
class ExpectedInputs:
    """What the backend itself knows must be in the manifest (read from its own rows)."""

    artwork_sha256: str
    story_text_sha256: str
    g0_input_sha256s: tuple[str, ...] = ()
    frame_grids: int = 1  # as many as the approved story's scenes need


# Fixed reason codes of a block; nothing else is ever reported.
VERSION_UNSUPPORTED = "MANIFEST_VERSION_UNSUPPORTED"
RUN_MISMATCH = "MANIFEST_RUN_MISMATCH"
SECTION_OMITTED = "MANIFEST_SECTION_OMITTED"
DUPLICATE_ORDINAL = "MANIFEST_DUPLICATE_ORDINAL"
ASSET_OMITTED = "MANIFEST_ASSET_OMITTED"
UNKNOWN_HASH = "MANIFEST_UNKNOWN_HASH"
RECEIPT_NOT_PASS = "MANIFEST_RECEIPT_NOT_PASS"
RECEIPT_POLICY_MISMATCH = "MANIFEST_RECEIPT_POLICY_MISMATCH"
RECEIPT_REVOKED = "MANIFEST_RECEIPT_REVOKED"
MP4_MISSING = "MANIFEST_MP4_MISSING"
MP4_HASH_MISMATCH = "MANIFEST_MP4_HASH_MISMATCH"
OUTPUT_UNDECLARED = "MANIFEST_OUTPUT_UNDECLARED"
FRAME_GRID_MISSING = "MANIFEST_FRAME_GRID_MISSING"


@dataclass(frozen=True, slots=True)
class ManifestDecision:
    """``ok`` only when ``reasons`` is empty; ``mp4_sha256`` is the hash the backend computed."""

    ok: bool
    reasons: tuple[str, ...]
    mp4_sha256: str | None = None
