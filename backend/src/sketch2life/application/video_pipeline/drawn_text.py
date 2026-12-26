"""Expected text from the confirmed revision and the backend's prepared subject."""

from collections.abc import Mapping, Sequence

from sketch2life.application.video_pipeline.age_profile import FPS
from sketch2life.application.video_pipeline.ports import SceneRenderJob, VideoSource
from sketch2life.domain.drawn_part_words import (
    LESSON_PART_WORDS,
    PART_WORDS,
    PLANT_BARK_LABEL,
    part_words_for_subject,
    template_part_words,
)
from sketch2life.domain.drawn_text_check import ExpectedDrawnText, longest_part_word
from sketch2life.domain.layer_beats import scene_facts
from sketch2life.domain.layer_scene import INVITATION_TEXT, MOVE_WORDS, Subject, plan_scene


def expected_drawn_text(
    source: VideoSource, jobs: Sequence[SceneRenderJob], subjects: Mapping[int, Subject],
) -> ExpectedDrawnText:
    learning = source.learning or {}
    rows = {
        row.get("scene_index", index): row
        for index, row in enumerate(learning.get("scenes", ()), 1)
    }
    main = next((item.label for item in source.subjects if item.role == "main"), "")
    eligible = part_words_for_subject(main)
    reading = set(source.main_subject_parts)
    reading.update(part for subject in subjects.values() for part in subject.parts)
    template = template_part_words(main)
    subject_parts = template | {
        part for phrase in reading
        if (part := longest_part_word(phrase.lower(), PART_WORDS)) is not None
    }
    if any(subject.plant and PLANT_BARK_LABEL in subject.parts for subject in subjects.values()):
        subject_parts = subject_parts | {PLANT_BARK_LABEL}
        eligible = eligible | {PLANT_BARK_LABEL}
    narrations = {index: row["narration"] for index, row in rows.items()}
    phrases = {
        index: (
            *sorted(subject_parts), str(row.get("part") or ""),
            *(str(fact.get("part") or "") for fact in scene_facts(learning, index)),
        )
        for index, row in rows.items()
    }
    # A lesson's own word (a hat, a wagon) is in no reading of the drawing; it is eligible
    # where the story names it for a subject that may carry it.
    subject_parts = subject_parts | (
        LESSON_PART_WORDS & eligible
        & {phrase for named in phrases.values() for phrase in named}
    )
    limits = {}
    for job in jobs:
        index = job.scene.index
        subject = subjects.get(index)
        if subject is None:
            continue
        scene = plan_scene(
            beats=job.beats, subject=subject,
            duration_ms=round(job.scene.target_frames * 1000 / FPS),
            age_months=source.age_months, is_first=index == 1, is_last=index == job.scene_count,
        )
        limits[index] = max(
            (event.count for event in scene.events if event.template == "count"), default=0,
        )
    return ExpectedDrawnText(
        approved_narration=" ".join(" ".join(narrations.values()).split()),
        scene_part_words=phrases,
        name=None,
        subject=source.confirmed_subject,
        move_words=MOVE_WORDS,
        invitation=INVITATION_TEXT,
        subject_part_words=eligible.intersection(subject_parts),
        scene_narrations=narrations,
        numeric_badge_limits=limits,
    )
