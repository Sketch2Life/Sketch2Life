"""The G4 manifest, built by the backend video worker from the bytes it holds.

The composing process hashes the drawing it composed from, the context texts and the story of the
revision it read, every background and prop in its composed form, the narration text and audio fed
to the assembler, the captions, and the assembled MP4. Nothing a model service declared is used.

The text check needs no speech recognition: the narration lines and the caption cues must spell
the approved story text (whitespace aside). Where they do, the approved strings take their place in
the canonical form the G2 receipt covers; where they do not, the differing words take it, so the
digest differs. The real audio is not transcribed.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from hashlib import sha256
from json import dumps
from typing import Any

from sketch2life.application.services.story_output_receipts import (
    displayed_digest,
    displayed_fields,
)
from sketch2life.application.services.video_frame_sampling import frame_grids
from sketch2life.application.video_pipeline.ports import (
    PipelineResult,
    VideoPipelineError,
    VideoSource,
)
from sketch2life.application.video_pipeline.video_plan import VideoPlan
from sketch2life.domain.drawn_part_words import part_vocabulary
from sketch2life.domain.drawn_text_check import (
    G4_DRAWN_TEXT_MISMATCH,
    TextMaskRegion,
    check_drawn_text,
    log_dropped_label_count,
)
from sketch2life.domain.video_manifest import (
    MANIFEST_VERSION,
    ManifestEntry,
    ManifestKind,
    VideoManifest,
)

NARRATION_TEXT_MISMATCH = "G4_NARRATION_TEXT_MISMATCH"
CAPTION_TEXT_MISMATCH = "G4_CAPTION_TEXT_MISMATCH"
_SECTIONS = ("opening", "middle", "ending")

_LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class VideoEvidence:
    """What publication needs of one composed video. Hashes, and the plan for frame sampling."""

    manifest: VideoManifest
    narration_story_sha256: str  # the displayed-text digest with what is narrated in its place
    caption_story_sha256: str  # the same with what the captions spell
    plan: VideoPlan
    # Raw silence of the narration as measured on the final file; recorded, never a block.
    narration_silence: Mapping[str, object] | None = None
    drawn_text_sha256: str | None = None
    text_free_video: bytes | None = None
    text_mask_regions: tuple[TextMaskRegion, ...] | None = None
    published_master: bytes | None = None


def story_text_digest(
    story: Mapping[str, Any],
    learning: Mapping[str, Any] | None,
    narrations: Sequence[str] | None = None,
) -> str:
    """The G2 canonical digest of a story whose scenes come from its learning script;
    ``story`` holds the title and the three sections side by side, as ``VideoSource.story`` does;
    ``narrations`` replaces the scene narrations."""

    scenes = [dict(row) for row in ((learning or {}).get("scenes") or [])]
    if narrations is not None:
        for index, row in enumerate(scenes):
            row["narration"] = narrations[index] if index < len(narrations) else ""
    # G2 covered the sections under ``story``, the shape the story worker answers in.
    sections = {key: story[key] for key in _SECTIONS if key in story}
    shown = {"title": story.get("title"), "story": sections, "scenes": scenes}
    return displayed_digest(displayed_fields(shown, learning))


def build_video_evidence(
    source: VideoSource, result: PipelineResult, *, generation_id: str,
    drawn_text_check: bool = False,
) -> VideoEvidence:
    """Raises ``ValueError`` when the pipeline did not hand over everything that was composed."""

    assembly = result.assembly
    if assembly is None or result.composed is None or not result.video:
        raise ValueError("VIDEO_EVIDENCE_INCOMPLETE")
    approved = [str(row.get("narration", "")) for row in (source.learning or {}).get("scenes", [])]
    spoken = [
        _words(" ".join(line.text for line in scene.lines)) for scene in assembly.plan.scenes
    ]
    narrations = [
        approved[index] if index < len(approved) and _words(approved[index]) == words else words
        for index, words in enumerate(spoken)
    ]
    if len(spoken) != len(approved):
        narrations.append("VIDEO_SCENE_COUNT_DIFFERS")
    shown = _words(" ".join(cue.text for cue in assembly.cues))
    dialogue = any(cue.lane != "narration" for cue in assembly.cues)
    captioned = (
        approved
        if not dialogue and shown == _words(" ".join(approved))
        else [shown, *[""] * (len(approved) - 1)]
    )
    narration_story = story_text_digest(source.story, source.learning, narrations)
    caption_story = story_text_digest(source.story, source.learning, captioned)
    if len(spoken) != len(approved):
        narration_story = sha256(narration_story.encode("ascii") + b"count").hexdigest()

    def entries(digests: Sequence[str]) -> tuple[ManifestEntry, ...]:
        return tuple(ManifestEntry(ordinal, digest) for ordinal, digest in enumerate(digests))

    def assets(kind: str) -> tuple[ManifestEntry, ...]:
        return entries([item.sha256 for item in result.composed or () if item.kind == kind])

    sections = {
        ManifestKind.ARTWORK: entries([sha256(source.drawing_png).hexdigest()]),
        ManifestKind.G0_INPUT: entries(
            list(dict.fromkeys(_utf8_digest(text) for text in source.context_texts))
        ),
        ManifestKind.STORY_TEXT: entries([narration_story]),
        ManifestKind.BACKGROUND: assets("BACKGROUND"),
        ManifestKind.PROP: assets("PROP"),
        ManifestKind.NARRATION_TEXT: entries([_framed_digest(b"s2l.narration.v1", spoken)]),
        ManifestKind.NARRATION_AUDIO: entries(
            [sha256(chunk.wav).hexdigest() for chunk in assembly.chunks]
        ),
        ManifestKind.CAPTIONS: entries([_framed_digest(
            b"s2l.captions.v1",
            [f"{cue.start_ms}|{cue.end_ms}|{cue.lane}|{cue.text}" for cue in assembly.cues],
        )]),
        ManifestKind.FINAL_MP4: entries([sha256(result.video).hexdigest()]),
    }
    drawn_text_sha256 = None
    if drawn_text_check:
        expected = result.expected_drawn_text
        if expected is None:
            raise VideoPipelineError(G4_DRAWN_TEXT_MISMATCH)
        checked = check_drawn_text(
            result.drawn_text, expected,
            closed_part_words=part_vocabulary(expected.subject_part_words),
            text_composed=bool(assembly.cues or assembly.part_labels or approved),
        )
        log_dropped_label_count(checked, omitted=result.dropped_labels)
        if checked.refusal_code or checked.dropped_label_indices or result.drawn_text is None:
            # Anything in the records was already drawn and can no longer be omitted.
            _LOG.warning(
                "drawn_text_refused refused=%s labels_dropped=%d records_missing=%s",
                checked.refusal_code is not None, len(checked.dropped_label_indices),
                result.drawn_text is None,
            )
            raise VideoPipelineError(G4_DRAWN_TEXT_MISMATCH)
        drawn_text_sha256 = _framed_digest(
            b"s2l.drawn-text.v1",
            [sections[ManifestKind.FINAL_MP4][0].sha256, *(
                dumps(asdict(record), ensure_ascii=False, sort_keys=True, allow_nan=False)
                for record in result.drawn_text
            )],
        )
        sections[ManifestKind.DRAWN_TEXT] = entries([drawn_text_sha256])
    return VideoEvidence(
        drawn_text_sha256=drawn_text_sha256,
        text_free_video=result.text_free_video,
        published_master=result.published_master,
        text_mask_regions=result.text_mask_regions,
        manifest=VideoManifest(
            MANIFEST_VERSION, source.run_id, generation_id, sections,
            frame_grids=len(frame_grids(assembly.plan)),
        ),
        narration_story_sha256=narration_story,
        caption_story_sha256=caption_story,
        plan=assembly.plan,
    )


def _words(text: str) -> str:
    return " ".join(text.split())


def _utf8_digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def _framed_digest(tag: bytes, values: Sequence[str]) -> str:
    framed = bytearray(tag + b"\n")
    for value in values:
        encoded = value.encode("utf-8")
        framed += b"%d:%b\n" % (len(encoded), encoded)
    return sha256(bytes(framed)).hexdigest()


__all__ = [
    "CAPTION_TEXT_MISMATCH",
    "NARRATION_TEXT_MISMATCH",
    "VideoEvidence",
    "build_video_evidence",
    "story_text_digest",
]
