"""Run the story writing pipeline and assemble its results."""

from __future__ import annotations

import logging
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

import learning_story as ls

from story_writer.checks import (
    _code_problems,
    _collect_plot,
    _count,
    _fits_narration,
    _picture_action,
    _plot_actor,
    _plot_has_terms,
    _plot_lines,
    _plot_review,
    _review,
    _says,
)
from story_writer.fallback import (
    TEMPLATE_MARKS,
    _fallback_fact,
    _neutral_beat,
    _plot_fallback,
    approved_rows,
    approved_scene_rows,
    checked_fallback,
    checked_narration,
    log_fallback_usage,
)
from story_writer.final_narration import (
    drop_final_repeats,
    ground_final_narration,
    repair_draft_wording,
    repair_planned_silence,
)
from story_writer.kinds import motion_family
from story_writer.lesson_scripts import find_script, lesson_story, teacher_story
from story_writer.observation import observation_story, observes
from story_writer.plan import STORY_KEYS, _make_plot_plan, _Plan, template_name
from story_writer.planned_length import (
    over_band_scenes,
    silence_report,
    story_voice_tempo,
)
from story_writer.review import _improve_plot
from story_writer.sought_person import neutralise, sought_person, wish_sentence
from story_writer.staging import _assemble, _own_words
from story_writer.write import _PLOT_FIXES, _read_plot, _write

_LOG = logging.getLogger("video_director")

# What the writer is told when it rewrites scenes: one sentence per fault code its words can fix.
# The screen (place, props, action, part) is locked in SCENE_SHEET.
REGENERATION_NOTE = (
    "Correct every listed fault with new sentences; \"fix\" says what to change in each scene. "
    "The screen of SCENE_SHEET does not change. "
    "SENTENCE_COUNT: narration is an array of 2 or 3 strings. "
    "SENTENCE_FORM: each narration string is exactly one statement that ends with a period or an "
    "exclamation mark, has no question mark or ellipsis, and has at most 12 tiếng for age band 3-5 "
    "(15 for 6-8); never join two sentences in one string. "
    "PICTURE_ACTION: take out the word given in \"fix\"; never sniff (ngửi), lick, sit, touch or hold. "
    "OBJECT_NOT_IN_SCENE and UNLISTED_THING: a thing in a sentence must be the character, a visible "
    "part, the place or a prop of that scene; take every other thing out of the sentence. "
    "PLACE_NOT_IN_SCENE: name only the place of the scene, or say that the character goes to it. "
    "PLACE_CHANGES_WITHOUT_TEXT: say that the character goes to the new place of the scene. "
    "TEXT_MOVES_BUT_PLACE_SAME: do not say that the character goes to another place. "
    "OBSTACLE_NOT_RESOLVED and OBSTACLE_NOT_DECLARED: one sentence of the passing scene names the "
    "obstacle prop and says with a travel verb of FAMILY_VERBS that the character passes it; name an "
    "obstacle only in scenes that list it. "
    "FACT: weave each assigned fact and its exact key terms into an action with the name; "
    "never use standalone fact lists. "
    "PICTURE_ENTITY: remove animals absent from the drawing. "
    "UNLISTED_MOTION_VERB and OUT_OF_FAMILY_ACTION: write only travel or in-place verbs of FAMILY_VERBS. "
    "GOAL_WITHOUT_TRAVEL_ACTION and TRAVEL_WITH_STATIONARY_ACTION: say a movement only when the action "
    "of the scene travels. "
    "UNKNOWN_PART: use only ALLOWED_PART_WORDS. "
    "REPEAT: replace repeated sentences with new events. "
    "SUBJECT_NOT_REPEATED: say the drawn subject word beside the call word in this scene. "
    "Use FIRST_MENTION once, then NAME or the call word; vary the sentence openings. "
    "Keep the facts and drawing constraints."
)
# Rounds in which only the failing scenes are written again.
REWRITE_ROUNDS = 2


_NON_PLOT_REWRITES = 2


def _direct_plot(plan: _Plan, generate_json: ls.GenerateJson) -> tuple[dict[str, Any], dict[str, Any]]:
    written = _read_plot(plan, generate_json, {}, {})
    defaults = _plot_fallback(plan)
    rows, fixes = _collect_plot(plan, written, defaults)
    unresolved = fixes
    review = _plot_review(plan, {n: row for n, row in rows.items() if _plot_lines(row)}, generate_json)
    for n, flags in review.items():
        rule = "FACT" if "new_claim" in flags else "AGE" if "age_unfit" in flags else ""
        if rule:
            fixes[n] = [{"field": key, "text": line, "rule": rule, "fix": _PLOT_FIXES[rule]}
                        for key in STORY_KEYS if (line := rows[n].get(key))]
    if fixes:
        for n, issues in fixes.items():
            _log_scene("story_plot_repair", n, [issue["rule"] for issue in issues])
        updated = _read_plot(plan, generate_json, fixes, rows)
        preserved = {n: {key: row[key] for key in STORY_KEYS if row.get(key)} for n, row in rows.items()}
        for n, revised in updated.items():
            replace = {issue["field"] for issue in fixes[n]}
            stable = {key: rows[n][key] for key in STORY_KEYS if key not in replace}
            preserved[n] = {key: line for key, line in stable.items() if line}
            has_good_line = bool(preserved[n])
            directions = ({key: rows[n][key] for key in ("stage", "background_en", "props")}
                          if has_good_line else {})
            rows[n] = {**rows[n], **revised, **stable, **directions}
        rows, unresolved = _collect_plot(plan, rows, defaults, preserve=preserved)
        rereviewed = _plot_review(plan, {n: rows[n] for n in updated if _plot_lines(rows[n])}, generate_json)
        for n, flags in rereviewed.items():
            if "unreviewed" in flags:
                flags += [flag for flag in review.get(n, ()) if flag in ("new_claim", "age_unfit")]
            review[n] = flags

    narrations = {}
    repaired = {}
    fallback_reasons: dict[int, set[str]] = {}
    for n, row in rows.items():
        lines = _plot_lines(row)
        line = " ".join(lines)
        earlier = [sentence for i, other in rows.items() if i != n for sentence in _plot_lines(other)]
        doubtful = {"new_claim", "age_unfit"}.intersection(review.get(n, ()))
        if not doubtful and len(lines) == 1 and _count(line) == ls.MIN_NARRATION_WORDS - 1:
            start = line if plan.name and line.startswith(plan.name + " ") else line[:1].lower() + line[1:]
            padded = f"Lúc ấy, {start}"
            if checked_narration(plan, n, [padded], row, earlier):
                row.update(story_1=padded, story_2="", story_3="")
                line = padded
                repaired[n] = row
                fallback_reasons[n] = {"SHORT"}
        if not doubtful and _count(line) >= ls.MIN_NARRATION_WORDS and not _plot_has_terms(plan, n, line):
            with_fact = _fallback_fact(plan, n, lines[-1], row["stage"]["move"])
            candidate = [*lines[:-1], with_fact]
            if with_fact.startswith(lines[-1].rstrip(".!")) and checked_narration(plan, n, candidate, row, earlier):
                row.update({**dict.fromkeys(STORY_KEYS, ""), **dict(zip(STORY_KEYS, candidate))})
                line = " ".join(candidate)
                repaired[n] = row
                fallback_reasons[n] = {"FACT"}
        if doubtful or _count(line) < ls.MIN_NARRATION_WORDS or not _plot_has_terms(plan, n, line):
            reasons = {issue["rule"] for issue in [*fixes.get(n, ()), *unresolved.get(n, ())]}
            reasons.update("FACT" if flag == "new_claim" else "AGE" for flag in doubtful)
            if _count(line) < ls.MIN_NARRATION_WORDS:
                reasons.add("MISSING")
            if not _plot_has_terms(plan, n, line):
                reasons.add("FACT")
            if not doubtful and 0 < len(lines) < len(STORY_KEYS):
                filler = _neutral_beat(plan, n)
                if "FACT" in reasons:
                    filler = _fallback_fact(plan, n, filler, row["stage"]["move"])
                candidate = [*lines, filler]
                if checked_narration(plan, n, candidate, row, earlier):
                    row.update({**dict.fromkeys(STORY_KEYS, ""), **dict(zip(STORY_KEYS, candidate))})
                    repaired[n] = row
                    fallback_reasons[n] = reasons
                    narrations[n] = " ".join(candidate)
                    continue
            row = rows[n] = checked_fallback(plan, n, defaults[n], earlier)
            line = row["code_built"] = row["story_1"]
            repaired[n] = row
            fallback_reasons[n] = reasons
        narrations[n] = line

    core = " ".join(word for word in ls._words(plan.subject) if word not in ls._CLASSIFIERS) or plan.subject
    named = sum(_says(line, core) for line in narrations.values())
    for n, line in narrations.items():
        if named >= 3:
            break
        if _says(line, core):
            continue
        explicitly_named = re.sub(rf"\b(?:bạn |bé )?{re.escape(plan.name)}\b",
                                  _plot_actor(plan), line, count=1, flags=re.IGNORECASE) if plan.name else line
        if explicitly_named != line and _fits_narration(plan, explicitly_named):
            narrations[n] = explicitly_named[:1].upper() + explicitly_named[1:]
        else:
            earlier = [sentence for i, row in rows.items() if i != n for sentence in _plot_lines(row)]
            rows[n] = checked_fallback(plan, n, defaults[n], earlier)
            narrations[n] = rows[n]["code_built"] = rows[n]["story_1"]
            fallback_reasons.setdefault(n, set()).add("NAME")
        rows[n].update(story_1=narrations[n], story_2="", story_3="")
        repaired[n] = rows[n]
        named += _says(narrations[n], core)
    log_fallback_usage(fallback_reasons)
    review.update(_plot_review(plan, repaired, generate_json))
    accepted = _assemble(plan, f"Chuyến đi của {plan.name or plan.subject}", rows, review, set(), list(narrations.values()))
    if all(n in review and not {"unreviewed", "new_claim", "age_unfit"}.intersection(review[n]) for n in plan.numbers):
        return _improve_plot(plan, rows, review, accepted, generate_json)
    return accepted


def _length_note(scenes: Sequence[int]) -> str:
    if not scenes:
        return ""
    listed = ", ".join(map(str, scenes))
    return f" LENGTH: the video plans too long; shorten the narration of scenes {listed}."


def _log_scene(action: str, number: int, problems: Sequence[str]) -> None:
    _LOG.warning("%s scene=%d codes=%s", action, number, ",".join(sorted(set(problems))))


def generate(
    data: Mapping[str, Any],
    facts: Sequence[Mapping[str, Any]],
    generate_json: ls.GenerateJson,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The story in the stored shape and its learning block with directions and review."""

    if "?" in str(data["confirmed_subject"]):
        raise ls.LearningStoryError("LEARNING_NARRATION_NOT_A_STATEMENT")
    if data["learning"].get("plot"):
        plan = _make_plot_plan(data, facts)
        if observes(plan):
            return observation_story(plan)
        return _direct_plot(plan, generate_json)

    if any("?" in str(fact["text"]) for fact in facts):
        raise ls.LearningStoryError("LEARNING_NARRATION_NOT_A_STATEMENT")
    unique = {}
    for fact in facts:
        signature = ls._fact_signature(fact["text"])
        unique.setdefault(signature, fact)
    return _direct(_Plan(data, list(unique.values())), generate_json)


def generate_reviewed_story(
    data: Mapping[str, Any], facts: Sequence[Mapping[str, Any]], model: ls.GenerateJson,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The story of the run: a lesson with a fixed script may also be told from it."""

    from story_writer.safety import assess_lines, displayed_lines

    def shown(story: tuple[dict[str, Any], dict[str, Any]]) -> bool:
        return assess_lines(displayed_lines(story), model).verdict == "PASS"

    script = find_script(data)
    try:
        told = teacher_story(data, model)
    except ls.LearningStoryError:
        # The teacher's script could not be told: the lesson's ready script is the next best.
        if script is not None:
            data = {**data, "learning": {**data["learning"], "script": "READY"}}
        told = None
    if told is not None and shown(told):
        return told
    if script is None:
        return _write_reviewed_story(data, facts, model)

    return lesson_story(data, script, lambda asked: _write_reviewed_story(asked, facts, model), shown)


def _write_reviewed_story(
    data: Mapping[str, Any], facts: Sequence[Mapping[str, Any]], model: ls.GenerateJson,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Plan the screen, write the five scenes, and repair only the scenes that fail.

    The ladder: code repairs, rewriting the failing scenes (``REWRITE_ROUNDS``), one writing on the
    default sheet, approved template rows for the scenes that still fail, and last the whole template.
    """

    import json

    from story_writer.checks import (
        _HARD_OBSTACLES,
        named_props,
        normalize_character_mentions,
        wish_codes,
    )
    from story_writer.draft_adapter import (
        _drop_scene_repeats,
        adapt_draft,
        character_call,
        drop_non_vietnamese,
        fix_notes,
        list_things,
        missing_fact_terms,
        read_narration,
        rewrite_scenes,
        smooth_draft,
        unlisted_things,
        weave_observed_parts,
        writer_context,
    )
    from story_writer.safety import (
        CHECKER_VERSION,
        _failure_code,
        assess_lines,
        displayed_lines,
        hard_rule_categories,
    )
    from story_writer.scene_sheet import (
        Sheet,
        default_sheet,
        draft_scenes,
        goal_of,
        mixed_findings,
        obstacle_scenes,
        read_sheet,
        sheet_codes,
        sheet_context,
        wished_codes,
    )

    plan = _make_plot_plan(data, facts, name_syllables=3)
    teacher = data.get("role") == "TEACHER"
    lesson_skipped = teacher and (
        bool(plan.data.get("_lesson_mismatch")) or not str(data.get("lesson_direction") or "").strip()
    )
    if teacher and plan.data.get("_lesson_mismatch"):
        plan.data = {**plan.data, **{field: data.get(field) for field in ("adult_confirmed_idea", "rewrite_instruction", "adult_rewrite_hint")}}
    context = writer_context(plan, teacher=teacher)
    tempo = story_voice_tempo(
        motion_family(plan.subject), plan.block["scene_count"], plan.block["scene_seconds"]
    )
    faults: Counter[str] = Counter()
    verdict = "UNKNOWN"
    attempt = 0
    fallback_used = internal_fix = False
    fallback_reason: dict[str, Any] | None = None
    long_scenes: list[int] = []
    fault_words: dict[int, dict[str, list[str]]] = {}
    listed: dict[tuple[int, str], list[str]] = {}
    silence: dict[str, object] | None = None
    sheet_kind: str | None = None
    sources: dict[str, Any] = {"script_source": None, "scene_sources": None}
    wished = wished_codes(plan)
    hint_unmet = sorted(wished)
    wish_retry = 0

    def told(story: tuple[dict[str, Any], dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
        """The story handed back, with its silence measured for the run report."""

        nonlocal silence, hint_unmet
        sources.update({key: story[1].get(key) for key in sources})
        from story_writer.kinds import approved_place_code, approved_prop_code
        directions = [row.get("direction", {}) for row in story[1].get("scenes", [])]
        present = {approved_place_code(str(row.get("background_en") or "")) for row in directions}
        present.update(approved_prop_code(str(prop.get("name_en") or ""))
                       for row in directions for prop in row.get("props", []))
        hint_unmet = sorted(wished - present)
        block = plan.block
        if block["scene_count"] == 5 and block["scene_seconds"] == 7:  # the voice-fitted video
            silence = silence_report(
                motion_family(plan.subject),
                [scene["narration"] for scene in story[0]["scenes"]], tempo
            )
        return story

    def check(draft: list[dict[str, Any]]) -> None:
        nonlocal verdict
        initial = [line for scene in draft for line in scene["narration"]]
        if any(hard_rule_categories(line) for line in initial):
            result = assess_lines(initial, model)
        else:
            drop_non_vietnamese(plan, draft, faults)
            normalize_character_mentions(plan, draft, character_call(plan))
            _drop_scene_repeats(plan, draft)
            weave_observed_parts(plan, draft)
            result = assess_lines([line for scene in draft for line in scene["narration"]], model)
        verdict = result.verdict
        if verdict != "PASS":
            raise ls.LearningStoryError(_failure_code(result))

    def adapt_and_log(
        draft: list[dict[str, Any]], phase: str,
    ) -> tuple[dict[int, dict[str, Any]], Counter[str], dict[int, Counter[str]]]:
        nonlocal attempt
        attempt += 1
        findings: dict[str, Counter[str]] = {}
        failing: dict[int, Counter[str]] = {}
        fault_words.clear()
        rows, remaining = adapt_draft(plan, draft, findings, failing, fault_words)
        narrations = [" ".join(_plot_lines(row)) for row in rows.values()]
        for kind, scenes in obstacle_scenes(
            plan, [scene["narration"] for scene in draft], [scene["props"] for scene in draft],
            [scene["action"] for scene in draft],
        ):
            for n in scenes:
                failing[n][kind] += 1
        if not ls.subject_repeated(narrations, subject=plan.subject, character_name=plan.name):
            remaining["SUBJECT_NOT_REPEATED"] += 1
            names = ls._subject_names(plan.subject)
            lacking = [
                n for n, line in enumerate(narrations, 1)
                if n > 1 and not any(_says(line, name) for name in names)
            ]
            for n in lacking[:2] or [len(narrations)]:
                failing[n]["SUBJECT_NOT_REPEATED"] += 1
        long_scenes[:] = over_band_scenes(narrations, plan.block["scene_seconds"], tempo)
        if long_scenes:
            remaining["LENGTH"] += 1
            for n in long_scenes:
                failing[n]["LENGTH"] += 1
        # Exclude every input token, including partial names and feature text.
        def input_strings(value: Any) -> list[str]:
            if isinstance(value, str):
                return [value]
            if isinstance(value, Mapping):
                return [text for item in value.values() for text in input_strings(item)]
            if isinstance(value, (list, tuple)):
                return [text for item in value for text in input_strings(item)]
            return []

        protected = set(ls._words(" ".join(input_strings([data, facts])))) | set(ls._words(plan.name))
        safe: dict[str, dict[str, int]] = {}
        hidden: Counter[str] = Counter()
        from_input: Counter[str] = Counter()
        input_tokens = set(ls._words(" ".join(input_strings([
            data.get("adult_confirmed_idea"), data.get("adult_rewrite_hint"),
            data.get("rewrite_instruction"), facts,
        ]))))
        for code, words in findings.items():
            for raw, count in words.items():
                value = ls._normal(raw)
                tokens = ls._words(value)
                if protected.intersection(tokens):
                    hidden[code] += count
                    if code == "OBJECT_NOT_IN_SCENE" and input_tokens.intersection(tokens):
                        from_input[code] += count
                if (len(value) <= 24 and 1 <= len(tokens) <= 3
                        and re.fullmatch(r"[^\W\d_]+(?: [^\W\d_]+){0,2}", value)
                        and not protected.intersection(tokens)):
                    safe.setdefault(code, {})[value] = safe.setdefault(code, {}).get(value, 0) + count
        safe = {code: dict(list(words.items())[:20]) for code, words in safe.items()}
        if attempt <= 5:
            _LOG.warning("story_fault_words %s", json.dumps({
                "attempt": attempt, "phase": phase, "faults": safe,
                "fault_counts": dict(remaining),
                "hidden": dict(hidden), "from_input": dict(from_input),
            }, ensure_ascii=False, sort_keys=True))
        return rows, remaining, failing

    def inspect(
        sheet: Sheet, draft: list[dict[str, Any]], phase: str, *, last: bool = False,
    ) -> tuple[dict[int, dict[str, Any]], dict[int, Counter[str]]]:
        """The checked rows and the faults of every scene that fails."""

        check(draft)
        smooth_draft(plan, draft)
        repair_draft_wording(plan, draft, tempo)
        rows, remaining, failing = adapt_and_log(draft, phase)
        bad = {n: found for n, found in failing.items() if found}
        if last and bad and (not sheet.default or not plan.name or set(bad).intersection(sheet.idea_scenes)):
            faults.update(remaining)
            return rows, bad

        # A terminal substitution discards its failing rows. Every retained row still
        # needs grounding, with each exact sentence read in its own scene and sheet.
        eligible = set(rows) - bad.keys() if last else rows.keys()
        pending = [{"narration": []} for _ in draft]
        changed = []
        for n in sorted(eligible):
            lines = list(dict.fromkeys(line for line in draft[n - 1]["narration"] if (n, line) not in listed))
            if lines:
                pending[n - 1]["narration"] = lines
                changed.append(n)
        if changed:
            person = sought_person(str(data.get("adult_confirmed_idea") or ""))
            lister_input = [
                {**scene, "narration": [neutralise(line, person, plan.subject) for line in scene["narration"]]}
                for scene in pending
            ]
            found = list_things(lister_input, f"{context}\n{sheet_context(sheet)}", model, changed)
            if found is None:
                faults.update(remaining)
                faults["LISTER_UNREADABLE"] += 1
                raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")
            for n in changed:
                for line in pending[n - 1]["narration"]:
                    listed[n, line] = []
            for n, index, kind in found:
                listed[n, pending[n - 1]["narration"][index - 1]].append(kind)
        things = [
            (n, index, kind)
            for n in sorted(eligible)
            for index, line in enumerate(draft[n - 1]["narration"], 1)
            for kind in listed[n, line]
        ]
        props = [scene["props"] for scene in draft]
        wished = wish_codes(
            plan, draft[0]["narration"], goal_of(props, [scene["action"] for scene in draft]),
        )
        for (n, code), count in unlisted_things(things, rows, wished).items():
            remaining[code] += count
            bad.setdefault(n, failing[n])[code] += count
        faults.update(remaining)
        if remaining and not bad:
            bad = {n: Counter(remaining) for n in rows}
        return rows, bad

    def locked_static_obstacle(sheet: Sheet, draft: list[dict[str, Any]]) -> bool:
        # A hard prop in the obstacle beat declares itself. A static subject can
        # resolve rain only. A locked opening without the prop or an assigned fact
        # cannot turn it into a wish in the final rewrite.
        if motion_family(plan.subject) != "static" or plan.assigned[0]:
            return False
        fixed_words = [*draft[0]["narration"], plan.subject, character_call(plan)]
        possible_wishes = wish_codes(plan, ()) | {
            code for line in fixed_words for _, code in named_props(line, plan.name)
        }
        return bool(set(sheet.rows[1]["props"]).intersection(_HARD_OBSTACLES) - possible_wishes)

    def rewrite_context(sheet: Sheet, draft: list[dict[str, Any]], bad: Mapping[int, Counter[str]]) -> str:
        locked = [{"scene": n, "narration": scene["narration"]}
                  for n, scene in enumerate(draft, 1) if n not in bad]
        failed = [{"scene": n, "faults": dict(bad[n]), "previous": draft[n - 1]["narration"],
                   "fix": fix_notes(plan, sheet.rows, n, bad[n], fault_words.get(n, {}))}
                  for n in sorted(bad)]
        return (
            f"{context}\n{sheet_context(sheet)}\n"
            f"LOCKED_SCENES: {json.dumps(locked, ensure_ascii=False)}\n"
            f"REWRITE_SCENES: {json.dumps(failed, ensure_ascii=False, sort_keys=True)}\n"
            f"{missing_fact_terms(plan, draft)}\n"
            f"{REGENERATION_NOTE}{_length_note([n for n in long_scenes if n in bad])}"
        )

    def check_shown(candidate: tuple[dict[str, Any], dict[str, Any]]) -> None:
        """Every line the user can see is classified, facts and titles too."""

        nonlocal verdict
        result = assess_lines(displayed_lines(candidate), model)
        verdict = result.verdict
        if verdict != "PASS":
            raise ls.LearningStoryError(_failure_code(result)) from None

    def substituted(
        sheet: Sheet, rows: Mapping[int, Mapping[str, Any]], bad: Mapping[int, Counter[str]],
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """The failing scenes take the approved row of their beat; the result is checked whole."""

        nonlocal verdict, fallback_used, fallback_reason
        template = approved_scene_rows(plan) if sheet.default and plan.name else None
        if template is None:
            raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")
        if set(bad) & set(sheet.idea_scenes):
            # A template row tells the template's goal, not the one the adult asked for: beside
            # model scenes about the asked goal it makes no story, so the whole template is told.
            bad = {n: bad.get(n, Counter()) for n in plan.numbers}
        mixed = {n: template[n] if n in bad else rows[n] for n in plan.numbers}
        if len(bad) < len(plan.numbers) and (found := mixed_findings(plan, mixed)):
            faults.update(f"MIXED_{kind}" for kind in found)
            raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")
        candidate = _assemble_reviewed_rows(plan, mixed)
        # The text as assembled is classified again: no earlier answer covers it.
        check_shown(candidate)
        _LOG.warning("story_scenes_substituted scenes=%s", ",".join(map(str, sorted(bad))))
        if len(bad) == len(plan.numbers):
            fallback_used = True
            fallback_reason = _reason("LEARNING_SCRIPT_INVALID")
        return candidate

    def _reason(code: str) -> dict[str, Any]:
        return {"code": code, "faults": dict(sorted(
            ((kind, count) for kind, count in faults.items() if count),
            key=lambda item: (-item[1], item[0]),
        )[:5])}

    try:
        try:
            if observes(plan):
                # A plant is described as it is: no character, no sheet and no written draft.
                story = observation_story(plan)
                check_shown(story)
                return told(story)
            sheet = read_sheet(plan, context, model)
            if wished and not wished.intersection(sheet_codes(sheet)):
                wish_retry = 1
                instruction = "Include these requested approved place or prop codes where compatible: " + ", ".join(sorted(wished))
                retry_context = re.sub(r"(?m)^REWRITE_INSTRUCTION:.*$",
                                       lambda _: f"REWRITE_INSTRUCTION: {json.dumps(instruction)}", context)
                revised = read_sheet(plan, f"{retry_context}\n"
                                     f"PREVIOUS_{sheet_context(sheet)}", model)
                if wished.intersection(sheet_codes(revised)):
                    sheet = revised
                internal_fix = True
            sheet_kind = "DEFAULT" if sheet.default else "MODEL"
            draft = draft_scenes(sheet, read_narration(plan, f"{context}\n{sheet_context(sheet)}", model))
            rows, bad = inspect(sheet, draft, "draft")
            for round_number in range(1, REWRITE_ROUNDS - wish_retry + 1):
                if not bad:
                    break
                last = round_number == REWRITE_ROUNDS - wish_retry
                if last and not sheet.default and 1 not in bad and locked_static_obstacle(sheet, draft):
                    break
                redone = rewrite_scenes(plan, rewrite_context(sheet, draft, bad), sorted(bad), model)
                for n, lines in redone.items():
                    draft[n - 1]["narration"] = lines
                internal_fix = True
                rows, bad = inspect(sheet, draft, "regeneration", last=last)
            if bad and not sheet.default:
                listed.clear()
                sheet = default_sheet(plan)
                sheet_kind = "DEFAULT"
                again = f"{context}\n{sheet_context(sheet)}{_length_note(long_scenes)}"
                draft = draft_scenes(sheet, read_narration(plan, again, model))
                internal_fix = True
                rows, bad = inspect(sheet, draft, "default_sheet", last=True)
            if bad:
                internal_fix = True
                return told(substituted(sheet, rows, bad))
            story = _assemble_reviewed_rows(plan, rows)
            check_shown(story)
            return told(story)
        except ls.LearningStoryError as original:
            fallback_used = True
            code = str(original)
            if not re.fullmatch(r"LEARNING_[A-Z_]+", code):
                code = "LEARNING_UNCLASSIFIED_ERROR"
            fallback_reason = _reason(code)
            try:
                candidate = safety_fallback(data, facts=facts)
            except ls.LearningStoryError as fallback_error:
                code = str(fallback_error)
                if not re.fullmatch(r"LEARNING_[A-Z_]+", code):
                    code = "LEARNING_UNCLASSIFIED_ERROR"
                _LOG.warning("story_fallback_failed reason_code=%s", code)
                if str(original) in {"LEARNING_UNSAFE", "LEARNING_SAFETY_UNKNOWN"}:
                    raise original from None
                raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID") from None
            check_shown(candidate)
            return told(candidate)
    finally:
        _LOG.warning("story_run_report %s", json.dumps({
            "fallback_used": int(fallback_used), "fallback_reason": fallback_reason,
            "internal_fix_done": int(internal_fix),
            "safety_result": verdict, "checker_version": CHECKER_VERSION, "silence": silence,
            "faults": {code: count for code, count in faults.items() if count},
            "sheet": sheet_kind, **sources,
            "hint_unmet": hint_unmet,
            "warnings": {"LESSON_NOT_FOLLOWED": 1} if lesson_skipped else {},
        }, sort_keys=True))


def safety_fallback(
    data: Mapping[str, Any], *, facts: Sequence[Mapping[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    from story_writer.plan import _plot_input

    if "learning" not in data:
        data = {**data, "learning": {
            "plot": True, "scene_count": 5, "scene_seconds": 6, "max_words": 30,
            "fact_source": "OBSERVATION", "fact_count": 0, "facts": [],
        }}
    data = _plot_input(data)
    plan = _make_plot_plan(data, data["learning"]["facts"] if facts is None else facts, name_syllables=3)
    if observes(plan):
        return observation_story(plan)
    if not plan.name:
        plan.name = template_name(plan, 0)
    rows = {n: {**row, **TEMPLATE_MARKS} for n, row in approved_rows(plan).items()}
    return _assemble_reviewed_rows(plan, rows)


def _assemble_reviewed_rows(
    plan: _Plan, rows: Mapping[int, Mapping[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    def assemble(current: Mapping[int, Mapping[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
        return _assemble(
            plan, f"Chuyến đi của {plan.name or plan.subject}", current, {}, set(),
            [" ".join(_plot_lines(current[n])) for n in plan.numbers], character_name=plan.name,
        )

    rows = ground_final_narration(plan, rows)
    story = assemble(rows)
    filled = repair_planned_silence(plan, rows)
    deduplicated = drop_final_repeats(plan, filled)
    if deduplicated != filled:
        try:
            story = assemble(deduplicated)
            return _with_sought_wish(plan, deduplicated, story, assemble)
        except ls.LearningStoryError:
            pass  # Keep the existing wording when the complete script rejects the shorter version.
    final_rows = rows if filled == rows else filled
    return _with_sought_wish(plan, final_rows, story if filled == rows else assemble(filled), assemble)


def _with_sought_wish(plan: _Plan, rows: Mapping[int, Mapping[str, Any]], story: tuple, assemble: Any) -> tuple:
    person = sought_person(str(plan.data.get("adult_confirmed_idea") or ""))
    if not person:
        return story
    scene = story[0]["scenes"][0]
    narration = scene["narration"]
    if neutralise(narration, person, plan.subject) != narration:
        return story
    from story_writer.draft_adapter import character_call

    call = " ".join(part for part in (character_call(plan), plan.name or plan.subject) if part)
    wish = wish_sentence(call, person)
    lines = _plot_lines(rows[1])
    candidates = [*([lines] if len(lines) < 3 else []), *[lines[:i] + lines[i + 1:] for i in reversed(range(len(lines)))]]
    for kept in candidates:
        proposed = [*kept, wish]
        if not _fits_narration(plan, " ".join(proposed)) or not _plot_has_terms(plan, 1, " ".join(proposed)):
            continue
        changed = dict(rows)
        changed[1] = {**rows[1], **dict.fromkeys(STORY_KEYS, ""), **dict(zip(STORY_KEYS, proposed))}
        try:
            return assemble(changed)
        except ls.LearningStoryError:
            continue
    # A story without the wish is better than no story at all.
    _LOG.warning("story_sought_wish_not_placed")
    return story


def _direct(plan: _Plan, generate_json: ls.GenerateJson) -> tuple[dict[str, Any], dict[str, Any]]:
    head, written = _write(plan, plan.numbers, generate_json, {}, titled=True)
    title = str(head.get("title") or "")
    own = _own_words(head)
    flags = _review(plan, written, plan.numbers, generate_json, own)
    for rewrite in range(_NON_PLOT_REWRITES + 1):
        problems = {
            n: found
            for n in plan.numbers
            if (found := [*flags[n], *_code_problems(plan, n, written[n], own)])
        }
        if not problems or rewrite == _NON_PLOT_REWRITES:
            break
        again = sorted(problems)
        for n in again:
            _log_scene("rewrite", n, problems[n])
        _head_again, redone = _write(plan, again, generate_json, problems, titled=False)
        written.update(redone)
        for n, found in _review(plan, written, again, generate_json, own).items():
            if "unreviewed" in found and "unsafe" in flags[n]:
                found = [*found, "unsafe"]
            flags[n] = found
    if any("unsafe" in found for found in problems.values()):
        raise ls.LearningStoryError("LEARNING_UNSAFE")
    if any({"mismatch", "unreviewed", "PICTURE_ENTITY"} & set(found) for found in problems.values()):
        raise ls.LearningStoryError("LEARNING_VISUAL_MISMATCH")
    if any("PICTURE_ACTION" in found and not plan.observation and any(
        _picture_action(fact, written[n], own) for fact in plan.facts_of(n)
    ) for n, found in problems.items()):
        raise ls.LearningStoryError("LEARNING_VISUAL_MISMATCH")
    return _assemble(plan, title, written, problems, own)
