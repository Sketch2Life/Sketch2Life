"""Build and submit story drafting and rewrite requests."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

import learning_story as ls

from story_writer.checks import _says
from story_writer.kinds import _nonliving, _plot_direction, _subject_kind
from story_writer.plan import _ADULT_NAME_FIELDS, ARC, STORY_KEYS, _idea_text
from story_writer.prompts import prompt_text
from story_writer.staging import ALLOWED_MOVES, _scene_schema

if TYPE_CHECKING:
    from story_writer.plan import _Plan


MOST_OWN_WORDS = 10


MAX_SCENE_TEXT = 240


WRITING_LENGTH = 3_600


_DIRECTOR = (
    prompt_text("writer", "system")
)


_PROBLEMS = {
    "new_claim": "The narration adds knowledge absent from the facts.",
    "age_unfit": "The wording or length is unsuitable for the age.",
    "mismatch": "The background, props or movement contradict the narration.",
    "unsafe": "Remove frightening, dangerous or private material.",
    "TEXT": "Remove banned words, questions, fragments or references to the child as a character.",
    "UNFINISHED": "Write a complete statement.",
    "FACT_REPEAT": "Avoid repeating facts or adding part-related knowledge.",
    "BACKGROUND": "Describe a place and a few visible details in English in background_en. "
    "Omit people, animals, drawing marks, paper and frames.",
    "REPEAT": "Tell a new event rather than repeating the facts.",
    "META": "Describe what the subject does in the scene without mentioning the drawing, paper, "
    "frame or audience.",
    "LONG": "Keep the narration within story_words.",
    "PICTURE_ENTITY": "Remove any animal that is not in the drawing.",
    "PICTURE_ACTION": "Describe only visible actions. The drawing cannot change pose, lie, sit, "
    "sleep, shut its eyes, jump, touch, butt, sniff, lick, hold, kick or play with objects. "
    "Avoid passing through fences or entering buildings. Mention a gate only if shown.",
    "unreviewed": "Rewrite the narration to be clear and simple.",
}


def _write(
    plan: _Plan,
    numbers: Sequence[int],
    generate_json: ls.GenerateJson,
    problems: Mapping[int, Sequence[str]],
    *,
    titled: bool,
) -> tuple[dict[str, Any], dict[int, dict[str, Any]]]:
    most = plan.block["max_words"]
    scenes = ls._object(
        {f"scene_{n}": _scene_schema(plan.free(n), max(4, plan.room(n)), most) for n in numbers}
    )
    head = {
        "title": ls._string(70, 3),
        "own_words_en": {"type": "array", "maxItems": MOST_OWN_WORDS, "items": ls._string(30, 2)},
    }
    schema = ls._object({**(head if titled else {}), "scenes": scenes})
    asked = [
        {
            "scene": n,
            "facts": plan.facts_of(n),
            "story_sentences": plan.free(n),
            "story_words": max(4, plan.room(n)),
            **({"fix": [f"{code}: {_PROBLEMS.get(code, code)}" for code in problems[n]]} if n in problems else {}),
        }
        for n in numbers
    ]
    age = plan.data["child_age_months"]
    lesson = {
        key: plan.data[key]
        for key in ("lesson_direction", "lesson_subject_learning_notes", "primary_activity")
        if plan.data.get(key)
    }
    lesson_rule = (
        prompt_text("writer", "teacher_guidance")
        if lesson else ""
    )
    prompt = (
        lesson_rule +
        prompt_text("writer", "fact_based_story")
        + (prompt_text("writer", "nonliving_subject")
           if _nonliving(plan.subject) else prompt_text("writer", "living_subject")) +
        prompt_text("writer", "no_fact_repetition")
        + (prompt_text("writer", "observation_facts")
           if plan.observation else "")
        + prompt_text("writer", "background_and_props")
        + (prompt_text("writer", "subject_vocabulary")
           if titled else "")
        + prompt_text("writer", "legacy_moves").format(moves=', '.join(ALLOWED_MOVES))
        + prompt_text("writer", "legacy_stage").format(age_rules=ls._age_rules(age, script=True))
        + ls._data_block(
            {
                "subject": plan.subject,
                "visible_features": plan.data.get("visible_features"),
                "child_age_months": age,
                "topic": plan.data.get("topic"),
                "family_idea": plan.data.get("adult_confirmed_idea") or None,
                "rewrite_instruction": plan.data.get("rewrite_instruction"),
                "adult_rewrite_hint": plan.data.get("adult_rewrite_hint"),
                "interest_tags": plan.block["interest_tags"],
                "plan": asked,
                **lesson,
            }
        )
    )
    answer = ls._load(generate_json(_DIRECTOR, prompt, schema, WRITING_LENGTH))
    written = answer.get("scenes")
    if not isinstance(written, dict):
        raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")
    scenes_written = {
        n: scene for n in numbers if isinstance(scene := written.get(f"scene_{n}"), dict)
    }
    if len(scenes_written) != len(numbers):
        raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")
    return answer, scenes_written


_PLOT_FIXES = {
    "MISSING": "Write narration for this beat.",
    "TEXT": "Use familiar Vietnamese words and end with a period or an exclamation point.",
    "META": "Replace this with an event involving the character.",
    "REPEAT": "Replace the repeated sentence with a new event that leads to the next beat.",
    "LONG": "Shorten this sentence to fit the scene's syllable limit.",
    "PICTURE_ACTION": "Replace the marked phrase with a movement visible on screen.",
    "PICTURE_ENTITY": "Replace the unsupported animal with a detail already in the scene.",
    "OBJECT_NOT_IN_SCENE": "Mention only objects in this scene's background or props.",
    "UNKNOWN_PART": "Mention only parts described in the drawing.",
    "OUT_OF_FAMILY_ACTION": "Use a movement the drawn character can perform.",
    "FEELING": "Use at most one word for the character's feelings in the whole scene.",
    "FACT": "Use the full meaning of the assigned fact in the action and preserve its key terms.",
    "NAME": "Use the exact character name in the input.",
    "BARE_SUBJECT_AFTER_INTRO": "Use the character's name, not the bare species, as the sentence subject after the introduction.",
    "GOAL_PROP_BEFORE_REACHED": "Keep the goal prop out of the place and props until the scene that reaches it.",
    "UNLISTED_MOTION_VERB": "Replace the marked motion word with one of the travel or in-place verbs in ENGINE_VERBS.",
    "AGE": "Replace difficult words, large numbers or long sentences with age-appropriate narration.",
}


def _plot_prompt(
    plan: _Plan, fixes: Mapping[int, Sequence[Mapping[str, str]]],
    previous: Mapping[int, Mapping[str, Any]],
) -> tuple[str, dict[str, Any]]:
    moves, actions, example = _plot_direction(plan)
    most = plan.block["max_words"]
    numbers = sorted(fixes) if fixes else plan.numbers
    rows = {}
    for n in numbers:
        scene = _scene_schema(3, most, most, moves)
        for key in STORY_KEYS:
            scene["properties"][key] = ls._string(min(MAX_SCENE_TEXT, most * ls.MAX_CHARS_PER_WORD), 0)
        rows[f"scene_{n}"] = ls._object({
            key: value for key, value in scene["properties"].items() if key not in ("title", "key_term")
        })
    schema = ls._object({"scenes": ls._object(rows)})
    context = {
        "subject": plan.subject, "name": plan.name,
        "visible_features": plan.data["visible_features"], "age_months": plan.data["child_age_months"],
        "max_words": most,
        **{key: plan.data[key] for key in ("lesson_direction", "lesson_subject_learning_notes", "primary_activity", *_ADULT_NAME_FIELDS)
           if plan.data.get(key)},
        "plan": [
            {"scene": n, "beat": ARC[n - 1], "facts": [
                {"text": text, "key_terms": fact["key_terms"]}
                for text, fact in zip(plan.facts_of(n), plan.assigned[n - 1], strict=True)
            ]}
            for n in plan.numbers
        ],
    }
    # What the subject's family can show on screen; the allowed moves above still decide.
    for key, asked in (("motion_hints", "motion_hints"), ("setting_hint", "setting")):
        if plan.block.get(asked):
            context[key] = plan.block[asked]
    if fixes:
        context["fixes"] = fixes
        context["previous"] = {
            n: {key: row[key] for key in (*STORY_KEYS, "stage", "background_en", "props") if key in row}
            for n, row in previous.items()
        }
    kind = _subject_kind(plan.subject)
    feelings = (
        prompt_text("writer", "object_feelings")
        if kind in ("object", "vehicle")
        else "Use at most one word for the character's feelings per scene."
    )
    if kind == "bird":
        actions += ' When landing, use land_on, things ["branch"] and the prop tree branch.'
    if kind == "person":
        actions += " Address the character as 'bạn' or 'bé' with the name."
    if kind == "walker" and _says(_idea_text(plan), "quả bóng"):
        actions += " When playing with a ball, the character may touch or nudge it."
    prompt = (
        prompt_text("writer", "plot").format(actions=actions, feelings=feelings, example=example, age_rules=ls._age_rules(plan.data['child_age_months'], script=True))
        + (prompt_text("rewrite", "replace_fields") if fixes else "")
        + ls._data_block(context)
    )
    return prompt, schema


def _read_plot(
    plan: _Plan, generate_json: ls.GenerateJson,
    fixes: Mapping[int, Sequence[Mapping[str, str]]], previous: Mapping[int, Mapping[str, Any]],
) -> dict[int, dict[str, Any]]:
    prompt, schema = _plot_prompt(plan, fixes, previous)
    try:
        answer = ls._load(generate_json(_DIRECTOR, prompt, schema, WRITING_LENGTH)).get("scenes")
    except ls.LearningStoryError:
        return {}
    if not isinstance(answer, dict):
        return {}
    return {n: row for n in (fixes or plan.numbers)
            if isinstance((row := answer.get(f"scene_{n}")), dict)}
