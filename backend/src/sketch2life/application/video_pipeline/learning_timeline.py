"""The video timeline of a confirmed learning script (FEAT-094 phase 4): no second writing model.

Every spoken line is the narration the adult confirmed. Scenery comes from approved place codes.
The timeline still passes ``parse_timeline`` and keeps the usual text and timing rules.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from sketch2life.application.video_pipeline.age_profile import AgeBandProfile
from sketch2life.application.video_pipeline.ports import VideoSource
from sketch2life.application.video_pipeline.story_timeline import (
    StoryTimeline,
    TimelineError,
    parse_timeline,
)
from sketch2life.application.video_pipeline.timeline_planner import assign_timing
from sketch2life.domain.learning_script import (
    LearningScriptError,
    fits_voice,
    scene_seconds_for,
    voice_tempo_of,
)
from sketch2life.domain.story_video.approved_catalogue import nearest_place, place_description

# FEAT-094 phase 5: subjects hung in front of tree trunks when the background had nowhere to stand.
GROUND_CLAUSE: Final = " Open flat ground in the lower third."
PLAIN_SETTING: Final = "A calm open place under a soft sky"
STYLE_PREFIX: Final = (
    "Full-frame crayon illustration to every edge, waxy strokes. Empty scenery with nothing alive:"
)

# Narration only, one adult voice (BR-24); scenes of up to seven seconds for the youngest band.
# Caption rates are the age
# bands'. The speech rate is what the voice measured in the live runs (about 16 letters a second);
# it only plans the line windows, and the measured audio places every line (FEAT-098).
LEARNING_PROFILES: Final = (
    AgeBandProfile("36-71", 36, 71, 5, 7, 23, 0, 0, 3, 14.0, 18.0, 14.0),
    AgeBandProfile("72-107", 72, 107, 6, 10, 32, 0, 0, 3, 14.0, 18.0, 18.0),
    AgeBandProfile("108-120", 108, 120, 7, 10, 32, 0, 0, 3, 14.0, 18.0, 18.0),
)


def learning_profile(age_months: int, *, scene_count: int | None = None) -> AgeBandProfile:
    for profile in LEARNING_PROFILES:
        if profile.min_months <= age_months <= profile.max_months:
            # Five-scene plots keep the speech and caption rules of their age band.
            return replace(profile, scene_count=5) if scene_count == 5 else profile
    raise ValueError("AGE_MONTHS_OUT_OF_RANGE")


def profile_for_learning_source(source: VideoSource) -> AgeBandProfile:
    scenes = (source.learning or {}).get("scenes", [])
    directed = len(scenes) == 5 and all(scene.get("direction") for scene in scenes)
    return learning_profile(source.age_months, scene_count=5 if directed else None)


def _background(code: str) -> str:
    return f"{STYLE_PREFIX} {place_description(code)}.{GROUND_CLAUSE}"


def timeline_from_learning(source: VideoSource) -> StoryTimeline:
    """The validated timeline of ``source.learning``, or ``TimelineError``."""

    learning = source.learning
    if not learning:
        raise TimelineError("TIMELINE_SCRIPT_MISSING")
    profile = profile_for_learning_source(source)
    subject_ids = [item.entity_id for item in source.subjects]
    main = next((item.entity_id for item in source.subjects if item.role == "main"), None)
    if main is None:
        raise TimelineError("TIMELINE_MAIN_SUBJECT_UNKNOWN")
    draft = {
        "title": learning.get("title"),
        "scenes": [
            {
                "title": scene["title"],
                "action": scene["narration"],
                "visual_prompt": scene["action_en"],
                "background_prompt": _background(nearest_place(scene["setting_en"])),
                "narration": scene["narration"],
                "dialogue": [],
                "subjects": subject_ids,
                "interactions": [],
            }
            for scene in learning["scenes"]
        ],
    }
    # The five-scene video of the youngest band gives each scene the length its narration needs.
    try:
        tempo = voice_tempo_of(learning)
    except LearningScriptError:
        raise TimelineError("TIMELINE_VOICE_TEMPO_INVALID") from None
    seconds = (
        scene_seconds_for(
            [scene["narration"] for scene in learning["scenes"]], profile.scene_seconds,
            voice_tempo=tempo,
        )
        if fits_voice(profile.scene_count, profile.scene_seconds)
        else None
    )
    return parse_timeline(
        assign_timing(profile, draft, seconds=seconds), profile=profile,
        entity_ids=subject_ids, main_entity_id=main,
    )


__all__ = [
    "GROUND_CLAUSE",
    "LEARNING_PROFILES",
    "PLAIN_SETTING",
    "STYLE_PREFIX",
    "learning_profile",
    "profile_for_learning_source",
    "timeline_from_learning",
]
