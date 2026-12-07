"""Chosen frames of an assembled MP4 as pictures, read with ffmpeg."""

from __future__ import annotations

import io
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Final

from PIL import Image

from sketch2life.application.video_pipeline.ports import VideoPipelineError

FAILED: Final = "VIDEO_FRAMES_UNREADABLE"
TIMEOUT_SECONDS: Final = 120
Runner = Callable[[Sequence[str]], None]


def _run(command: Sequence[str]) -> None:
    try:
        subprocess.run(  # noqa: S603 - fixed argv, no shell, paths are ours
            list(command), check=True, capture_output=True, timeout=TIMEOUT_SECONDS
        )
    except (OSError, subprocess.SubprocessError):
        raise VideoPipelineError(FAILED) from None


def extract_frames(mp4: bytes, numbers: Sequence[int], *, run: Runner = _run) -> list[Image.Image]:
    """The frames ``numbers`` (ascending) of exactly these bytes; every one or nothing."""

    wanted = "+".join(f"eq(n\\,{number})" for number in numbers)
    with tempfile.TemporaryDirectory(prefix="s2l-frames-") as folder:
        video = Path(folder) / "video.mp4"
        video.write_bytes(mp4)
        run((
            "ffmpeg", "-v", "error", "-nostdin", "-i", str(video),
            "-vf", f"select='{wanted}'", "-fps_mode", "passthrough",
            str(Path(folder) / "frame%03d.png"),
        ))
        found = sorted(Path(folder).glob("frame*.png"))
        if len(found) != len(numbers):
            raise VideoPipelineError(FAILED)
        frames = []
        for path in found:
            with Image.open(io.BytesIO(path.read_bytes())) as opened:
                frames.append(opened.convert("RGB"))
    return frames


__all__ = ["FAILED", "extract_frames"]
