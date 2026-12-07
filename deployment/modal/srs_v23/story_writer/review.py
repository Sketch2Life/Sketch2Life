"""Scene validation and editorial review."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from story_lint import review_plot
import learning_story as ls

from story_writer.prompts import prompt_text

from story_writer.checks import (
    _bare_plot_part, _plot_lines, _plot_review, _quality_replacement, review_scenes, visual_findings,
)
from story_writer.kinds import _plot_direction, _subject_kind
from story_writer.plan import STORY_KEYS, _idea_text
from story_writer.staging import MOST_PROPS, _assemble
from story_writer.write import MAX_SCENE_TEXT, _DIRECTOR

if TYPE_CHECKING:
    from story_writer.plan import _Plan


REVIEW_INPUT_SCHEMA = "sketch2life.video-review-input.v1"


REVIEW_RESULT_SCHEMA = "sketch2life.video-review.v1"


def _texts(value: Any, *, most: int, length: int) -> bool:
    return (
        isinstance(value, list)
        and len(value) <= most
        and all(isinstance(item, str) and len(item) <= length for item in value)
    )


def _scene_to_review(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and set(value) == {"scene", "facts", "story", "background_en", "props", "move"}
        and type(value["scene"]) is int
        and 1 <= value["scene"] <= 15
        and _texts(value["facts"], most=4, length=200)
        and _texts(value["story"], most=4, length=200)
        and isinstance(value["background_en"], str)
        and len(value["background_en"]) <= 300
        and _texts(value["props"], most=MOST_PROPS, length=40)
        and (value["move"] is None or isinstance(value["move"], str) and len(value["move"]) <= 20)
    )


def review_input(data: Any, generate_json: ls.GenerateJson) -> dict[str, Any]:
    """The reviewer alone, over given scenes: how its hit rate on planted claims is measured."""

    if (
        not isinstance(data, Mapping)
        or set(data) != {"schema_version", "subject", "child_age_months", "scenes"}
        or data["schema_version"] != REVIEW_INPUT_SCHEMA
        or not isinstance(data["subject"], str)
        or not 2 <= len(data["subject"].strip()) <= 120
        or type(data["child_age_months"]) is not int
        or not 36 <= data["child_age_months"] <= 120
        or not isinstance(data["scenes"], list)
        or not 1 <= len(data["scenes"]) <= 15
        or not all(map(_scene_to_review, data["scenes"]))
        or len({scene["scene"] for scene in data["scenes"]}) != len(data["scenes"])
    ):
        raise ValueError("MODAL_INPUT_NOT_ALLOWED")
    flags = review_scenes(
        data["subject"].strip(), data["child_age_months"], data["scenes"], generate_json
    )
    return {
        "schema_version": REVIEW_RESULT_SCHEMA,
        "scenes": [{"scene": number, "flags": found} for number, found in flags.items()],
    }


def _improve_plot(
    plan: _Plan, rows: dict[int, dict[str, Any]], checks: Mapping[int, Sequence[str]],
    accepted: tuple[dict[str, Any], dict[str, Any]], generate_json: ls.GenerateJson,
) -> tuple[dict[str, Any], dict[str, Any]]:
    from story_writer.pipeline import _log_scene

    context = {
        "subject": plan.subject, "kind": _subject_kind(plan.subject), "name": plan.name,
        "idea": _idea_text(plan), "age_months": plan.data["child_age_months"],
        "max_words": plan.block["max_words"], "allowed_actions": _plot_direction(plan)[1],
        "scenes": [
            {"scene": n, "narration": scene["narration"], "facts": plan.facts_of(n),
             "key_terms": [term for fact in plan.assigned[n - 1] for term in fact["key_terms"]],
             "move": row["stage"]["move"], "background_en": row["background_en"],
             "props": [prop["name_en"] for prop in row["props"]]}
            for (n, row), scene in zip(rows.items(), accepted[0]["scenes"], strict=True)
        ],
    }
    verdicts = dict.fromkeys(plan.numbers, "REVIEW_UNAVAILABLE")
    replaced = set()
    try:
        suggestions = review_plot(context, generate_json)
        for scene in context["scenes"]:
            n = scene["scene"]
            suggestion = suggestions[n]
            if suggestion.casefold() == "pass":
                if any(_bare_plot_part(plan, n, line) for line in re.split(r"(?<=[.!])\s+", scene["narration"])):
                    suggestions[n] = prompt_text("rewrite", "weave_part_into_action")
                    verdicts[n] = "BODY_PART"
                else:
                    del suggestions[n]
                    verdicts[n] = "PASS"
            else:
                verdicts[n] = "REPAIR_REQUESTED"
        if not suggestions:
            return accepted
        prompt = (
            prompt_text("rewrite", "quality_repair").format(age_rules=ls._age_rules(plan.data['child_age_months'], script=True))
            + ls._data_block({**context, "suggestions": suggestions})
        )
        schema = ls._object({"replacements": ls._object({
            f"scene_{n}": ls._string(MAX_SCENE_TEXT) for n in suggestions
        })})
        answer = ls._load(generate_json(_DIRECTOR, prompt, schema, 900)).get("replacements")
        if not isinstance(answer, dict):
            return accepted
        originals = [scene["narration"] for scene in accepted[0]["scenes"]]
        candidates = {}
        for n in suggestions:
            lines = _quality_replacement(plan, n, answer.get(f"scene_{n}"), originals[n - 1])
            earlier = [line for i, original in enumerate(originals, 1) if i != n
                       for line in re.split(r"(?<=[.!])\s+", original)]
            if lines and not any(visual_findings(plan, n, line, rows[n], [*earlier, *lines[:i]])
                                 for i, line in enumerate(lines)):
                candidates[n] = {**rows[n], **dict.fromkeys(STORY_KEYS, ""),
                                 **dict(zip(STORY_KEYS, lines))}
        verified = _plot_review(plan, candidates, generate_json, reject_unsafe=False)
        for n, row in candidates.items():
            if verified.get(n, ["unreviewed"]):
                continue
            line = " ".join(_plot_lines(row))
            earlier = [part for i, original in enumerate(originals, 1) if i != n
                       for part in re.split(r"(?<=[.!])\s+", original)]
            if line in originals or any(visual_findings(plan, n, part, row, earlier) for part in _plot_lines(row)):
                continue
            revised = [*originals]
            revised[n - 1] = line
            try:
                accepted = _assemble(plan, accepted[0]["title"], rows, checks, set(), revised)
            except ls.LearningStoryError:
                continue
            originals = revised
            replaced.add(n)
    except Exception:
        # Provider errors and timeouts in this optional pass must preserve the accepted story.
        pass
    finally:
        for n, verdict in verdicts.items():
            _log_scene("story_quality_review", n, [verdict, "REPLACED" if n in replaced else "KEPT"])
    return accepted
