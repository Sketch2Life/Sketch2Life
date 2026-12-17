"""Probe the delivered MP4 using a known tone as synthetic narration."""

import io
import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path

import pytest

from sketch2life.application.video_pipeline.caption_plan import Cue
from sketch2life.application.video_pipeline.ports import AssembleJob, PlacedChunk, SceneClip
from sketch2life.application.video_pipeline.video_plan import ScenePlan, VideoPlan
from sketch2life.infrastructure.story_video.ffmpeg_assembler import FfmpegAssembler
from sketch2life.infrastructure.story_video.typography import story_font


def test_only_narration_reaches_delivery(tmp_path: Path) -> None:
    ffmpeg, probe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not probe:
        pytest.skip("Requires FFmpeg and FFprobe")
    source = tmp_path / "scene.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=blue:s=1280x720:r=24:d=1",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=880:duration=1",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            str(source),
        ],
        check=True,
    )
    narration = io.BytesIO()
    with wave.open(narration, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(48000)
        wav.writeframes(
            b"".join(
                struct.pack("<h", int(5000 * math.sin(2 * math.pi * 440 * i / 48000)))
                for i in range(48000)
            )
        )
    scene = ScenePlan(1, "1", 0, 24, 0, 1, "", "", "", (), (), (), ())
    job = AssembleJob(
        VideoPlan("v", "a", "age", "main", "title", 24, (scene,)),
        [SceneClip(1, source.read_bytes(), 24, final=True)],
        [PlacedChunk(0, narration.getvalue(), 0, 0, 1000)],
        [Cue(0, 1000, "Hello", "narration")],
    )
    output = tmp_path / "delivery.mp4"
    output.write_bytes(FfmpegAssembler(executable=ffmpeg, subtitle_font=story_font()).assemble(job))
    tracks = subprocess.check_output(
        [
            probe,
            "-v",
            "error",
            "-select_streams",
            "a",
            "-show_entries",
            "stream=codec_type",
            "-of",
            "csv=p=0",
            str(output),
        ],
        text=True,
    )
    assert tracks.splitlines() == ["audio"]
    pcm = subprocess.check_output(
        [ffmpeg, "-v", "error", "-i", str(output), "-ar", "8000", "-ac", "1", "-f", "s16le", "-"]
    )
    samples: tuple[int, ...] = struct.unpack("<8000h", pcm[:16000])

    def amplitude(hz: int) -> float:
        return abs(sum(x * math.sin(2 * math.pi * hz * i / 8000) for i, x in enumerate(samples)))

    assert amplitude(440) > 100 * max(1, amplitude(880))
