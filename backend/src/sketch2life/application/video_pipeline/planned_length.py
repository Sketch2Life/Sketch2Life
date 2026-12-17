"""Estimate fitted learning-scene lengths from narration, without synthesizing audio."""

from collections.abc import Sequence

from sketch2life.application.video_pipeline.caption_plan import voice_chunks
from sketch2life.application.video_pipeline.orchestrator import (
    SENTENCE_PAUSE_MS,
    _LineAudioResult,
    _spread_fitted_padding,
)
from sketch2life.application.video_pipeline.story_timeline import TimelineLine
from sketch2life.application.video_pipeline.video_plan import ScenePlan, VideoPlan
from sketch2life.domain.learning_script import LearningScriptError

ESTIMATE_MARGIN_SECONDS = 0.1
LEARNING_PLAN_OVER_BAND_LIMIT = "LEARNING_PLAN_OVER_BAND_LIMIT"


def planned_scene_seconds(narrations: Sequence[str], *, voice_tempo: float = 1.0) -> list[float]:
    """Use the video planner's fitting algorithm with synthetic clause durations."""
    scenes = []
    slots = {}
    for index, text in enumerate(narrations, 1):
        line = TimelineLine(text, 100, 100, None)
        scene = ScenePlan(index, str(index), 0, 168, 0, 0, "", "", "", (), (), (), (line,))
        scenes.append(scene)
        chunks = tuple(
            (b"", 0, 0, round(sum(ch.isalnum() for ch in clause) * 1000 / (15.74 * voice_tempo)))
            for clause in voice_chunks(text)
        )
        result = _LineAudioResult(line, "narration", index, chunks)
        slots[index, text] = (result, result.slots({}, 14.0, SENTENCE_PAUSE_MS))
    plan = VideoPlan("", "", "", "", "", 168 * len(scenes), tuple(scenes))
    frames, _, _ = _spread_fitted_padding(plan, slots)
    return [frames[scene.index] / 24 for scene in scenes]


def planned_total_seconds(narrations: Sequence[str], *, voice_tempo: float = 1.0) -> float:
    return sum(planned_scene_seconds(narrations, voice_tempo=voice_tempo))


def check_planned_length(
    narrations: Sequence[str], *, target_seconds: int, voice_tempo: float = 1.0
) -> None:
    """Check 1: refuse a script whose planned video is over the band target minus the margin."""
    limit = target_seconds - ESTIMATE_MARGIN_SECONDS + 1e-9
    if planned_total_seconds(narrations, voice_tempo=voice_tempo) > limit:
        raise LearningScriptError(LEARNING_PLAN_OVER_BAND_LIMIT)
