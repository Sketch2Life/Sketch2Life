"""Validate the text fields that can influence a story command."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator, Mapping
from typing import Any

from sketch2life.application.ports.parent_story_runs import ParentStoryRunError
from sketch2life.domain.story_input_safety import hard_rule_categories

_NAME_CUE = re.compile(r"\btên là\s+|\bten la\s+", re.IGNORECASE)
_NAME_WORD = re.compile(r"[^\W\d_]+")
_CONTEXT_TEXT_FIELDS = (
    "topic", "interests_summary", "adult_confirmed_idea", "intended_drawing_subject",
    "teacher_direction", "activity_title",
)


_WORKER_TEXT_FIELDS = (
    "visible_features", "secondary_subjects", "primary_activity", "lesson_subject_learning_notes",
)


def _invalid_character_name(text: str) -> bool:
    for cue in _NAME_CUE.finditer(unicodedata.normalize("NFC", text)):
        following = text[cue.end():].split(maxsplit=4)
        named = []
        for raw_word in following:
            word = raw_word.rstrip(".,;:!?")
            if named and not word.istitle():
                break
            named.append(word)
            if len(named) == 4:
                return True
            if word != raw_word:
                break
        if not named or any(
            not _NAME_WORD.fullmatch(word)
            or any("LATIN" not in unicodedata.name(char, "") for char in word)
            for word in named
        ):
            return True
    return False


def require_story_text_safe(*values: Any, name_fields: tuple[Any, ...] = ()) -> None:
    texts = [value for value in (*values, *name_fields) if isinstance(value, str) and value.strip()]
    findings = {code for value in texts for code in hard_rule_categories(value)}
    if "C8" in findings:
        raise ParentStoryRunError(422, "STORY_INPUT_PRIVATE_DATA")
    if findings:
        raise ParentStoryRunError(422, "STORY_INPUT_UNSAFE")
    if any(isinstance(value, str) and _invalid_character_name(value) for value in name_fields):
        raise ParentStoryRunError(422, "STORY_INPUT_NAME_INVALID")


def require_story_context_safe(context: Mapping[str, Any]) -> None:
    selected = context.get("selected_entries")
    entries = (
        [entry.get("text") for entry in selected if isinstance(entry, Mapping)]
        if isinstance(selected, list) else []
    )
    objectives = context.get("objectives")
    require_story_text_safe(
        *(context.get(field) for field in _CONTEXT_TEXT_FIELDS),
        *entries,
        *(objectives if isinstance(objectives, list) else []),
        name_fields=(context.get("adult_confirmed_idea"), context.get("teacher_direction")),
    )


def _texts(value: Any) -> Iterator[str]:
    """Every string inside ``value``, without identifiers and hashes."""

    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for key, item in value.items():
            if not str(key).endswith(("_id", "_ref", "_sha256", "_version")):
                yield from _texts(item)
    elif isinstance(value, list | tuple):
        for item in value:
            yield from _texts(item)


def worker_story_input_texts(worker_input: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        worker_input.get("topic"), worker_input.get("confirmed_subject"),
        *(text for field in _WORKER_TEXT_FIELDS for text in _texts(worker_input.get(field))),
        *(worker_input.get(field) for field in (
            "adult_confirmed_idea", "rewrite_instruction", "adult_rewrite_hint", "lesson_direction",
        )),
    )


def require_worker_story_input_safe(worker_input: Mapping[str, Any]) -> None:
    texts = worker_story_input_texts(worker_input)
    require_story_text_safe(*texts[:-4], name_fields=texts[-4:])
