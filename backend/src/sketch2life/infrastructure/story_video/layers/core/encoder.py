"""Frames to an MP4 clip with FFmpeg."""

from __future__ import annotations

import subprocess
import tempfile
from collections.abc import Iterable
from pathlib import Path

from PIL import Image

from sketch2life.application.video_pipeline.ports import VideoPipelineError


def encode_mp4(
    frames: Iterable[Image.Image],
    *,
    size: tuple[int, int],
    fps: int,
    executable: str = "ffmpeg",
    timeout: int = 300,
) -> bytes:
    """H.264, ``yuv420p``, no audio (the assembler adds the voice)."""

    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "scene.mp4"
        errors = Path(folder) / "ffmpeg.log"
        command = [
            executable,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{size[0]}x{size[1]}",
            "-r",
            str(fps),
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",  # FEAT-101: a clip is encoded once, quickly
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(target),
        ]
        with errors.open("wb") as log:
            try:
                process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=log)
            except OSError:
                raise VideoPipelineError("LAYER_ENCODER_UNAVAILABLE") from None
            assert process.stdin is not None
            try:
                for frame in frames:
                    process.stdin.write(frame.tobytes())
                process.stdin.close()
                code = process.wait(timeout=timeout)
            except (OSError, subprocess.TimeoutExpired):
                process.kill()
                process.wait()
                raise VideoPipelineError("LAYER_ENCODE_FAILED") from None
            except BaseException:
                process.kill()
                process.wait()
                raise
        if code != 0 or not target.is_file():
            raise VideoPipelineError("LAYER_ENCODE_FAILED")
        return target.read_bytes()


__all__ = ["encode_mp4"]
