"""The backend video worker's safety side: it keeps the G3 receipts while a video is composed, and
decides at the completion boundary whether the video may be published (G4).

Everything expected of a video is read from the backend's own rows. Any block, fault or missing
evidence refuses publication; only fixed codes leave this module.
"""

from __future__ import annotations

import hashlib
import json
import logging
import subprocess
import tempfile
from collections.abc import Callable, Collection, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import Any, Final

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from sketch2life.application.ports.safety_receipt import SafetyReceiptRepository
from sketch2life.application.ports.story_run_lifecycle import PURGE_STATES
from sketch2life.application.ports.story_video import GenerationRecord, VideoRenderResult
from sketch2life.application.services.input_safety_receipts import context_texts
from sketch2life.application.services.safety_receipt_policy import VIDEO_ASSET_POLICY
from sketch2life.application.services.video_frame_sampling import (
    FRAME_POLICY_VERSION,
    TEXT_FREE_FRAME_POLICY_VERSION,
    frame_grid_count,
    frame_grids,
)
from sketch2life.application.services.video_manifest_builder import (
    CAPTION_TEXT_MISMATCH,
    NARRATION_TEXT_MISMATCH,
    VideoEvidence,
    story_text_digest,
)
from sketch2life.application.services.video_manifest_verification import verify_video_manifest
from sketch2life.application.services.video_safety_receipts import (
    ASSET_KIND,
    FINAL_VIDEO_KIND,
    append_asset_receipts,
    append_drawn_text_receipt,
    append_final_video_receipt,
    frame_grid_decision,
    frame_rule_version,
)
from sketch2life.application.story_staging import unpack_sections
from sketch2life.application.video_pipeline.age_profile import FPS
from sketch2life.application.video_pipeline.ports import AssetVerdict, VideoPipelineCancelled
from sketch2life.application.video_pipeline.text_free_check import (
    G4_TEXT_FREE_MISMATCH,
    TextFreeTolerance,
    compare_frame,
    delivery_block_difference,
)
from sketch2life.domain.drawn_text_check import G4_DRAWN_TEXT_MISMATCH
from sketch2life.domain.safety_receipt import (
    PictureDecision,
    SafetyVerdict,
    picture_decision,
)
from sketch2life.domain.video_manifest import FRAME_GRID_MISSING, ExpectedInputs, ManifestKind
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    SqlSafetyReceiptRepository,
)
from sketch2life.infrastructure.story_run_lite import tables as story_tables
from sketch2life.infrastructure.story_video.layers.core.safety_grid import (
    ask,
    grid_png,
)
from sketch2life.infrastructure.story_video.video_frames import extract_frames

PUBLICATION_POLICY: Final = "video_publication_g4_v1"
EVIDENCE_MISSING: Final = "G4_EVIDENCE_MISSING"
EXPECTED_UNAVAILABLE: Final = "G4_APPROVED_STORY_UNAVAILABLE"
CHECK_UNAVAILABLE: Final = "G4_CHECK_UNAVAILABLE"
FRAMES_UNSAFE: Final = "G4_UNSAFE"
FRAMES_UNKNOWN: Final = "G4_UNKNOWN"
FRAMES_NOT_PASSED: Final = "G4_FRAMES_RECEIPT_NOT_PASS"
PROVENANCE_MISSING: Final = "G4_DRAWING_PROVENANCE_MISSING"

_LOG = logging.getLogger(__name__)
Sessions = Callable[[], Session] | sessionmaker[Session]


def _hold_live_run(session: Session, run_id: str) -> None:
    """A cancel or delete takes the run row ``FOR UPDATE`` and purges its receipts: a decision of a
    run that is going away is not written after that purge."""

    runs = story_tables.story_runs
    state = session.scalar(
        select(runs.c.run_state).where(runs.c.run_id == run_id).with_for_update(read=True)
    )
    if state is None or state in PURGE_STATES:
        raise VideoPipelineCancelled()


class VideoAssetReceipts:
    """The G3 recorder of one run; one transaction per grid decision."""

    def __init__(
        self,
        sessions: Sessions,
        run_id: str,
        repository: Callable[[Session], SafetyReceiptRepository] = SqlSafetyReceiptRepository,
        revoked_checkers: Collection[str] = (),
    ) -> None:
        self._sessions = sessions
        self._run_id = run_id
        self._repository = repository
        self._revoked = frozenset(revoked_checkers)

    def record_assets(self, verdicts: Sequence[AssetVerdict]) -> None:
        with self._sessions() as session:
            _hold_live_run(session, self._run_id)
            append_asset_receipts(
                self._repository(session), run_id=self._run_id,
                verdicts=[(item.sha256, item.verdict) for item in verdicts],
            )
            session.commit()

    def asset_history(self, digests: Sequence[str]) -> Mapping[str, PictureDecision]:
        with self._sessions() as session:
            repository = self._repository(session)
            found = {
                digest: [
                    item
                    for item in repository.find_by_subject(
                        run_id=self._run_id, subject_kind=ASSET_KIND, subject_sha256=digest
                    )
                    if item.gate == "G3"
                ]
                for digest in digests
            }
        return {
            digest: picture_decision(VIDEO_ASSET_POLICY.filter_history(rows), self._revoked)
            for digest, rows in found.items() if rows
        }


class DrawingProvenanceMissing(LookupError):
    """The processed drawing has no recorded link to the original it was made from."""


def _provenance_recorded(session: Session, input_row: Any) -> bool:
    lineage = story_tables.asset_lineage
    return (
        session.scalar(
            select(lineage.c.lineage_id)
            .where(
                lineage.c.source_asset_ref == input_row["original_asset_ref"],
                lineage.c.source_sha256 == input_row["original_sha256"],
                lineage.c.derived_asset_ref == input_row["derived_asset_ref"],
                lineage.c.derived_sha256 == input_row["derived_sha256"],
            )
            .limit(1)
        )
        is not None
    )


def expected_inputs(session: Session, record: GenerationRecord) -> ExpectedInputs | None:
    """What this video must account for, from the approved story revision and its input row."""

    revisions = story_tables.story_revisions
    revision = session.execute(
        select(revisions).where(
            revisions.c.story_revision_id == record.story_revision_id,
            revisions.c.run_id == record.run_id,
        )
    ).mappings().one_or_none()
    if (
        revision is None
        or revision["status"] != "CONFIRMED"
        or revision["story_sha256"] != record.script_hash
        or not isinstance(revision["story_content"], dict)
    ):
        return None
    content = revision["story_content"]
    stored = content.get("learning")
    if not stored:
        return None
    scenes = story_tables.story_scenes
    rows = session.execute(
        select(scenes)
        .where(scenes.c.story_revision_id == record.story_revision_id)
        .order_by(scenes.c.scene_index)
    ).mappings().all()
    planned = {entry["scene_index"]: entry for entry in stored["scenes"]}
    learning: dict[str, Any] = {
        "scenes": [
            {**planned[row["scene_index"]], "title": row["title"], "narration": row["narration"]}
            for row in rows
        ],
        **({"facts": list(stored["facts"])} if stored.get("facts") else {}),
    }
    story = {"title": revision["title"] or "", **unpack_sections(content)}
    inputs = story_tables.run_inputs
    input_row = session.execute(
        select(inputs)
        .where(
            inputs.c.run_id == record.run_id,
            inputs.c.context_revision == revision["context_revision"],
            inputs.c.original_sha256 == revision["source_asset_sha256"],
        )
        .order_by(inputs.c.input_revision.desc())
        .limit(1)
    ).mappings().one_or_none()
    if input_row is None:
        return None
    if input_row["derived_sha256"] and not _provenance_recorded(session, input_row):
        raise DrawingProvenanceMissing()
    return ExpectedInputs(
        frame_grids=frame_grid_count(len(rows) + 2),
        # The drawing the G1 gate looked at, which is the one the video is composed from.
        artwork_sha256=str(input_row["derived_sha256"] or input_row["original_sha256"]),
        story_text_sha256=story_text_digest(story, learning),
        g0_input_sha256s=tuple(
            hashlib.sha256(text.encode("utf-8")).hexdigest()
            for text in context_texts(input_row["context_snapshot"] or {})
        ),
    )


def _frame_layout(mp4: bytes) -> tuple[int, int, int]:
    """Count decoded frames and read the size of the single video stream."""
    with tempfile.TemporaryDirectory(prefix="s2l-frame-layout-") as folder:
        path = Path(folder) / "video.mp4"
        path.write_bytes(mp4)
        result = subprocess.run(  # noqa: S603 - fixed argv with a local temporary file
            ["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v",
             "-show_entries", "stream=width,height,nb_read_frames", "-of", "json", str(path)],
            check=True, capture_output=True, timeout=120,
        )
        if result.stderr:
            raise ValueError(f"{G4_TEXT_FREE_MISMATCH}:ffprobe_stderr")
        (stream,) = json.loads(result.stdout)["streams"]
        return int(stream["width"]), int(stream["height"]), int(stream["nb_read_frames"])


def _extract_pair_frames(
    mp4: bytes, numbers: Sequence[int], *, delivery_reference: bool = False,
) -> list[Image.Image]:
    """Decode strictly, with the delivery colour conversion for the comparison reference."""
    def run(args: Sequence[str]) -> None:
        command = list(args)
        if delivery_reference:
            index = command.index("-vf") + 1
            command[index] += ",format=yuv420p,format=rgb24"
        subprocess.run(  # noqa: S603 - fixed argv with local temporary files
            [command[0], "-xerror", "-filter_threads", "1", *command[1:]],
            check=True, capture_output=True, timeout=120,
        )

    return extract_frames(mp4, numbers, run=run)


class VideoPublicationGate:
    """Answers the completion boundary: no codes means the video may be published."""

    def __init__(
        self,
        sessions: Sessions,
        *,
        frame_check: Callable[[bytes], str],
        revoked_checkers: Collection[str] = (),
        frames: Callable[[bytes, Sequence[int]], list[Any]] | None = None,
        repository: Callable[[Session], SafetyReceiptRepository] = SqlSafetyReceiptRepository,
        expected: Callable[[Session, GenerationRecord], ExpectedInputs | None] = expected_inputs,
        drawn_text_check: bool = False,
        text_free_tolerance: TextFreeTolerance | None = None,
        frame_layout: Callable[[bytes], tuple[int, int, int]] = _frame_layout,
    ) -> None:
        self._sessions = sessions
        self._frame_check = frame_check
        self._revoked = frozenset(revoked_checkers)
        self._frames = frames or (
            extract_frames if text_free_tolerance is None else _extract_pair_frames
        )
        self._delivery_reference = frames or partial(_extract_pair_frames, delivery_reference=True)
        self._repository = repository
        self._expected = expected
        self._drawn_text_check = drawn_text_check
        if text_free_tolerance is not None and not drawn_text_check:
            raise ValueError(G4_TEXT_FREE_MISMATCH)
        self._text_free_tolerance = text_free_tolerance
        self._frame_layout = frame_layout

    def refusals(self, record: GenerationRecord, rendered: VideoRenderResult) -> tuple[str, ...]:
        try:
            codes = self._refusals(record, rendered)
        except DrawingProvenanceMissing:
            codes = (PROVENANCE_MISSING,)
        except Exception as error:  # noqa: BLE001 - what cannot be checked is not published
            _LOG.warning("video_publication_check_failed kind=%s", type(error).__name__)
            codes = (CHECK_UNAVAILABLE,)
        if codes:
            _LOG.warning(
                "video_publication_blocked generation=%s codes=%s",
                record.generation_id, ",".join(codes),
            )
        return codes

    def _refusals(self, record: GenerationRecord, rendered: VideoRenderResult) -> tuple[str, ...]:
        evidence = rendered.evidence
        if not isinstance(evidence, VideoEvidence) or not rendered.content:
            return (EVIDENCE_MISSING,)
        if self._drawn_text_check:
            entries = evidence.manifest.sections.get(ManifestKind.DRAWN_TEXT, ())
            if len(entries) != 1 or entries[0].sha256 != evidence.drawn_text_sha256:
                return (G4_DRAWN_TEXT_MISMATCH,)
            if (evidence.manifest.run_id, evidence.manifest.generation_id) != (
                record.run_id, record.generation_id,
            ):
                return (G4_DRAWN_TEXT_MISMATCH,)
            with self._sessions() as session:
                _hold_live_run(session, record.run_id)
                append_drawn_text_receipt(
                    self._repository(session), run_id=record.run_id, digest=entries[0].sha256,
                )
                session.commit()
        codes = self._manifest_codes(record, rendered.content, evidence)
        if codes:
            return codes
        mp4 = hashlib.sha256(rendered.content).hexdigest()
        grids = frame_grids(evidence.plan)
        if len(grids) != evidence.manifest.frame_grids:
            return (FRAME_GRID_MISSING,)
        numbers = [n for grid in grids for n in grid]
        tolerance = self._text_free_tolerance
        clean = None
        if tolerance is None:
            pictures = self._frames(rendered.content, numbers)
            if len(pictures) != len(numbers):
                return (CHECK_UNAVAILABLE,)
        else:
            try:
                pictures, clean = self._text_free_frames(
                    rendered.content, evidence, numbers, tolerance,
                )
            except Exception as error:  # noqa: BLE001 - unreadable or invalid evidence blocks G4
                _LOG.warning(
                    "video_text_free_check_failed kind=%s detail=%s",
                    type(error).__name__, str(error)[:300],
                )
                return (G4_TEXT_FREE_MISMATCH,)
        version = FRAME_POLICY_VERSION if clean is None else TEXT_FREE_FRAME_POLICY_VERSION
        bindings: list[str] = []
        start = 0
        for number, frames in enumerate(grids, start=1):
            end = start + len(frames)
            png = grid_png(pictures[start:end])
            clean_png = None if clean is None else grid_png(clean[start:end])
            start = end
            binding = frame_rule_version(version, png, clean_png)
            bindings.append(binding)
            known = self._frame_decision(record.run_id, mp4, number, binding)
            if known.verdict is None and known.checks_left:
                self._look(
                    record.run_id, mp4, number, png, known.checks_left,
                    version=version, clean_png=clean_png,
                )
                known = self._frame_decision(record.run_id, mp4, number, binding)
            if known.verdict == SafetyVerdict.UNSAFE:
                return (FRAMES_UNSAFE,)
            if known.verdict == SafetyVerdict.UNKNOWN:
                return (FRAMES_UNKNOWN,)
            if known.verdict != SafetyVerdict.PASS:
                return (FRAMES_NOT_PASSED,)
        # Revocation and later refusals are read once more after the model call.
        return self._manifest_codes(
            record, rendered.content, evidence,
            final_frame_bindings=bindings if clean is not None else None,
        )

    def _text_free_frames(
        self, mp4: bytes, evidence: VideoEvidence, numbers: Sequence[int],
        tolerance: TextFreeTolerance,
    ) -> tuple[list[Any], list[Any]]:
        master = evidence.published_master
        clean_mp4, regions = evidence.text_free_video, evidence.text_mask_regions
        if not master or not clean_mp4 or not regions:
            raise ValueError(
                f"{G4_TEXT_FREE_MISMATCH}:evidence_missing master={bool(master)} "
                f"clean={bool(clean_mp4)} regions={len(regions or ())}"
            )
        width, height, count = self._frame_layout(mp4)
        end_ms = max(evidence.plan.total_ms, count * 1000 / FPS)
        master_layout = self._frame_layout(master)
        clean_layout = self._frame_layout(clean_mp4)
        if (
            count != evidence.plan.total_frames
            or master_layout != (width, height, count)
            or clean_layout != (width, height, count)
            or any(region.end_ms > end_ms for region in regions)
        ):
            raise ValueError(
                f"{G4_TEXT_FREE_MISMATCH}:layout "
                f"published={(width, height, count)} "
                f"master={master_layout} clean={clean_layout} "
                f"plan_frames={evidence.plan.total_frames} "
                f"end_ms={end_ms} region_end_max={max(region.end_ms for region in regions)}"
            )

        clean = self._frames(clean_mp4, numbers)
        for frame, original, counterpart in zip(
            numbers, self._frames(master, numbers), clean, strict=True,
        ):
            if original.size != (width, height):
                raise ValueError(
                    f"{G4_TEXT_FREE_MISMATCH}:master_frame_size "
                    f"frame={frame} size={original.size}"
                )
            compared = compare_frame(
                original, counterpart, regions, frame_ms=frame * 1000 / FPS,
                difference_level=tolerance.difference_level,
            )
            if (
                compared.changed_share > tolerance.max_changed_share
                or compared.masked_share > tolerance.max_masked_share
            ):
                raise ValueError(
                    f"{G4_TEXT_FREE_MISMATCH}:masked_diff frame={frame} "
                    f"changed={compared.changed_share} "
                    f"masked={compared.masked_share}"
                )
        published = self._frames(mp4, numbers)
        for delivery, reference in zip(
            published, self._delivery_reference(master, numbers), strict=True,
        ):
            block_difference = delivery_block_difference(delivery, reference)
            if (
                reference.size != (width, height)
                or block_difference > tolerance.max_delivery_block_difference
            ):
                raise ValueError(
                    f"{G4_TEXT_FREE_MISMATCH}:delivery_block "
                    f"size={reference.size} "
                    f"difference={block_difference} limit={tolerance.max_delivery_block_difference}"
                )
        if len(published) != len(numbers):
            raise ValueError(
                f"{G4_TEXT_FREE_MISMATCH}:published_frame_count {len(published)}!={len(numbers)}"
            )
        return published, clean

    def _manifest_codes(
        self, record: GenerationRecord, mp4: bytes, evidence: VideoEvidence,
        *, final_frame_bindings: Sequence[str] | None = None,
    ) -> tuple[str, ...]:
        with self._sessions() as session:
            expected = self._expected(session, record)
            if expected is None:
                return (EXPECTED_UNAVAILABLE,)
            codes = []
            if evidence.narration_story_sha256 != expected.story_text_sha256:
                codes.append(NARRATION_TEXT_MISMATCH)
            if evidence.caption_story_sha256 != expected.story_text_sha256:
                codes.append(CAPTION_TEXT_MISMATCH)
            decision = verify_video_manifest(
                evidence.manifest, run_id=record.run_id, generation_id=record.generation_id,
                expected=expected, receipts=self._repository(session), mp4_bytes=mp4,
                revoked_checkers=self._revoked, require_drawn_text=self._drawn_text_check,
                final_frame_bindings=final_frame_bindings,
            )
        return (*codes, *decision.reasons)

    def _frame_decision(
        self, run_id: str, mp4_sha256: str, grid: int, binding: str
    ) -> PictureDecision:
        """What the run decided about one frame grid; an UNSAFE grid refuses the whole file."""

        with self._sessions() as session:
            found = [
                item
                for item in self._repository(session).find_by_subject(
                    run_id=run_id, subject_kind=FINAL_VIDEO_KIND, subject_sha256=mp4_sha256
                )
                if item.gate == "G4"
            ]
        return frame_grid_decision(
            found, grid=grid, binding=binding, revoked_checkers=self._revoked
        )

    def _look(
        self, run_id: str, mp4_sha256: str, grid: int, png: bytes, times: int,
        *, version: str, clean_png: bytes | None,
    ) -> None:
        """Ask about one grid of sampled frames and keep every answer before it is read."""

        def keep(verdict: str) -> None:
            with self._sessions() as session:
                _hold_live_run(session, run_id)
                append_final_video_receipt(
                    self._repository(session), run_id=run_id, mp4_sha256=mp4_sha256,
                    verdict=verdict, policy_version=version, grid_png=png, grid=grid,
                    text_free_grid_png=clean_png,
                )
                session.commit()

        ask(png if clean_png is None else clean_png, self._frame_check, times, keep)

__all__ = [
    "CHECK_UNAVAILABLE",
    "DrawingProvenanceMissing",
    "PROVENANCE_MISSING",
    "EVIDENCE_MISSING",
    "EXPECTED_UNAVAILABLE",
    "FRAMES_NOT_PASSED",
    "FRAMES_UNKNOWN",
    "FRAMES_UNSAFE",
    "PUBLICATION_POLICY",
    "VideoAssetReceipts",
    "VideoPublicationGate",
    "expected_inputs",
]
