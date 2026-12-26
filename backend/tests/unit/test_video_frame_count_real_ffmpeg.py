"""Verify that both story-video mux passes preserve every decodable frame."""

from __future__ import annotations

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

FFMPEG_71 = (
    Path(__file__).resolve().parents[2]
    / ".venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe"
)


@pytest.fixture(params=["path", "7.1"], ids=["ffmpeg-path", "ffmpeg-7.1"])
def ffmpeg(request: pytest.FixtureRequest) -> str:
    if request.param == "7.1":
        if not FFMPEG_71.is_file():
            pytest.skip(f"FFmpeg 7.1 binary is missing at {FFMPEG_71}")
        return str(FFMPEG_71)

    executable = shutil.which("ffmpeg")
    if executable is None:
        pytest.skip("FFmpeg executable is missing from PATH")
    return executable


def _count_frames(ffprobe: str, path: Path) -> int:
    result = subprocess.run(
        [
            ffprobe, "-v", "error", "-count_frames", "-select_streams", "v",
            "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(path),
        ],
        check=True, capture_output=True, text=True,
    )
    return int(result.stdout.strip())


def _narration_wav() -> bytes:
    audio = io.BytesIO()
    with wave.open(audio, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(48000)
        wav.writeframes(b"".join(
            struct.pack("<h", int(5000 * math.sin(2 * math.pi * 440 * i / 48000)))
            for i in range(48000)
        ))
    return audio.getvalue()


@pytest.mark.parametrize("total", [775, 250, 776])
def test_real_assembler_frame_counts(tmp_path: Path, ffmpeg: str, total: int) -> None:
    ffprobe = shutil.which("ffprobe")
    if ffprobe is None:
        pytest.skip("ffprobe executable is missing from PATH")

    boundaries = [round(total * i / 5) for i in range(6)]
    scenes = tuple(
        ScenePlan(
            index=i + 1,
            scene_id=str(i + 1),
            start_frame=boundaries[i],
            target_frames=boundaries[i + 1] - boundaries[i],
            hold_frames=0,
            seed=1,
            title="",
            visual_prompt="",
            background_prompt="",
            subjects=(),
            interactions=(),
            ladders=(),
            lines=(),
        )
        for i in range(5)
    )
    plan = VideoPlan("v", "a", "age", "main", "title", total, scenes)

    source = tmp_path / "source.mp4"
    source_frames = max(scene.target_frames for scene in scenes) + 1
    subprocess.run(
        [
            ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=1280x720:r=24",
            "-frames:v", str(source_frames), "-c:v", "libx264rgb", "-threads", "2", "-qp", "0",
            str(source),
        ],
        check=True, capture_output=True,
    )
    video = source.read_bytes()
    job = AssembleJob(
        plan=plan,
        clips=[
            SceneClip(scene.index, video, source_frames, final=True, text_free_video=video)
            for scene in scenes
        ],
        chunks=[PlacedChunk(0, _narration_wav(), 0, 0, 1000)],
        cues=[Cue(0, 1000, "Hello world", "narration")],
        text_free_check=True,
    )

    result = FfmpegAssembler(executable=ffmpeg, subtitle_font=story_font()).assemble_recorded(job)

    outputs = {
        "master": result.published_master,
        "clean": result.text_free_video,
        "delivery": result.video,
    }
    counts = {}
    for name, data in outputs.items():
        assert data is not None, f"Assembler did not return {name}"
        path = tmp_path / f"{name}.mp4"
        path.write_bytes(data)
        counts[name] = _count_frames(ffprobe, path)

    print(f"Planned {plan.total_frames} frames, decoded {counts}")
    assert counts == dict.fromkeys(outputs, plan.total_frames)
