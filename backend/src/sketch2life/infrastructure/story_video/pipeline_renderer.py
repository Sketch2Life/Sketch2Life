"""``VideoRenderPort`` backed by the Parent video pipeline (FEAT-093).

The fixture runner asks this port for the video of one accepted generation. The renderer reads the confirmed story
inputs through ``VideoSourceReaderPort``, runs the pipeline (timeline, scene preparation on C2, scenes on C1, narration,
captions, assembly, checks) and answers with the MP4 bytes, or with a safe failure code. Progress and cancel are
forwarded to optional callables so the worker process can project them into the job row.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import asdict, replace
from typing import Protocol, TypedDict

from sketch2life.application.ports.story_video import VideoRenderRequest, VideoRenderResult
from sketch2life.application.services.video_manifest_builder import build_video_evidence
from sketch2life.application.video_pipeline.orchestrator import VideoPipeline
from sketch2life.application.video_pipeline.ports import (
    AssetSafetyRecorderPort,
    PipelineResult,
    VideoPipelineCancelled,
    VideoPipelineError,
    VideoSource,
)
from sketch2life.application.video_pipeline.text_free_check import G4_TEXT_FREE_MISMATCH
from sketch2life.domain.drawn_text_check import G4_DRAWN_TEXT_MISMATCH
from sketch2life.infrastructure.story_video.modal_asset_integrity import AssetHashMismatch
from sketch2life.infrastructure.story_video.narration_silence import FAIL, NarrationSilence
from sketch2life.infrastructure.story_video.pacing_measurements import validated_measurements

_LOG = logging.getLogger(__name__)
VIDEO_MEDIA_TYPE = "video/mp4"
CANCELLED_CODE = "VIDEO_CANCELLED"
UNEXPECTED_CODE = "VIDEO_PIPELINE_UNEXPECTED_ERROR"
SOURCE_UNAVAILABLE_CODE = "VIDEO_SOURCE_UNAVAILABLE"
_SAFETY_CODES = frozenset(
    {
        "G3_UNSAFE", "G3_UNKNOWN", "G3_RECEIPT_WRITE_FAILED",
        "G3_ASSET_LIMIT_EXCEEDED", G4_DRAWN_TEXT_MISMATCH, G4_TEXT_FREE_MISMATCH,
    }
)


class VideoSourceReaderPort(Protocol):
    def read(self, request: VideoRenderRequest) -> VideoSource | None:
        """The confirmed story, subjects, activity and drawing of the run, or None when unavailable."""


ProgressCallback = Callable[[str, int | None, int], None]


class _RunOptions(TypedDict, total=False):
    safety: AssetSafetyRecorderPort
    drawn_text_check: bool
    text_free_check: bool


class PipelineVideoRenderer:
    def __init__(
        self,
        *,
        pipeline: VideoPipeline,
        reader: VideoSourceReaderPort,
        on_progress: Callable[[VideoRenderRequest, str, int | None, int], None] | None = None,
        on_result: Callable[[VideoRenderRequest, PipelineResult], None] | None = None,
        is_cancelled: Callable[[VideoRenderRequest], bool] | None = None,
        safety: Callable[[VideoRenderRequest], AssetSafetyRecorderPort] | None = None,
        silence: Callable[[bytes, str | None], NarrationSilence] | None = None,
        drawn_text_check: bool = False,
        text_free_check: bool = False,
        around: Callable[[VideoRenderRequest], AbstractContextManager[None]] | None = None,
    ) -> None:
        self._around = around
        self._pipeline = pipeline
        self._reader = reader
        self._on_progress = on_progress
        self._on_result = on_result
        self._is_cancelled = is_cancelled
        self._safety = safety
        self._silence = silence
        self._drawn_text_check = drawn_text_check
        self._text_free_check = text_free_check

    def render(self, request: VideoRenderRequest) -> VideoRenderResult:
        source = self._reader.read(request)
        if source is None:
            return _failed(SOURCE_UNAVAILABLE_CODE)
        on_progress, is_cancelled = self._on_progress, self._is_cancelled
        progress: ProgressCallback | None = (
            (lambda stage, scene, count: on_progress(request, stage, scene, count))
            if on_progress else None
        )
        cancelled = (lambda: is_cancelled(request)) if is_cancelled else None
        options: _RunOptions = {}
        if self._safety is not None:
            options["safety"] = self._safety(request)
        if self._drawn_text_check:
            options["drawn_text_check"] = True
        if self._text_free_check:
            options["text_free_check"] = True
        try:
            with self._around(request) if self._around else nullcontext():
                result = self._pipeline.run(
                    source, progress=progress, cancelled=cancelled, **options
                )
        except VideoPipelineCancelled:
            return _failed(CANCELLED_CODE)
        except AssetHashMismatch as mismatch:
            _log_stop(request, mismatch.code)
            return _blocked(mismatch.code)
        except VideoPipelineError as error:
            _log_stop(request, error.code)
            if error.code in _SAFETY_CODES:
                return _blocked(error.code)
            return _failed(error.code)
        except Exception as error:
            _LOG.warning("video_pipeline_unexpected_error kind=%s", type(error).__name__)
            return _failed(UNEXPECTED_CODE)
        if self._on_result is not None and not self._drawn_text_check:
            self._on_result(request, result)
        evidence = None
        if self._safety is not None or self._drawn_text_check:
            try:
                evidence = build_video_evidence(
                    source, result, generation_id=request.generation_id,
                    drawn_text_check=self._drawn_text_check,
                )
            except VideoPipelineError as error:
                _log_stop(request, error.code)
                return _blocked(error.code)
            except Exception as error:  # noqa: BLE001 - without evidence nothing is published
                _LOG.warning("video_evidence_failed kind=%s", type(error).__name__)
        if self._drawn_text_check and evidence is not None and self._on_result is not None:
            self._on_result(request, result)
        try:
            measured = self._measure(request, result)
            measurements = validated_measurements(
                None if measured is None else {
                    "schema_version": "sketch2life.video-technical-measurements.v1",
                    "raw_silence_share": measured["share"],
                    "longest_gap_ms": measured["longest_gap_ms"],
                    "gaps_over_900ms": measured["gaps_over_900ms"],
                    "voice_rate": result.voice_tempo,
                },
                request.generation_id,
            )
        except Exception:  # noqa: BLE001 - measurement errors never fail a video
            _LOG.warning("code=VIDEO_MEASUREMENTS_ERROR generation=%s", request.generation_id)
            measured = None
            measurements = None
        if evidence is not None and measured is not None:
            evidence = replace(evidence, narration_silence=measured)
        _LOG.info(
            "video_voice_tempo generation=%s tempo=%s family=%s",
            request.generation_id, result.voice_tempo, result.motion_family or "unknown",
        )
        report = result.report
        return VideoRenderResult(
            voice_tempo=result.voice_tempo,
            technical_validation_measurements=measurements,
            evidence=evidence,
            content=result.video,
            media_type=VIDEO_MEDIA_TYPE,
            technical_passed=report.technical_ok,
            consistency_passed=report.consistency_ok,
            safety_passed=report.safety_ok,
            safety_finding_codes=report.finding_codes if not report.safety_ok else (),
        )

    def _measure(
        self, request: VideoRenderRequest, result: PipelineResult
    ) -> dict[str, object] | None:
        """The raw silence of this video's narration, logged; a run over the gap limits raises an
        alert of numbers only. Neither that nor a failed measurement changes the video."""

        if self._silence is None:
            return None
        try:
            found = self._silence(result.video, result.motion_family)
        except Exception:  # noqa: BLE001 - a quality measure never fails a video
            _LOG.warning(
                "video_narration_silence_unmeasured code=VIDEO_MEASUREMENTS_ERROR generation=%s",
                request.generation_id,
            )
            return None
        _LOG.info(
            "video_narration_silence generation=%s family=%s duration_ms=%d share=%.4f "
            "longest_gap_ms=%d gaps_over_900ms=%d verdict=%s",
            request.generation_id, found.family, found.duration_ms, found.share,
            found.longest_gap_ms, found.gaps_over_900ms, found.verdict,
        )
        if found.verdict == FAIL:
            _LOG.error(
                "operational_alert code=VIDEO_NARRATION_PACING_GATE_FAILED generation=%s "
                "scenes=%s longest_gap_ms=%d gaps_over_900ms=%d raw_silence_share=%.4f rate=%.2f",
                request.generation_id,
                ",".join(str(index) for index in _scenes_at(result, found.long_gap_middles_ms)),
                found.longest_gap_ms, found.gaps_over_900ms, found.share, result.voice_tempo,
            )
        return asdict(found)


def _scenes_at(result: PipelineResult, moments_ms: tuple[int, ...]) -> list[int]:
    """The numbers of the scenes on screen at these moments, once each."""

    scenes = result.plan.scenes
    return sorted({
        next((s.index for s in reversed(scenes) if s.start_ms <= moment), scenes[0].index)
        for moment in moments_ms
    })


def _log_stop(request: VideoRenderRequest, code: str) -> None:
    """The closed code that ended this video; never any picture, word or provider text."""

    _LOG.warning(
        "video_pipeline_stopped generation=%s code=%s", getattr(request, "generation_id", "-"), code
    )


def _blocked(code: str) -> VideoRenderResult:
    return VideoRenderResult(
        content=b"", media_type=VIDEO_MEDIA_TYPE, safety_passed=False,
        safety_finding_codes=(code,),
    )


def _failed(code: str) -> VideoRenderResult:
    return VideoRenderResult(content=b"", media_type=VIDEO_MEDIA_TYPE, technical_passed=False, failure_code=code)


__all__ = ["PipelineVideoRenderer", "VideoSourceReaderPort"]
