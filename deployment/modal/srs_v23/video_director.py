"""Compatibility entry point for the video story writer."""

from __future__ import annotations

import learning_story as ls
from story_lint import NAMES, _THINGS, review_plot

from story_writer.checks import (
    QUESTIONS, REVIEW_LENGTH, _REVIEWER, _review, _plot_review,
    _ABOUT_THE_PICTURE, _ANIMAL_VI, _DROPPED, _FEELINGS, _NAME_CUE, _NAME_STOP, _OBJECT_INTENT,
    _PART_ACTION, _PART_ALIASES, _PART_AS_ACTOR, _PART_FUNCTION, _PART_NAMES, _PART_PREFIX,
    _PART_START, _PART_WORDS, _PLOT_BLOCKED_PATH, _PLOT_CLAUSES, _PLOT_UNSHOWABLE_GESTURE,
    _PLOT_UNSUPPORTED, _QUANTITY, _REPEATED_LINK, _STATIC_PART, _UNDRAWABLE_ACTION,
    _VIETNAMESE_LETTERS, _adult_name, _bare_plot_part, _code_problems, _collect_plot, _count,
    _fits_narration, _may_be_shown, _named, _narration, _part_count, _part_visible,
    _picture_action, _plot_actor, _plot_has_terms, _plot_line_issues, _plot_lines,
    _plot_name_problem, _plot_picture_problem, _plot_sentence, _quality_replacement, _says,
    _sentence_problem, _unfinished, _usable_sentence,
)
from story_writer.fallback import (
    _CRAWLER_BEATS, _FALLBACK_BEATS, _LIGHT_CUES, _PLACE_CUES, _TARGETS, _fallback_beats,
    _fallback_fact, _plot_fallback,
)
from story_writer.kinds import (
    _AIR_VEHICLE, _AQUATIC, _BIRD, _CRAWLER, _CRAWLER_DIRECTION, _FLIGHT, _INSECT, _NONLIVING,
    _PLANT, _PLOT_DIRECTIONS, _TRAVEL, _VEHICLE, _WALKER, _WATER_VEHICLE, _nonliving,
    _plot_direction, _subject_kind,
)
from story_writer.pipeline import (
    _LOG, _NON_PLOT_REWRITES, _direct, _direct_plot, _log_scene, generate,
)
from story_writer.plan import (
    ARC, SENTENCES_A_SCENE, STORY_KEYS, _ADULT_NAME_FIELDS, _Plan, _idea_text,
    _lesson_statements, _make_plot_plan, _observed_facts, _part_lesson_statement,
    _plot_fact_words, _plot_facts, _plot_input, _short_lesson_statement,
)
from story_writer.preview import preview_plot_prompt
from story_writer.review import (
    REVIEW_INPUT_SCHEMA, REVIEW_RESULT_SCHEMA, _improve_plot, _scene_to_review, _texts, review_input, review_scenes,
)
from story_writer.staging import (
    ALLOWED_MOVES, MOST_PROPS, PLACE_SCENERY, PLAIN_BACKGROUND, SIDES, SIZES, _FALLBACK_MOVES,
    _FLAGS, _NOT_A_PLACE, _PLOT_PROPS, _SCENERY, _SHOWN, _allowed_move, _assemble, _english,
    _head, _own_words, _paintable, _plot_directions, _props, _scene_schema, _scenery, _shows,
    _shows_a_place,
)
from story_writer.write import (
    MAX_SCENE_TEXT, MOST_OWN_WORDS, WRITING_LENGTH, _DIRECTOR, _PLOT_FIXES, _PROBLEMS,
    _plot_prompt, _read_plot, _write,
)


__all__ = [
    "PLACE_SCENERY", "PLAIN_BACKGROUND", "QUESTIONS", "generate", "preview_plot_prompt", "review_input", "review_scenes",
]


if __name__ == "__main__":
    from story_writer.preview import main

    main()
