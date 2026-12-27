"""``VoiceTempoPort`` with ffmpeg's ``atempo``: one narration clause slowed with its pitch kept
(owner decision of 2026-12-03). The command runs without a shell; any doubt about the result
fails the run, which never falls back to the unstretched voice.
"""

from __future__ import annotations

import io
import tempfile
import wave
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Final

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.domain.learning_script import VOICE_TEMPOS
from sketch2life.infrastructure.story_video.ffmpeg_assembler import subprocess_runner

FAILED: Final = "VIDEO_NARRATION_TEMPO_FAILED"
# How far the stretched length may be from ``length / tempo``: the larger of the two.
_LENGTH_TOLERANCE_SHARE: Final = 0.03
_LENGTH_TOLERANCE_SECONDS: Final = 0.06
Runner = Callable[[Sequence[str]], None]


def _format(data: bytes) -> tuple[int, int, int, int]:
    with wave.open(io.BytesIO(data), "rb") as reader:
        return (
            reader.getnchannels(), reader.getsampwidth(), reader.getframerate(), reader.getnframes()
        )


class FfmpegVoiceTempo:
    def __init__(self, *, executable: str = "ffmpeg", runner: Runner = subprocess_runner) -> None:
        self._executable = executable
        self._runner = runner

    def stretch(self, wav: bytes, tempo: float) -> bytes:
        if tempo not in VOICE_TEMPOS:
            raise VideoPipelineError("VIDEO_NARRATION_TEMPO_INVALID")
        return self.pace(wav, tempo)

    def pace(self, wav: bytes, tempo: float) -> bytes:
        """Slow fast narration to fill time already reserved in the video."""

        if not 0.72 <= tempo <= 1.0:
            raise VideoPipelineError("VIDEO_NARRATION_TEMPO_INVALID")
        if tempo == 1.0:
            return wav
        try:
            channels, width, rate, frames = _format(wav)
            if width != 2 or frames == 0:
                raise VideoPipelineError(FAILED)
            with tempfile.TemporaryDirectory(prefix="s2l-tempo-") as folder:
                source, target = Path(folder) / "in.wav", Path(folder) / "out.wav"
                source.write_bytes(wav)
                self._runner([
                    self._executable, "-v", "error", "-nostdin", "-y", "-i", str(source),
                    "-filter:a", f"atempo={tempo}", "-c:a", "pcm_s16le", "-ar", str(rate),
                    "-ac", str(channels), str(target),
                ])
                stretched = target.read_bytes()
            made = _format(stretched)
        except (VideoPipelineError, OSError, EOFError, wave.Error):
            raise VideoPipelineError(FAILED) from None
        expected = frames / tempo
        tolerance = max(expected * _LENGTH_TOLERANCE_SHARE, rate * _LENGTH_TOLERANCE_SECONDS)
        if made[:3] != (channels, width, rate) or abs(made[3] - expected) > tolerance:
            raise VideoPipelineError(FAILED)
        return stretched


__all__ = ["FfmpegVoiceTempo"]
