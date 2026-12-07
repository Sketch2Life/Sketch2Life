"""Raw silence of the assembled narration of one video, as a listener hears it (owner decision of
2026-12-03): ``ffmpeg silencedetect`` at -40 dB on the audio of the final file, whose only sound is
the narration. Every silent stretch counts, the ones at the start and at the end included.

A failing verdict is logged and raises an alert (owner decision of 2026-12-03). Pacing is a quality
measure, so nothing here blocks or fails a video.
"""

from __future__ import annotations

import re
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

NOISE_DB: Final = -40
# The shortest stretch the detector reports; the value of the owner's measurements.
SHORTEST_SILENCE_SECONDS: Final = 0.05
LONG_GAP_MS: Final = 900
MOST_GAP_MS: Final = 1200
MOST_LONG_GAPS: Final = 3
# The renderer's motion family of a four-legged walker (``walker4`` of the story writer).
GATED_RENDERER_FAMILY: Final = "legs"
PASS: Final = "PASS"
FAIL: Final = "FAIL"
NOT_GATED: Final = "NOT_GATED"
UNREADABLE: Final = "VIDEO_SILENCE_UNREADABLE"

_DURATION = re.compile(r"Duration: (\d+):(\d\d):(\d\d(?:\.\d+)?)")
_START = re.compile(r"silence_start: (-?\d+(?:\.\d+)?)")
_END = re.compile(r"silence_end: (-?\d+(?:\.\d+)?)")


class SilenceUnreadable(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class NarrationSilence:
    duration_ms: int
    share: float  # silent time over the whole duration
    longest_gap_ms: int
    gaps_over_900ms: int
    family: str  # the renderer's motion family, or "unknown"
    verdict: str  # PASS or FAIL for a gated family, else NOT_GATED
    long_gap_middles_ms: tuple[int, ...] = ()  # where each gap over 900 ms is, on the file's clock


def measure_silence(
    media: bytes,
    family: str | None,
    *,
    ffmpeg: str = "ffmpeg",
    run: Callable[..., Any] = subprocess.run,
) -> NarrationSilence:
    """``media`` is anything ffmpeg reads (the final MP4, or a WAV)."""

    with tempfile.TemporaryDirectory(prefix="s2l-silence-") as folder:
        source = Path(folder) / "media"
        source.write_bytes(media)
        done = run(
            [
                ffmpeg, "-hide_banner", "-nostats", "-i", str(source), "-vn", "-af",
                f"silencedetect=noise={NOISE_DB}dB:d={SHORTEST_SILENCE_SECONDS}",
                "-f", "null", "-",
            ],
            capture_output=True,
            timeout=120,
            check=False,
        )
    if done.returncode != 0:
        raise SilenceUnreadable(UNREADABLE)
    return read_report(done.stderr.decode("utf-8", "replace"), family)


def read_report(report: str, family: str | None) -> NarrationSilence:
    length = _DURATION.search(report)
    if length is None:
        raise SilenceUnreadable(UNREADABLE)
    hours, minutes, seconds = length.groups()
    total = int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    if total <= 0:
        raise SilenceUnreadable(UNREADABLE)
    starts = [max(float(value), 0.0) for value in _START.findall(report)]
    ends = [float(value) for value in _END.findall(report)]
    if len(ends) < len(starts):
        ends.append(total)  # silent to the very end
    spans = [(start, min(end, total)) for start, end in zip(starts, ends, strict=True)]
    gaps = [round((end - start) * 1000) for start, end in spans]
    long_middles = tuple(
        round((start + end) * 500)
        for (start, end), gap in zip(spans, gaps, strict=True)
        if gap > LONG_GAP_MS
    )
    longest = max(gaps, default=0)
    over = sum(gap > LONG_GAP_MS for gap in gaps)
    verdict = NOT_GATED
    if family == GATED_RENDERER_FAMILY:
        verdict = PASS if longest <= MOST_GAP_MS and over <= MOST_LONG_GAPS else FAIL
    return NarrationSilence(
        duration_ms=round(total * 1000),
        share=round(min(sum(gaps) / (total * 1000), 1.0), 4),
        longest_gap_ms=longest,
        gaps_over_900ms=over,
        family=family or "unknown",
        verdict=verdict,
        long_gap_middles_ms=long_middles,
    )


__all__ = [
    "FAIL",
    "NOT_GATED",
    "PASS",
    "NarrationSilence",
    "SilenceUnreadable",
    "measure_silence",
    "read_report",
]
