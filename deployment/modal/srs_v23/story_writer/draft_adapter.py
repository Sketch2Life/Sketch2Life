"""Translate the story prompt's scene schema into the existing renderer contract."""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from collections import Counter
from typing import Any

import learning_story as ls

from story_writer.checks import (
    _ANIMAL_VI,
    _EXTRA_PARTS,
    _FLOWERS,
    _PART_ALIASES,
    _PART_NAMES,
    _QUANTITY,
    _VIETNAMESE_LETTERS,
    OBSTACLE_CODES,
    _bare_plot_part,
    _character_intro,
    _fits_narration,
    _part_visible,
    _plot_has_terms,
    _plot_line_issues,
    _says,
    _subject_core,
    obstacle_findings,
    visual_findings,
    wish_codes,
)
from story_writer.fallback import _BODY_SHAPE, _approved_fact_line
from story_writer.kinds import (
    APPROVED_PLACES,
    APPROVED_PROPS,
    FAMILY_ACTIONS,
    NO_FEELING_WORDS,
    PLACE_EXAMPLES,
    TRAVEL_ACTIONS,
    VEHICLE_ONLY_PLACES,
    _subject_kind,
    approved_place_code,
    approved_prop_code,
    family_verbs,
    flowers_as_flower,
    goal_travel,
    job_title,
    motion_family,
    never_prop,
    unapproved_place_objects,
    unsupported_motion,
)
from story_writer.lexicon import (
    PROP_WORDS,
    STAGE_PLACES,
    prompt_words,
    repair_colours,
    without_medium_words,
)
from story_writer.plan import STORY_KEYS, _Plan
from story_writer.planned_length import (
    over_band_scenes,
    silence_report,
    story_voice_tempo,
)
from story_writer.prompts import prompt_text
from story_writer.staging import _head, _props, _scenery, _shows, _shows_a_place

_LOG = logging.getLogger("video_director")

BEATS = ("wish", "obstacle", "try", "success", "ending")
_DEFAULT_PLACES = {"flyer": "sky_clouds", "swimmer": "lake_bottom", "vehicle": "village_road"}
_ENGLISH = frozenset(
    ["and", "bird", "boy", "car", "cat", "dog", "friend", "girl", "goes", "happy", "hello", "house", "look", "park", "plays", "runs", "said", "sees", "she", "smile", "street", "that", "the", "their", "they", "this", "today", "tree", "very", "walk", "wants", "went", "with", "you"]
)
_LOAN_WORDS = frozenset({"robot", "video"})
_PLACE_WORDS = {
    "garden": ("garden", "vườn"), "meadow": ("meadow", "bãi cỏ", "đồng cỏ"),
    "road": ("road", "đường"), "forest": ("forest", "rừng"),
    "pond": ("pond", "ao"), "water": ("lake", "hồ"),
    "sky": ("sky", "bầu trời"), "room": ("room", "phòng", "lớp học"), "farm": ("farm", "nông trại", "sân"),
    "beach": ("beach", "bãi biển"), "snow": ("snow", "cánh đồng tuyết"),
    "mountain": ("mountain", "đồi núi"),
}
_MOVE_TO = re.compile(
    r"\b(?:(?:đi|chạy|bơi|bay|bò|lăn bánh|bước)\b[^,;]*?\b(?:ra|tới|đến|vào|sang|về|lên|xuống)"
    r"|lặn xuống|ngoi lên)\b"
)
_LAKE_LEVELS = {"lake_bottom": "đáy hồ", "lake_surface": "mặt hồ"}


def narration_place(code: str) -> str:
    return code if code in _LAKE_LEVELS else STAGE_PLACES[code]


def _destination(lines: list[str], *, lake_level: bool = False) -> str | None:
    """The place a sentence says the character goes to; each sentence is read on its own."""

    found = []
    places = _PLACE_WORDS | ({code: ("", words) for code, words in _LAKE_LEVELS.items()} if lake_level else {})
    for index, line in enumerate(lines):
        spoken = ls._normal(line)
        movement = _MOVE_TO.search(spoken)
        if movement is None:
            continue
        found.extend(
            (index, match.start(), key)
            for key, words in places.items() for word in words[1:]
            for match in re.finditer(r"\b" + re.escape(word) + r"\b", spoken)
            if match.start() >= movement.end()
        )
    return min(found)[2] if found else None


def place_transition_issue(before: str, after: str, lines: list[str]) -> str | None:
    lake_level = before in _LAKE_LEVELS and after in _LAKE_LEVELS
    expected = after if lake_level else STAGE_PLACES.get(after, after)
    destination = _destination(lines, lake_level=lake_level)
    if before != after and destination != expected:
        return "PLACE_CHANGES_WITHOUT_TEXT"
    if before == after and destination is not None and destination != expected:
        return "TEXT_MOVES_BUT_PLACE_SAME"
    return None


def _note(findings: dict[str, Counter[str]] | None, code: str, word: str) -> None:
    if findings is not None and word:
        findings.setdefault(code, Counter())[word] += 1


def approved_props(
    names: list[str], faults: Counter[str], findings: dict[str, Counter[str]] | None,
) -> list[str]:
    """The props of a scene as approved codes; a name with no code is a precise fault, never painted."""

    kept: list[str] = []
    for name in names:
        code = approved_prop_code(name)
        if code is not None:
            if code not in kept:
                kept.append(code)
        elif never_prop(name):
            faults["PROP_NEVER_ALLOWED"] += 1
            _note(findings, "PROP_NEVER_ALLOWED", ls._normal(name))
        elif not _scenery(name):  # water, sky and grass belong to the background, not to the props
            faults["PROP_NOT_APPROVED"] += 1
            _note(findings, "PROP_NOT_APPROVED", ls._normal(name))
    return kept


def approved_background(
    text: str, family: str, faults: Counter[str], findings: dict[str, Counter[str]] | None,
) -> tuple[str, str]:
    """The place code of a scene and the description stored for it; faults for a refused place.

    The writer schema allows place codes only. A recorded draft may still hold a free description:
    its code is read from it, its other faults are counted, and its words are never stored.
    """

    written = text.strip() not in APPROVED_PLACES
    described = flowers_as_flower(text)
    code = approved_place_code(described) if written else text.strip()
    if code is None:
        faults["PLACE_NOT_APPROVED"] += 1
        _note(findings, "PLACE_NOT_APPROVED", " ".join(ls._words(described)[1:3]))
        code = _DEFAULT_PLACES.get(family, "garden")
    elif code not in approved_places(family):
        faults["PLACE_NOT_FOR_KIND"] += 1
        _note(findings, "PLACE_NOT_FOR_KIND", code.replace("_", " "))
    if written:
        for thing in unapproved_place_objects(described):
            faults["BACKGROUND_OBJECT_NOT_APPROVED"] += 1
            _note(findings, "BACKGROUND_OBJECT_NOT_APPROVED", thing)
        if not 8 <= len(described.split()) <= 20 or not _shows_a_place(described):
            faults["BACKGROUND"] += 1
    return code, PLACE_EXAMPLES[code]


_STATEMENT = re.compile(r"[^.!?…]+[.!]")
_SENTENCE_BREAK = re.compile(r"(?<=[.!])\s+")
MOST_SENTENCES = 3


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def character_call(plan: _Plan) -> str:
    return {"walker2": "bé", "vehicle": "chiếc", "static": ""}.get(motion_family(plan.subject), "chú")


def approved_places(family: str) -> list[str]:
    if family == "swimmer":
        return ["garden_pond", "lake_bottom", "lake_surface"]
    return [code for code in APPROVED_PLACES if code not in VEHICLE_ONLY_PLACES or family == "vehicle"]


def _first_mention(plan: _Plan, call: str) -> str:
    """How the first scene brings the character in; a person at work is named by the job alone."""

    if plan.name:
        return _character_intro(plan, call)
    job = job_title(plan.subject)
    return job[1] if job else ""


def writer_context(plan: _Plan, *, teacher: bool) -> str:
    family = motion_family(plan.subject)
    direction = "" if plan.data.get("_lesson_mismatch") else str(plan.data.get("lesson_direction") or "").strip()
    idea = str(plan.data.get("adult_confirmed_idea") or "").strip()
    hint = str(plan.data.get("adult_rewrite_hint") or "").strip()
    instruction = str(plan.data.get("rewrite_instruction") or "").strip()
    call = character_call(plan)
    # Knowledge of a lesson is given as its sentence; what the drawing shows is given as terms
    # alone, so that the writer tells an action and does not copy a sentence about a part.
    teaches = plan.block.get("fact_source") in ("LESSON", "CHECKED", "CARD")
    terms = {n: [term for fact in plan.assigned[n - 1] for term in fact["key_terms"]]
             for n in plan.numbers if plan.assigned[n - 1]}
    facts = [{"scene": n, "text": plan.facts_of(n), "key_terms": found} for n, found in terms.items()]
    part_terms = [{"scene": n, "terms": found} for n, found in terms.items()]
    kind = _subject_kind(plan.subject)
    evidence = " ".join(plan.data.get("visible_features", ()))
    allowed_parts = sorted({alias for mapping in (_PART_ALIASES, _EXTRA_PARTS)
                            for name, aliases in mapping.items() if _says(evidence, name)
                            for alias in aliases if alias.isascii()})
    # English evidence is also accepted verbatim by the adapter.
    allowed_parts = sorted(set(allowed_parts) | {
        alias for mapping in (_PART_ALIASES, _EXTRA_PARTS) for aliases in mapping.values()
        for alias in aliases if alias.isascii() and _says(evidence, alias)
    })
    part_words = [name for name in dict.fromkeys((*_PART_NAMES, "tay")) if name != "hoa" and (
        _part_visible(name, evidence) or any(_says(evidence, alias) for alias in _EXTRA_PARTS.get(name, ())))]
    features = [without_medium_words(str(item)) for item in plan.data.get("visible_features", [])]
    return (
        f"ALLOWED_PARTS: {_json(allowed_parts)} (or null)\n"
        f"ALLOWED_PART_WORDS: {_json(part_words)}; name no other body part in the narration.\n"
        "If a part is not mentioned in the scene, set part to null; "
        "otherwise choose the matching name from ALLOWED_PARTS.\n"
        "PICTURE_ACTION: Do not narrate sitting, lying, sleeping, jumping, holding, "
        "touching, butting, pushing, sniffing, licking, playing with objects, "
        "entering buildings or crossing fences.\n"
        f"FLOW: {'teacher' if teacher else 'parent'}\nAGE_BAND: {age_band(plan)}\n"
        f"NAME: {_json(plan.name)}   CALL: {_json(call)}   SUBJECT_KIND: {_subject_kind(plan.subject)}"
        f"   MOTION_FAMILY: {family}\n"
        f"FIRST_MENTION: {_json(_first_mention(plan, call))}\n"
        f"VISIBLE_PARTS: {_json(features)}\n"
        f"DRAWING_DETAILS: {_json({'subject': plan.subject, 'features': features})}\n"
        f"ALLOWED_ACTIONS: {_json(FAMILY_ACTIONS[family])}\n"
        f"APPROVED_PLACES: {_json(approved_places(family))}\n"
        f"APPROVED_PROPS: {_json(APPROVED_PROPS)}; write props only as these codes.\n"
        f"PROP_WORDS: {prompt_words()}. A sentence that names one of these needs its code in props; "
        "say no other colour of it.\n"
        f"FAMILY_VERBS: {_json(family_verbs(plan.subject, tail=_part_visible('đuôi', evidence) or not evidence.strip()))}; "
        "say the character's movement only with these: travel verbs only with a travelling action, "
        "in_place verbs when it stays.\n"
        + ("Do not use \u006e\u0067\u1eedi, h\u00edt ng\u1eedi, or li\u1ebfm.\n" if family == "walker4" else "")
        + (f"NO_FEELING_WORDS: {_json(NO_FEELING_WORDS)}; the character is a thing: never write one of "
           "these words, in any scene.\n" if kind in ("vehicle", "object") else "")
        + f"TEACHER_DIRECTION: {_json(direction)}\n"
        f"ADULT_IDEA: {_json(idea)}\nADULT_REWRITE_HINT: {_json(hint)}\n"
        f"REWRITE_INSTRUCTION: {_json(instruction)}\n"
        + (f"LESSON_FACTS: {_json(facts)}" if teaches else f"PART_TERMS: {_json(part_terms)}")
    )


def age_band(plan: _Plan) -> str:
    return "3-5" if plan.data["child_age_months"] < 72 else "6-8"


def repair_sentences(lines: list[str]) -> list[str]:
    """Code repairs of form: one sentence per string, each closed with a mark."""

    sentences = []
    for line in lines:
        for part in _SENTENCE_BREAK.split(" ".join(line.split())):
            part = part.rstrip(" ,;:…")
            if part:
                sentences.append(part if part.endswith((".", "!", "?")) else part + ".")
    # The model sometimes writes the whole scene into every string: a sentence said twice is kept once.
    return list(dict.fromkeys(sentences))


def _lines_schema() -> dict[str, Any]:
    return {"type": "array", "minItems": 2, "maxItems": MOST_SENTENCES, "items": ls._string(180)}


def _lines_of(row: Any) -> list[str] | None:
    lines = row.get("narration") if isinstance(row, dict) else None
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        return None
    return repair_sentences(lines)


def _writer_system(plan: _Plan) -> str:
    return prompt_text("writer", "scene_writer").replace("{{age_band}}", age_band(plan))


def read_narration(plan: _Plan, context: str, model: ls.GenerateJson) -> list[list[str]]:
    """The sentences of the five scenes of a locked sheet."""

    item = ls._object({"beat": {"type": "string", "enum": list(BEATS)}, "narration": _lines_schema()})
    schema = ls._object({"scenes": {"type": "array", "minItems": 5, "maxItems": 5, "items": item}})
    rows = ls._load(model(_writer_system(plan), context, schema, 2000)).get("scenes")
    if not isinstance(rows, list) or len(rows) != 5:
        raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")
    narrations = [_lines_of(row) for row in rows]
    if any(lines is None for lines in narrations) or any(
        row.get("beat") != beat for row, beat in zip(rows, BEATS, strict=True)
    ):
        raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")
    return narrations


def rewrite_scenes(
    plan: _Plan, context: str, numbers: list[int], model: ls.GenerateJson,
) -> dict[int, list[str]]:
    """New sentences for the named scenes alone; every other scene stays as it is."""

    item = ls._object({"scene": {"type": "integer", "enum": numbers}, "narration": _lines_schema()})
    schema = ls._object({
        "rewrites": {"type": "array", "minItems": len(numbers), "maxItems": len(numbers), "items": item},
    })
    rows = ls._load(model(_writer_system(plan), context, schema, 400 * len(numbers))).get("rewrites")
    found = {}
    for row in rows if isinstance(rows, list) else []:
        lines = _lines_of(row)
        if lines is not None and row.get("scene") in numbers:
            found[row["scene"]] = lines
    if set(found) != set(numbers):
        raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")
    return found


def narration_language_ok(text: str, name: str) -> bool:
    text = unicodedata.normalize("NFC", text).casefold()
    if name:
        text = re.sub(rf"\b{re.escape(name.casefold())}\b", " ", text)
    words = set(ls._words(text)) - _LOAN_WORDS
    return (
        not _ENGLISH.intersection(words)
        and all(set(word) <= _VIETNAMESE_LETTERS for word in words)
        and any(any(not char.isascii() for char in word) for word in words)
    )


def _repaired(plan: _Plan, lines: list[str]) -> list[str]:
    """The sentences without a colour that the screen does not show."""

    features = tuple(str(item) for item in plan.data.get("visible_features", ()))
    return [repair_colours(line, name=plan.name, subject=plan.subject, features=features) for line in lines]


def drop_non_vietnamese(plan: _Plan, draft: list[dict[str, Any]], faults: Counter[str]) -> None:
    """Drop sentences in another language and repair colour words, before the safety check."""

    for scene in draft:
        kept = [line for line in scene["narration"] if narration_language_ok(line, plan.name)]
        faults["LANGUAGE"] += len(scene["narration"]) - len(kept)
        scene["narration"] = _repaired(plan, kept)


# Words that only say how an action is done: a sentence that adds nothing else tells no new action.
_MODIFIERS = frozenset(ls._words(
    "cẩn thận chậm rãi thật rất nhẹ nhàng khẽ từ nhanh vui vẻ lại vẫn tiếp nữa cũng thêm"
))


def _modified_repeat(line: str, earlier: list[str]) -> bool:
    """Is ``line`` an earlier sentence of the scene again, with only modifiers added?"""

    words = ls._words(line)
    for previous in earlier:
        left = ls._words(previous)
        added = []
        for word in words:
            if left and word == left[0]:
                left.pop(0)
            else:
                added.append(word)
        if not left and _MODIFIERS.issuperset(added):
            return True
    return False


def _holds_terms(plan: _Plan, n: int, lines: list[str]) -> bool:
    return all(
        _says(" ".join(lines), term) for fact in plan.assigned[n - 1] for term in fact["key_terms"]
    )


def _drop_scene_repeats(plan: _Plan, draft: list[dict[str, Any]]) -> None:
    """A repeated action leaves its scene when two sentences and the fact terms stay; otherwise
    ``adapt_draft`` counts it and the scene is written again."""

    for n, scene in enumerate(draft, 1):
        lines = scene["narration"]
        index = 1
        while index < len(lines):
            kept = [*lines[:index], *lines[index + 1:]]
            if (len(kept) >= 2 and _modified_repeat(lines[index], lines[:index])
                    and (_holds_terms(plan, n, kept) or not _holds_terms(plan, n, lines))):
                lines = scene["narration"] = kept
            else:
                index += 1


def _bare_part_lines(plan: _Plan, draft: list[dict[str, Any]]) -> list[tuple[int, str]]:
    """The "{name or subject} có {part}" sentences of a draft, as (scene, sentence)."""

    core = _subject_core(plan)
    call = character_call(plan)
    owners = {
        " ".join(ls._words(owner)) for owner in (
            plan.name, plan.subject, core, f"{call} {core}", f"{plan.subject} {plan.name}",
            _character_intro(plan, call), call,
        ) if owner.strip()
    }
    found = []
    for n, scene in enumerate(draft, 1):
        facts = {ls._normal(fact).rstrip(".!") for fact in plan.facts_of(n)}
        for line in scene["narration"]:
            said = ls._normal(line).rstrip(".!")
            owner, have, _ = said.partition(" có ")
            if said in facts or (
                have and " ".join(ls._words(owner)) in owners and _bare_plot_part(plan, n, line)
            ):
                found.append((n, line))
    return found


def _no_new_fault(
    plan: _Plan, draft: list[dict[str, Any]], changed: list[dict[str, Any]], n: int,
) -> bool:
    before: dict[int, Counter[str]] = {}
    after: dict[int, Counter[str]] = {}
    _, old = adapt_draft(plan, draft, by_scene=before)
    _, new = adapt_draft(plan, changed, by_scene=after)
    seconds = plan.block["scene_seconds"]
    tempo = story_voice_tempo(motion_family(plan.subject), len(draft), seconds)
    long_before, long_after = (
        set(over_band_scenes([" ".join(scene["narration"]) for scene in story], seconds, tempo))
        for story in (draft, changed)
    )
    return (not after[n] - before[n] and sum(new.values()) <= sum(old.values())
            and long_after <= long_before
            and _fits_narration(plan, " ".join(changed[n - 1]["narration"])))


_PREPARATION_FILLER = re.compile(r"^(?:cần|phải) chuẩn bị(?: thật kỹ| kỹ càng| kỹ)?[.!]?$")
_SHAPE_MOTION = re.compile(r"\b(?:bơi|lặn|lướt)\b")


def _fact_line_key(plan: _Plan, line: str) -> str:
    signature = ls._fact_signature(line, subject=plan.subject)
    shape = _BODY_SHAPE.fullmatch(signature)
    if shape and _says(shape["subject"], _subject_core(plan)):
        return f"thân {_subject_core(plan)} hình bầu dục"
    return signature


def smooth_draft(plan: _Plan, draft: list[dict[str, Any]]) -> None:
    """Keep actions together and remove redundant standalone lines when the scene still fits."""
    owners = [ls._normal(owner) for owner in (plan.name, plan.subject, character_call(plan)) if owner]
    assigned = {
        _fact_line_key(plan, text): (n, ls._fact_signature(text, subject=plan.subject))
        for n in plan.numbers for text in plan.facts_of(n)
    }
    present = [{_fact_line_key(plan, line) for line in scene["narration"]} for scene in draft]
    family = motion_family(plan.subject)
    seconds = plan.block["scene_seconds"]
    tempo = story_voice_tempo(family, len(draft), seconds)

    def keeps_budget(n: int, lines: list[str]) -> bool:
        before = [" ".join(row["narration"]) for row in draft]
        after = list(before)
        after[n - 1] = " ".join(lines)
        if len(after[n - 1].split()) < ls.MIN_NARRATION_WORDS:
            return False
        if (ls.subject_repeated(before, subject=plan.subject, character_name=plan.name)
                and not ls.subject_repeated(after, subject=plan.subject, character_name=plan.name)):
            return False
        if len(draft) != 5 or seconds != 7:
            return True
        if set(over_band_scenes(after, seconds, tempo)) - set(over_band_scenes(before, seconds, tempo)):
            return False
        return (silence_report(family, before, tempo)["gate"] != "PASS"
                or silence_report(family, after, tempo)["gate"] == "PASS")

    for n, scene in enumerate(draft, 1):
        lines = scene["narration"]
        if (n > 1 and plan.name and draft[n - 2]["place"] == "lake_bottom"
                and scene["place"] == "lake_surface" and scene["action"] in {"rise", "leave"}
                and _destination(lines, lake_level=True) is None):
            # The screen supplies the destination of this existing swim.
            return_line = f"Mặt hồ lấp lánh khi {plan.name} bơi về."
            if return_line in lines:
                arriving = f"{plan.name} bơi lên mặt hồ lấp lánh."
                candidate = [arriving if line == return_line else line for line in lines]
                changed = list(draft)
                changed[n - 1] = {**scene, "narration": candidate}
                if keeps_budget(n, candidate) and _no_new_fault(plan, draft, changed, n):
                    lines = scene["narration"] = candidate
        kept_here: set[str] = set()
        signatures = {ls._fact_signature(line, subject=plan.subject) for line in lines}
        for line in list(lines):
            key = _fact_line_key(plan, line)
            filler = any(_PREPARATION_FILLER.fullmatch(ls._normal(line).removeprefix(owner + " "))
                         for owner in owners)
            fact_scene, canonical = assigned.get(key, (0, ""))
            repeated = key in kept_here and bool(fact_scene)
            if fact_scene == n and canonical in signatures:
                repeated |= ls._fact_signature(line, subject=plan.subject) != canonical
            elif 0 < fact_scene <= len(draft) and fact_scene != n:
                repeated |= key in present[fact_scene - 1]
            if not filler and not repeated:
                kept_here.add(key)
                continue
            kept = list(lines)
            kept.remove(line)
            if len(kept) < 2 or not _holds_terms(plan, n, kept) or not keeps_budget(n, kept):
                continue
            lines = scene["narration"] = kept
        facts = [line for line in lines if _fact_line_key(plan, line) in assigned]
        if facts and len(facts) != len(lines):
            actions = [line for line in lines if line not in facts]
            ordered = [*actions, *facts]
            if keeps_budget(n, ordered):
                scene["narration"] = ordered
            if (len(actions) >= 2 and len(facts) == 1 and family == "swimmer"
                    and (shape := _BODY_SHAPE.fullmatch(ls._fact_signature(facts[0]))) and not shape["effect"]
                    and _says(" ".join(plan.data["visible_features"]), "hình bầu dục")
                    and _SHAPE_MOTION.search(ls._normal(actions[-1]))):
                woven = f"{actions[-1].rstrip('.!')}, để lộ thân hình bầu dục."
                candidate = [*actions[:-1], woven]
                changed = list(draft)
                changed[n - 1] = {**scene, "narration": candidate}
                if (_holds_terms(plan, n, candidate) and keeps_budget(n, candidate)
                        and _no_new_fault(plan, draft, changed, n)):
                    scene["narration"] = candidate


def weave_observed_parts(plan: _Plan, draft: list[dict[str, Any]]) -> None:
    """Tell what was seen inside a sentence about something shown (plan section 4.5).

    A bare "{subject} có {part}" sentence of an observation story leaves when another sentence of
    the scene already holds the fact term, and otherwise becomes the approved woven line of
    ``_approved_fact_line``. One bare sentence stays only where the subject must still be heard.
    Where no woven line passes the same checks as the draft, the sentence stays as written.
    """

    if not plan.observation or not plan.name or len(draft) != len(BEATS):
        return

    def named(story: list[dict[str, Any]]) -> bool:
        return ls.subject_repeated(
            [" ".join(scene["narration"]) for scene in story],
            subject=plan.subject, character_name=plan.name,
        )

    was_named = named(draft)
    changes: list[tuple[int, str, str]] = []  # (scene, bare sentence, woven line or "")
    for n, line in _bare_part_lines(plan, draft):
        if not plan.assigned[n - 1]:
            continue
        lines = draft[n - 1]["narration"]
        at = lines.index(line)
        rest = [*lines[:at], *lines[at + 1:]]
        options = [""] if len(rest) >= 2 and _holds_terms(plan, n, rest) else []
        woven = _approved_fact_line(plan, n, draft[n - 1]["action"])
        # The approved wrapper puts "đôi" or "chiếc" before the feature: a feature that opens with
        # its own count or classifier does not fit there.
        if (woven != plan.facts_of(n)[0] and not re.search(
                rf"\b(?:đôi|chiếc) (?:{_QUANTITY}|đôi|chiếc|cái)\b", ls._normal(woven))):
            options.append(woven)
        for option in options:
            changed = [{**scene, "narration": list(scene["narration"])} for scene in draft]
            changed[n - 1]["narration"][at:at + 1] = [option] if option else []
            if _holds_terms(plan, n, changed[n - 1]["narration"]) and _no_new_fault(plan, draft, changed, n):
                draft[n - 1]["narration"] = changed[n - 1]["narration"]
                changes.append((n, line, option))
                break
    if was_named and not named(draft):
        # The line with the plainest wrapper ("... của {name}") goes back first.
        for n, line, woven in sorted(changes, key=lambda change: not change[2].endswith(f"của {plan.name}.")):
            lines = draft[n - 1]["narration"]
            if woven:
                lines[lines.index(woven)] = line
            else:
                lines.append(line)
            if named(draft):
                break
    left = _bare_part_lines(plan, draft)
    if len(left) > 1:
        _LOG.warning("story_bare_part_kept scenes=%s", ",".join(str(n) for n, _ in left))


def adapt_draft(
    plan: _Plan, draft: list[dict[str, Any]],
    findings: dict[str, Counter[str]] | None = None,
    by_scene: dict[int, Counter[str]] | None = None,
    words: dict[int, dict[str, list[str]]] | None = None,
) -> tuple[dict[int, dict[str, Any]], Counter[str]]:
    """The scenes as the renderer reads them and every fault counted. ``by_scene`` receives the
    faults of each scene's own checks; the obstacle rules, which span scenes, are not in it.
    ``words`` receives, by scene and fault code, the words of the draft that made the fault."""

    def said(n: int, code: str, word: str) -> None:
        if words is not None and word and len(word) <= 40:
            found = words.setdefault(n, {}).setdefault(code, [])
            if word not in found:
                found.append(word)

    faults: Counter[str] = Counter()
    rows = {}
    earlier: list[str] = []
    family = motion_family(plan.subject)
    limit = 12 if age_band(plan) == "3-5" else 15
    evidence = " ".join(plan.data.get("visible_features", ()))
    previous_place = None
    # The goal prop is the first prop of the first scene that goes to it, apart from the things
    # that stand in a way; it stays out of the props of every scene before that one.
    scene_props = [approved_props(item["props"], faults, findings) for item in draft]
    goal_scene, goal = next(
        ((i, prop) for i, item in enumerate(draft) if item["action"] == "go_to"
         for prop in scene_props[i] if prop not in OBSTACLE_CODES),
        (None, ""),
    )
    narrations = [_repaired(plan, item["narration"]) for item in draft]
    wished = wish_codes(plan, narrations[0] if narrations else (), goal)
    for n, scene in enumerate(draft, 1):
        before = Counter(faults)
        lines = narrations[n - 1]
        move, part = scene["action"], scene["part"]
        code, background = approved_background(scene["place"], family, faults, findings)
        place = STAGE_PLACES[code]
        narration_location = narration_place(code)
        if previous_place is not None and (issue := place_transition_issue(previous_place, narration_location, lines)):
            faults[issue] += 1
        previous_place = narration_location
        written = scene["place"].strip()
        if goal and n - 1 < goal_scene and (
            goal in scene_props[n - 1]
            # A recorded free description that paints the goal early.
            or written not in APPROVED_PLACES and _shows(flowers_as_flower(written), _head(goal))
        ):
            faults["GOAL_PROP_BEFORE_REACHED"] += 1
        if any(unsupported_motion(line, move, family) for line in lines):
            faults["TRAVEL_WITH_STATIONARY_ACTION"] += 1
        if move not in TRAVEL_ACTIONS and any(goal_travel(line) for line in lines):
            faults["GOAL_WITHOUT_TRAVEL_ACTION"] += 1
        if not 2 <= len(lines) <= 3:
            faults["SENTENCE_COUNT"] += 1
        if move not in FAMILY_ACTIONS[family]:
            faults["OUT_OF_FAMILY_ACTION"] += 1
        if part:
            normalized_part = ls._normal(part)
            equivalent_names = (
                name for aliases in (_PART_ALIASES, _EXTRA_PARTS)
                for name, english_names in aliases.items() if normalized_part in english_names
            )
            if not part.isascii() or not any(
                _says(evidence, name) for name in (normalized_part, *equivalent_names)
            ):
                faults["UNKNOWN_PART"] += 1
                if findings is not None and re.fullmatch(r"[a-z]+(?: [a-z]+){0,2}", normalized_part):
                    findings.setdefault("UNKNOWN_PART", Counter())[normalized_part] += 1
        row = {
            **dict.fromkeys(STORY_KEYS, ""), **dict(zip(STORY_KEYS, lines)),
            "title": f"Cảnh {n}", "key_term": plan.subject, "part": part,
            "background_en": background, "coded": True,
            "props": [{"name_en": prop, "side": "right", "size": "medium"} for prop in scene_props[n - 1]],
            "stage": {"place": place, "move": move, "view": "medium", "light": "day"},
        }
        if move == "land_on":
            row["stage"]["things"] = ["branch"]
        row["props"] = _props(row, set(), background)
        if not _plot_has_terms(plan, n, " ".join(lines)):
            faults["FACT"] += 1
        if repeats := sum(_modified_repeat(line, lines[:i]) for i, line in enumerate(lines)):
            faults["REPEAT"] += repeats
        for line in lines:
            if not _STATEMENT.fullmatch(line) or len(line.split()) > limit:
                faults["SENTENCE_FORM"] += 1
                continue
            if not narration_language_ok(line, plan.name):
                faults["LANGUAGE"] += 1
            local = _plot_line_issues(plan, n, line)
            if local and local[0] != "AGE":
                faults[local[0]] += 1
            visual = visual_findings(plan, n, line, row, earlier, sheet=(code, wished))
            faults.update(code for code, _ in visual)
            for kind, value in visual:
                if kind in _WORD_FAULTS:
                    said(n, kind, value)
            if local and local[0] == "PICTURE_ACTION":
                said(n, "PICTURE_ACTION", local[1])
            if findings is not None:
                for kind, value in visual:
                    if kind in {"OBJECT_NOT_IN_SCENE", "PLACE_NOT_IN_SCENE", "UNKNOWN_PART",
                                "OUT_OF_FAMILY_ACTION", "UNLISTED_MOTION_VERB"}:
                        findings.setdefault(kind, Counter())[value] += 1
                if local and local[0] in {"PICTURE_ACTION", "FACT"} and len(ls._words(local[1])) == 1:
                    findings.setdefault(local[0], Counter())[local[1]] += 1
                if local and local[0] == "PICTURE_ENTITY":
                    evidence = " ".join([plan.subject, *plan.data.get("visible_features", ()),
                                         str(plan.data.get("adult_confirmed_idea") or ""),
                                         str(plan.data.get("adult_rewrite_hint") or "")])
                    for animal in _ANIMAL_VI.findall(ls._normal(line)):
                        if not _says(evidence, animal):
                            findings.setdefault("PICTURE_ENTITY", Counter())[animal] += 1
            earlier.append(line)
        rows[n] = row
        if by_scene is not None:
            by_scene[n] = faults - before
    for kind, value in obstacle_findings(
        plan, narrations, scene_props, [item["action"] for item in draft], goal,
    ):
        faults[kind] += 1
        _note(findings, kind, value.replace("_", " "))
    return rows, faults



_WORD_FAULTS = frozenset({
    "OBJECT_NOT_IN_SCENE", "PLACE_NOT_IN_SCENE", "UNKNOWN_PART", "OUT_OF_FAMILY_ACTION", "UNLISTED_MOTION_VERB",
})


def fix_notes(
    plan: _Plan, rows: list[dict[str, Any]], n: int, codes: Counter[str], words: dict[str, list[str]],
) -> list[str]:
    """What to change in scene ``n``, one plain instruction per fault, with the words of the draft
    and the words of the locked sheet (``rows``) that satisfy the check."""

    row = rows[n - 1]
    verbs = family_verbs(plan.subject)
    travel = verbs["travel"][0] if verbs["travel"] else ""
    notes = []

    def quoted(code: str) -> str:
        return ", ".join(f'"{word}"' for word in words.get(code, ()))

    if codes.get("PICTURE_ACTION"):
        notes.append(f"Take out {quoted('PICTURE_ACTION') or 'the action the video cannot show'}: "
                     "say only what the character does on the screen.")
    for code, why in (("OBJECT_NOT_IN_SCENE", "is not on the screen of this scene"),
                      ("PLACE_NOT_IN_SCENE", "is another place than the place of this scene"),
                      ("UNKNOWN_PART", "is not a drawn part")):
        if codes.get(code) and words.get(code):
            notes.append(f"{quoted(code)} {why}: take it out of the sentence.")
    if codes.get("UNLISTED_THING") or codes.get("OBJECT_NOT_IN_SCENE") and not words.get("OBJECT_NOT_IN_SCENE"):
        notes.append("Name only the character, its drawn parts, place_words and prop_words of this scene.")
    if codes.get("UNLISTED_MOTION_VERB") or codes.get("OUT_OF_FAMILY_ACTION"):
        wrong = ", ".join(filter(None, (quoted("UNLISTED_MOTION_VERB"), quoted("OUT_OF_FAMILY_ACTION"))))
        notes.append(f"Replace {wrong or 'the motion word'} by a verb of FAMILY_VERBS.")
    place = STAGE_PLACES[row["place"]]
    place_words = _PLACE_WORDS.get(place, ("",))[1:]
    if codes.get("PLACE_CHANGES_WITHOUT_TEXT") and place_words and travel:
        notes.append(
            f'One sentence says that the character goes to the new place, with "{travel}" then '
            f'"tới" or "vào" then "{place_words[0]}".'
        )
    if codes.get("TEXT_MOVES_BUT_PLACE_SAME"):
        notes.append("The place does not change: do not say that the character goes to another place.")
    if codes.get("GOAL_WITHOUT_TRAVEL_ACTION") or codes.get("TRAVEL_WITH_STATIONARY_ACTION"):
        notes.append(f"The action is {row['action']}: the character stays; use an in_place verb only.")
    if codes.get("OBSTACLE_NOT_RESOLVED") and row["action"] in TRAVEL_ACTIONS and travel:
        for code in row["props"]:
            if code in OBSTACLE_CODES:
                notes.append(f'One sentence says "{travel} qua {PROP_WORDS[code][0]}".')
    if codes.get("OBSTACLE_NOT_DECLARED"):
        notes.append("Name a thing that blocks the way only when it is in prop_words of this scene.")
    if codes.get("SUBJECT_NOT_REPEATED"):
        notes.append(f'Say the word "{_subject_core(plan)}" in one sentence.')
    if codes.get("SENTENCE_COUNT"):
        notes.append("Write 2 or 3 strings, one sentence in each.")
    if codes.get("REPEAT"):
        notes.append("A sentence repeats another: tell a new event of this scene.")
    return notes


def missing_fact_terms(plan: _Plan, draft: list[dict[str, Any]]) -> str:
    missing = []
    for n, scene in enumerate(draft, 1):
        narration = ls._normal(" ".join(scene["narration"]))
        terms = [term for fact in plan.assigned[n - 1] for term in fact["key_terms"]
                 if ls._normal(term) not in narration]
        if terms:
            missing.append({"scene": n, "key_terms": terms})
    return f"MISSING_FACT_TERMS: {_json(missing)}"


THING_KINDS = ("character", "part", "place", *APPROVED_PROPS, "OTHER")
_ASKS = 2


def list_things(
    draft: list[dict[str, Any]], context: str, model: ls.GenerateJson,
    only: list[int] | None = None,
) -> list[tuple[int, int, str]] | None:
    """The concrete things every sentence names, as (scene, sentence, kind), each once; ``None``
    when the model gives no readable list. The model judges and rewrites nothing: code compares.
    With ``only`` the listed scenes alone are read: the things of an unchanged scene are known."""

    numbers = list(range(1, len(draft) + 1)) if only is None else sorted(only)
    item = ls._object({
        "scene": {"type": "integer", "enum": numbers},
        "sentence": {"type": "integer", "minimum": 1, "maximum": MOST_SENTENCES},
        "as": {"type": "string", "enum": list(THING_KINDS)},
    })
    # Room for four things in every sentence; a longer list is a model that repeats itself.
    most = 4 * MOST_SENTENCES * len(numbers)
    schema = ls._object({"things": {"type": "array", "maxItems": most, "items": item}})
    shown = [{"scene": n, "sentences": draft[n - 1]["narration"]} for n in numbers]
    for _ in range(_ASKS):
        try:
            answer = ls._load(model(
                prompt_text("reviewer", "thing_lister"), f"{context}\nSTORY: {_json(shown)}", schema,
                100 + 16 * most,
            ))
        except (ls.LearningStoryError, ValueError):
            continue
        things = answer.get("things")
        if set(answer) != {"things"} or not isinstance(things, list):
            continue
        if all(
            isinstance(thing, dict) and set(thing) == {"scene", "sentence", "as"}
            and type(thing["scene"]) is int and thing["scene"] in numbers
            and type(thing["sentence"]) is int
            and 1 <= thing["sentence"] <= len(draft[thing["scene"] - 1]["narration"])
            and thing["as"] in THING_KINDS
            for thing in things
        ):
            return list(dict.fromkeys(
                (thing["scene"], thing["sentence"], thing["as"]) for thing in things
            ))
    return None


def unlisted_things(
    things: list[tuple[int, int, str]], rows: dict[int, dict[str, Any]], wished: set[str],
) -> Counter[tuple[int, str]]:
    """The listed things that are not on the screen of their scene, counted by (scene, code)."""

    found: Counter[tuple[int, str]] = Counter()
    for n, _, kind in things:
        if kind in ("character", "part", "place"):
            continue
        listed = {prop["name_en"] for prop in rows[n]["props"]}
        if kind in listed or (n == 1 and kind in wished):
            continue
        if kind in _FLOWERS and listed & _FLOWERS:
            continue  # a drawn flower or bush shows flowers
        found[n, "UNLISTED_THING" if kind == "OTHER" else "OBJECT_NOT_IN_SCENE"] += 1
    return found
