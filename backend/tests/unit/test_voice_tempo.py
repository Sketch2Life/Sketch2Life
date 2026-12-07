"""The video voice tempo of the backend (owner decision of 2026-12-03): 1.0 or 0.91, from the stored
learning block, applied to every clause before it is measured, and never silently dropped."""

from __future__ import annotations

import io
import math
import shutil
import struct
import wave
from pathlib import Path

import pytest
from sketch2life.application.video_pipeline import planned_length
from sketch2life.application.video_pipeline.learning_timeline import timeline_from_learning
from sketch2life.application.video_pipeline.orchestrator import VideoPipeline
from sketch2life.application.video_pipeline.planned_length import (
    check_planned_length,
    planned_total_seconds,
)
from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.application.video_pipeline.story_timeline import TimelineError
from sketch2life.domain.learning_script import (
    LearningScriptError,
    scene_seconds_for,
    voice_tempo_of,
)
from sketch2life.infrastructure.story_video.ffmpeg_tempo import FfmpegVoiceTempo
from sketch2life.infrastructure.story_video.fixture_runner import render_config_hash
from test_video_layers_pipeline import (
    _Assembler,
    _draft,
    _Fits,
    _Generator,
    _Narration,
    _Prep,
    _Stretch,
    _Validator,
    learning_source,
)

LINE = "Na đi tới bãi cỏ xanh mát. Hoa vàng nở trên bãi cỏ rộng. Bông hoa đợi Na ở phía trước."


def tone(seconds: float = 1.0, rate: int = 24_000) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(b"".join(
            struct.pack("<h", int(8000 * math.sin(2 * math.pi * 220 * i / rate)))
            for i in range(int(seconds * rate))
        ))
    return out.getvalue()


def length(data: bytes) -> int:
    with wave.open(io.BytesIO(data), "rb") as reader:
        return reader.getnframes()


def source(**tempo):
    made = learning_source()
    for scene in made.learning["scenes"]:
        scene["narration"] = LINE
    made.learning.update(tempo)
    return made


def run(made, **ports):
    narration, assembler = _Narration(seconds_per_letter=21.6 / 340), _Assembler()
    result = VideoPipeline(
        timeline_generator=_Generator(_draft()), preparation=_Prep(), renderer=_Fits(),
        narration=narration, assembler=assembler, validator=_Validator(), **ports,
    ).run(made)
    return result, assembler


@pytest.mark.parametrize("learning", [None, {}, {"scenes": []}])
def test_a_block_without_a_tempo_is_spoken_as_synthesized(learning):
    assert voice_tempo_of(learning) == 1.0


@pytest.mark.parametrize("value", [0.9, 0.95, 0.88, 1.1, 0, True, "0.91", None])
def test_any_other_tempo_is_refused_everywhere(value):
    with pytest.raises(LearningScriptError, match="LEARNING_VOICE_TEMPO_INVALID"):
        voice_tempo_of({"voice_tempo": value})
    with pytest.raises(TimelineError, match="TIMELINE_VOICE_TEMPO_INVALID"):
        timeline_from_learning(source(voice_tempo=value))
    stretch = _Stretch()
    with pytest.raises(VideoPipelineError, match="VIDEO_NARRATION_TEMPO_INVALID"):
        run(source(voice_tempo=value), voice_tempo=stretch)
    assert stretch.tempos == []


def test_the_planned_length_and_the_scene_lengths_use_the_stored_tempo(monkeypatch):
    narrations = [LINE] * 5

    slower = scene_seconds_for(narrations, 7, voice_tempo=0.91)
    assert sum(slower) >= sum(scene_seconds_for(narrations, 7))
    # The caption reading time bounds most slots: a slower voice seldom plans longer, never shorter.
    assert planned_total_seconds(narrations, voice_tempo=0.91) >= planned_total_seconds(narrations)
    asked = []

    def planned(lines, *, voice_tempo=1.0):
        asked.append(voice_tempo)
        return 36.0 if voice_tempo == 0.91 else 30.0

    monkeypatch.setattr(planned_length, "planned_total_seconds", planned)
    check_planned_length(narrations, target_seconds=35)
    with pytest.raises(LearningScriptError, match="LEARNING_PLAN_OVER_BAND_LIMIT"):
        check_planned_length(narrations, target_seconds=35, voice_tempo=0.91)
    assert asked == [1.0, 0.91]


def test_every_clause_is_stretched_once_before_it_is_placed():
    stretch = _Stretch()
    slow, slow_track = run(source(voice_tempo=0.91), voice_tempo=stretch)
    plain, plain_track = run(source(), voice_tempo=_Stretch())

    assert slow.voice_tempo == 0.91 and plain.voice_tempo == 1.0
    assert stretch.tempos == [0.91] * len(slow_track.job.chunks)
    assert sum(c.duration_ms for c in slow_track.job.chunks) > 1.05 * sum(
        c.duration_ms for c in plain_track.job.chunks)
    assert 30_000 <= slow.plan.total_ms <= 38_000


@pytest.mark.parametrize("value", [{}, {"voice_tempo": 1.0}])
def test_the_tempo_step_is_not_used_at_one(value):
    stretch = _Stretch()

    run(source(**value), voice_tempo=stretch)

    assert stretch.tempos == []


def test_a_slow_story_never_renders_without_a_working_tempo_step():
    with pytest.raises(VideoPipelineError, match="VIDEO_NARRATION_TEMPO_UNAVAILABLE"):
        run(source(voice_tempo=0.91))

    class Broken:
        def stretch(self, wav, tempo):
            raise VideoPipelineError("VIDEO_NARRATION_TEMPO_FAILED")

    with pytest.raises(VideoPipelineError, match="VIDEO_NARRATION_TEMPO_FAILED"):
        run(source(voice_tempo=0.91), voice_tempo=Broken())


def test_the_config_hash_names_the_tempo():
    assert render_config_hash(1.0) != render_config_hash(0.91)


def test_the_adapter_runs_atempo_without_a_shell_and_keeps_the_format():
    commands = []

    def runner(command):
        commands.append(list(command))
        Path(command[-1]).write_bytes(tone(1 / 0.91))

    made = FfmpegVoiceTempo(runner=runner).stretch(tone(), 0.91)

    assert commands[0][commands[0].index("-filter:a") + 1] == "atempo=0.91"
    assert commands[0][commands[0].index("-ar") + 1] == "24000"
    assert length(made) == length(tone(1 / 0.91))
    assert FfmpegVoiceTempo(runner=runner).stretch(tone(), 1.0) == tone() and len(commands) == 1


@pytest.mark.parametrize("output", [None, b"not a wav", "unstretched", "other rate"])
def test_the_adapter_fails_closed(output):
    def runner(command):
        if output is None:
            return
        made = {"unstretched": tone(), "other rate": tone(1 / 0.91, 16_000)}.get(output, output)
        Path(command[-1]).write_bytes(made)

    with pytest.raises(VideoPipelineError, match="VIDEO_NARRATION_TEMPO_FAILED"):
        FfmpegVoiceTempo(runner=runner).stretch(tone(), 0.91)
    with pytest.raises(VideoPipelineError, match="VIDEO_NARRATION_TEMPO_INVALID"):
        FfmpegVoiceTempo(runner=runner).stretch(tone(), 0.9)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is not installed")
def test_real_ffmpeg_makes_a_tone_longer_by_the_tempo():
    made = FfmpegVoiceTempo().stretch(tone(2.0), 0.91)

    assert length(made) == pytest.approx(length(tone(2.0)) / 0.91, rel=0.02)
