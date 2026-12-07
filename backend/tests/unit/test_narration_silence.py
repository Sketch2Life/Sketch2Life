"""Raw silence of a run's narration: measured on the audio, recorded and logged, never blocking."""

from __future__ import annotations

import io
import logging
import math
import shutil
import wave
from array import array
from types import SimpleNamespace

import pytest

from sketch2life.application.ports.story_video import VideoRenderRequest
from sketch2life.infrastructure.story_video.narration_silence import (
    SilenceUnreadable,
    measure_silence,
    read_report,
)
from sketch2life.infrastructure.story_video.pipeline_renderer import PipelineVideoRenderer
from sketch2life.infrastructure.story_video.video_safety import VideoAssetReceipts

RATE = 16000
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is not installed")


def wav(*parts: tuple[str, int]) -> bytes:
    """``("tone", ms)`` is an audible tone, ``("quiet", ms)`` is a hum below -40 dB."""

    samples = array("h")
    for kind, milliseconds in parts:
        level = 8000 if kind == "tone" else 100
        samples.extend(
            round(level * math.sin(2 * math.pi * 440 * i / RATE))
            for i in range(RATE * milliseconds // 1000)
        )
    with io.BytesIO() as out:
        with wave.open(out, "wb") as sound:
            sound.setnchannels(1)
            sound.setsampwidth(2)
            sound.setframerate(RATE)
            sound.writeframes(samples.tobytes())
        return out.getvalue()


def story(*gaps: int) -> bytes:
    parts = [("tone", 1000)]
    for gap in gaps:
        parts += [("quiet", gap), ("tone", 1000)]
    return wav(*parts)


@needs_ffmpeg
def test_share_longest_gap_and_long_gaps_are_measured_on_the_audio() -> None:
    found = measure_silence(story(500, 1100, 950), "legs")

    assert found.duration_ms == pytest.approx(6550, abs=20)
    assert found.share == pytest.approx(2550 / 6550, abs=0.01)
    assert found.longest_gap_ms == pytest.approx(1100, abs=15)
    assert (found.gaps_over_900ms, found.verdict) == (2, "PASS")


@needs_ffmpeg
@pytest.mark.parametrize(
    ("gaps", "verdict"),
    [
        ((950, 950, 950), "PASS"),
        ((950, 950, 950, 950), "FAIL"),  # more than three long gaps
        ((1300,), "FAIL"),  # one gap over 1200 ms
    ],
)
def test_the_walker_gap_gate(gaps, verdict) -> None:
    assert measure_silence(story(*gaps), "legs").verdict == verdict


@needs_ffmpeg
def test_other_families_are_measured_only_and_the_ends_count() -> None:
    sound = wav(("quiet", 1500), ("tone", 500), ("quiet", 2000))

    found = measure_silence(sound, "wings")

    assert (found.verdict, found.family, found.gaps_over_900ms) == ("NOT_GATED", "wings", 2)
    assert found.share == pytest.approx(0.875, abs=0.01)
    assert measure_silence(sound, None).family == "unknown"


def test_a_report_without_a_duration_is_unreadable() -> None:
    with pytest.raises(SilenceUnreadable):
        read_report("nothing", "legs")


class _Pipeline:
    def run(self, _source, **_kwargs):
        report = SimpleNamespace(
            technical_ok=True, consistency_ok=True, safety_ok=True, finding_codes=()
        )
        scenes = (SimpleNamespace(index=1, start_ms=0), SimpleNamespace(index=2, start_ms=1600))
        return SimpleNamespace(
            video=b"video", report=report, motion_family="legs", voice_tempo=0.91,
            plan=SimpleNamespace(scenes=scenes),
        )


def _render(silence, monkeypatch, caplog):
    module = "sketch2life.infrastructure.story_video.pipeline_renderer"
    monkeypatch.setattr(
        f"{module}.build_video_evidence",
        lambda *_args, **_kwargs: __import__(
            "sketch2life.application.services.video_manifest_builder", fromlist=["VideoEvidence"]
        ).VideoEvidence(None, "a" * 64, "a" * 64, None),
    )
    renderer = PipelineVideoRenderer(
        pipeline=_Pipeline(),  # type: ignore[arg-type]
        reader=SimpleNamespace(read=lambda _request: "SOURCE"),
        safety=lambda _request: VideoAssetReceipts(None, "run"),  # type: ignore[arg-type]
        silence=silence,
    )
    with caplog.at_level(logging.INFO, logger=module):
        return renderer.render(VideoRenderRequest("gen-1", "run", "rev-1", "a" * 64, 0, "job-1"))


def test_a_failing_verdict_is_recorded_beside_the_manifest_and_blocks_nothing(
    monkeypatch, caplog
) -> None:
    report = (
        "Duration: 00:00:10.00\nsilence_start: 1\nsilence_end: 2.5 | silence_duration: 1.5"
    )

    answer = _render(lambda _mp4, family: read_report(report, family), monkeypatch, caplog)

    assert answer.safety_passed and answer.technical_passed and answer.content == b"video"
    assert answer.technical_validation_measurements == {
        "schema_version": "sketch2life.video-technical-measurements.v1",
        "raw_silence_share": 0.15, "longest_gap_ms": 1500,
        "gaps_over_900ms": 1, "voice_rate": 0.91,
    }
    assert answer.evidence.narration_silence == {
        "duration_ms": 10000, "share": 0.15, "longest_gap_ms": 1500, "gaps_over_900ms": 1,
        "family": "legs", "verdict": "FAIL", "long_gap_middles_ms": (1750,),
    }
    assert "video_narration_silence generation=gen-1 family=legs" in caplog.text
    assert "verdict=FAIL" in caplog.text
    (alert,) = [row for row in caplog.records if "operational_alert" in row.getMessage()]
    assert alert.levelno == logging.ERROR
    assert alert.getMessage() == (
        "operational_alert code=VIDEO_NARRATION_PACING_GATE_FAILED generation=gen-1 scenes=2 "
        "longest_gap_ms=1500 gaps_over_900ms=1 raw_silence_share=0.1500 rate=0.91"
    )


@pytest.mark.parametrize("family", ["legs", "wings"])
def test_a_run_that_passes_or_is_not_gated_raises_no_alert(family, monkeypatch, caplog) -> None:
    gap = 0.5 if family == "legs" else 1.5
    report = f"Duration: 00:00:10.00\nsilence_start: 1\nsilence_end: {1 + gap}"

    answer = _render(lambda _mp4, _family: read_report(report, family), monkeypatch, caplog)

    assert answer.content == b"video"
    assert "operational_alert" not in caplog.text


def test_a_measurement_that_fails_leaves_the_video_as_it_is(monkeypatch, caplog) -> None:
    def broken(_mp4, _family):
        raise SilenceUnreadable("VIDEO_SILENCE_UNREADABLE")

    answer = _render(broken, monkeypatch, caplog)

    assert answer.content == b"video" and answer.safety_passed
    assert answer.technical_validation_measurements is None
    assert answer.evidence.narration_silence is None
    assert "video_narration_silence_unmeasured code=VIDEO_MEASUREMENTS_ERROR generation=gen-1" in caplog.text
