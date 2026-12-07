"""Ground the assembled narration and fill quiet scenes from the approved templates."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

import learning_story as ls

from story_writer.checks import (
    OBSTACLE_CODES,
    _character_intro,
    _fits_narration,
    _plot_has_terms,
    _plot_line_issues,
    _plot_lines,
    _says,
    visual_findings,
)
from story_writer.draft_adapter import (
    _STATEMENT,
    _modified_repeat,
    _repaired,
    adapt_draft,
    age_band,
    character_call,
    narration_language_ok,
    narration_place,
    place_transition_issue,
)
from story_writer.fallback import (
    _ALT,
    _approved_call,
    _approved_sections,
    _template_rows,
    approved_subject,
    approved_values,
)
from story_writer.kinds import (
    _AIR_VEHICLE,
    STANDING_ACTIONS,
    TRAVEL_ACTIONS,
    approved_place_code,
    goal_travel,
    motion_family,
    unsupported_motion,
)
from story_writer.lexicon import COLOUR_NAMES, PROP_WORDS, named_props
from story_writer.plan import STORY_KEYS, _Plan
from story_writer.planned_length import (
    MAX_SILENCE_SHARE,
    SILENCE_GATED_FAMILIES,
    over_band_scenes,
    planned_silence_share,
    story_voice_tempo,
)
from story_writer.safety import hard_rule_categories, vietnamese_line
from story_writer.scene_sheet import mixed_findings

_WISH = re.compile(r"\b(?:muốn|mong|ước|hy vọng|tìm(?!\s+thấy))\b", re.IGNORECASE)
_FLOWER_BUSH = re.compile(r"\b(?:khóm|bụi) hoa\b", re.IGNORECASE)
_STOPPED_RAIN = re.compile(r"\b(?:giọt |hạt )?mưa\s+(?:đã\s+)?(?:tạnh|ngừng|dứt)\b", re.IGNORECASE)
_DEPARTING_CLOUD = re.compile(
    r"(?:Đám |Áng )?mây(?: trắng| xám)? (?:bay|trôi) (?:đi xa|ra xa|xa dần|đi)\.",
    re.IGNORECASE,
)
_NAME_BESIDE_FLOWER = re.compile(r"(?P<name>\w+ \w+) đứng cạnh bông hoa(?P<colour> vàng)?\.")
_STANDING = re.compile(r"(?P<actor>.+?) đứng yên(?P<rest>.*)\.")
_ACTOR_COLOUR = "|".join(map(re.escape, COLOUR_NAMES))
_PLANE_FLAP = re.compile(r"Cánh(?: dài)? của chiếc máy bay vỗ nhẹ\.")
_FINISHED_JOURNEY = re.compile(r"Hành trình của (.+) đã hoàn thành\.")
_STILL_IN_GARDEN = "đứng yên trong khu vườn."


def _props_of(row: Mapping[str, Any]) -> set[str]:
    return {prop["name_en"] for prop in row["props"]}


def _with_lines(row: Mapping[str, Any], lines: Sequence[str]) -> dict[str, Any]:
    return {**row, **dict.fromkeys(STORY_KEYS, ""), **dict(zip(STORY_KEYS, lines))}


def repair_draft_wording(plan: _Plan, draft: list[dict[str, Any]], tempo: float) -> None:
    """Try narrow wording changes before inspection and grounding."""
    family = motion_family(plan.subject)
    for index, scene in enumerate(draft):
        for position, line in enumerate(scene["narration"]):
            if replacement := (
                _unambiguous_actor(plan, line, scene["props"])
                or _staged_motion_wording(plan, scene, line, family)
                or _child_wording(plan, scene, line)
            ):
                _try_draft_line(plan, draft, index, position, replacement, tempo)
                continue
            if not (
                family == "static" and "cloud" in scene["props"] and "raindrops" not in scene["props"]
                and _DEPARTING_CLOUD.fullmatch(line)
            ):
                continue
            rows, _ = adapt_draft(plan, draft)
            place = approved_place_code(rows[index + 1]["background_en"])
            if not (
                unsupported_motion(line, scene["action"], family)
                or any(
                    code == "OUT_OF_FAMILY_ACTION"
                    for code, _ in visual_findings(plan, index + 1, line, rows[index + 1], [], sheet=(place, set()))
                )
            ):
                continue
            _try_draft_line(plan, draft, index, position, "Gió đẩy mây ra xa.", tempo)


def _unambiguous_actor(plan: _Plan, line: str, props: Sequence[str]) -> str:
    label = _character_intro(plan, character_call(plan)).removesuffix(f" {plan.name}")
    if plan.name == "Mây" and line == "Mây bay lên bầu trời." and "cloud" not in props:
        return f"{label} bay lên bầu trời."
    if match := _NAME_BESIDE_FLOWER.fullmatch(line):
        name = match["name"]
        if name == plan.name and ls._words(name) == ["bông", "bông"]:
            return f"{label} đứng cạnh bông hoa{match['colour'] or ''}."
    return ""


def _staged_motion_wording(plan: _Plan, scene: Mapping[str, Any], line: str, family: str) -> str:
    subject = ls._normal(plan.subject)
    air = family == "vehicle" and bool(_AIR_VEHICLE.search(subject))
    if air and scene["place"] == "sky_clouds" and _PLANE_FLAP.fullmatch(line):
        return "Gió thổi nhẹ quanh thân máy bay."
    match = _STANDING.fullmatch(line)
    if match is None:
        return ""
    actor, rest = match["actor"], match["rest"]
    intro = _character_intro(plan, character_call(plan))
    if actor not in (intro, plan.name, "Nó") and not re.fullmatch(
        rf"(?:chiếc |đoàn )?{re.escape(subject)}(?: (?:{_ACTOR_COLOUR}))?", ls._normal(actor),
    ):
        return ""
    action = scene["action"]
    if (air and scene["place"] == "sky_clouds" and action in (*STANDING_ACTIONS, *TRAVEL_ACTIONS)
            and rest in (" giữa bầu trời", " dưới cầu vồng")):
        return f"{actor} bay{rest}."
    if family == "vehicle" and not air and action == "stay":
        return f"{actor} dừng lại{rest}."
    evidence = " ".join(plan.data["visible_features"])
    if family == "static" and _says(subject, "hoa"):
        if action == "bob" and (not rest or rest.startswith((" trong ", " dưới ", " bên "))):
            return f"{actor} lắc lư{rest}."
        if action == "stay" and _says(evidence, "cánh hoa") and (
            not rest or rest.startswith((" trong ", " dưới ", " bên "))
        ):
            return f"{actor} đã nở{rest}."
    return ""


def _child_wording(plan: _Plan, scene: Mapping[str, Any], line: str) -> str:
    if line == "Chú đi vòng qua chướng ngại vật.":
        obstacles = set(scene["props"]).intersection(OBSTACLE_CODES)
        if len(obstacles) == 1:
            obstacle = next(iter(obstacles))
            return f"Chú đi vòng qua {PROP_WORDS[obstacle][0]}."
    if (match := _FINISHED_JOURNEY.fullmatch(line)) and plan.name and match[1] == plan.name:
        return f"{plan.name} đã tới nơi rồi."
    if line == "Nó chờ đợi cho trời quang." and "raindrops" in scene["props"]:
        return f"{plan.name or 'Nó'} chờ trời tạnh mưa."
    return ""


def _try_draft_line(
    plan: _Plan, draft: list[dict[str, Any]], index: int, position: int, line: str, tempo: float,
) -> None:
    if not vietnamese_line(line) or hard_rule_categories(line):
        return
    scene = draft[index]
    lines = list(scene["narration"])
    lines[position] = line
    candidate = [*draft[:index], {**scene, "narration": lines}, *draft[index + 1:]]
    by_scene: dict[int, Counter[str]] = {}
    rows, faults = adapt_draft(plan, candidate, by_scene=by_scene)
    if by_scene[index + 1] or faults["OBSTACLE_NOT_DECLARED"] or faults["OBSTACLE_NOT_RESOLVED"]:
        return
    if faults:
        _, old_faults = adapt_draft(plan, draft)
        if faults - old_faults:
            return
    narrations = [" ".join(_plot_lines(row)) for row in rows.values()]
    if (
        not _fits_narration(plan, narrations[index])
        or len(narrations[index].split()) < ls.MIN_NARRATION_WORDS
        or not ls.subject_repeated(narrations, subject=plan.subject, character_name=plan.name)
        or over_band_scenes(narrations, plan.block["scene_seconds"], tempo)
    ):
        return
    scene["narration"][position] = line


def ground_final_narration(
    plan: _Plan, rows: Mapping[int, Mapping[str, Any]],
) -> dict[int, Mapping[str, Any]]:
    """Remove visible claims about an undrawn opening goal or name the actual flower prop."""
    grounded = dict(rows)
    evidence = " ".join([plan.subject, *plan.data["visible_features"]])
    own = {code for _, code in named_props(plan.subject, "")}  # the drawn subject is no missing prop
    for n, row in rows.items():
        props = _props_of(row)
        lines = []
        for index, line in enumerate(_plot_lines(row)):
            missing = [(word, code) for word, code in named_props(_STOPPED_RAIN.sub("", line), plan.name)
                       if code not in props | own and not _says(evidence, word)]
            rest = " ".join(other for i, other in enumerate(_plot_lines(row)) if i != index)
            # Never drop the only sentence that names the subject: the story would lose it.
            only_naming = _says(line, plan.subject) and not _says(rest, plan.subject)
            if n == 1 and missing and rest and not _WISH.search(line) and not only_naming:
                continue
            if "flower" in props and any(code == "flower_bush" for _, code in missing):
                repaired = _FLOWER_BUSH.sub(
                    lambda match: (
                        match[0] if match[0] == plan.name else "Bông hoa" if match[0][0].isupper() else "bông hoa"
                    ),
                    line,
                )
                line = _repaired(plan, [repaired])[0]
            lines.append(line)
        if lines != _plot_lines(row):
            grounded[n] = _with_lines(row, lines)
    return grounded


def drop_final_repeats(
    plan: _Plan, rows: Mapping[int, Mapping[str, Any]],
) -> Mapping[int, Mapping[str, Any]]:
    """Drop a later copy only if the displayed scene still works on its own and in the story."""
    kept = dict(rows)
    seen: set[tuple[str, ...]] = set()
    intro = _character_intro(plan, character_call(plan))
    for n in plan.numbers:
        for line in _plot_lines(rows[n]):
            short = plan.name + line[len(intro):] if plan.name and line.startswith(intro + " ") else line
            key = tuple(ls._words(short))
            if key not in seen:
                seen.add(key)
                continue
            lines = _plot_lines(kept[n])
            # Remove the later occurrence even when both are in the same scene.
            last = len(lines) - 1 - lines[::-1].index(line)
            changed = {**kept, n: _with_lines(kept[n], [*lines[:last], *lines[last + 1:]])}
            if _checked_repeat_edit(plan, n, kept, changed):
                kept = changed
            elif (plan.name and line == f"{plan.name} {_STILL_IN_GARDEN}"
                  and kept[n]["stage"]["move"] == "stay"):
                replacement = f"{plan.name} vẫn ở yên trong khu vườn."
                lines[last] = replacement
                changed = {**kept, n: _with_lines(kept[n], lines)}
                if _checked_repeat_edit(plan, n, kept, changed):
                    kept = changed
                    seen.add(tuple(ls._words(replacement)))
    return kept


def _checked_repeat_edit(
    plan: _Plan, n: int, before: Mapping[int, Mapping[str, Any]], after: Mapping[int, Mapping[str, Any]],
) -> bool:
    row = after[n]
    lines = _plot_lines(row)
    text = " ".join(lines)
    if len(text.split()) < ls.MIN_NARRATION_WORDS or not _fits_narration(plan, text):
        return False
    place = approved_place_code(row["background_en"])
    if place is None or not _plot_has_terms(plan, n, text):
        return False
    if Counter(mixed_findings(plan, after)) - Counter(mixed_findings(plan, before)):
        return False
    if (n > 1 and (previous := approved_place_code(after[n - 1]["background_en"]))
            and place_transition_issue(narration_place(previous), narration_place(place), lines)):
        return False
    family = motion_family(plan.subject)
    move = row["stage"]["move"]
    earlier = [line for i in plan.numbers if i < n for line in _plot_lines(after[i])]
    limit = 12 if age_band(plan) == "3-5" else 15
    for line in lines:
        if (
            not _STATEMENT.fullmatch(line) or len(line.split()) > limit
            or not narration_language_ok(line, plan.name) or not vietnamese_line(line)
            or hard_rule_categories(line) or _plot_line_issues(plan, n, line)
            or visual_findings(plan, n, line, row, earlier, sheet=(place, set()))
            or _modified_repeat(line, earlier)
            or unsupported_motion(line, move, family)
            or (goal_travel(line) and move not in TRAVEL_ACTIONS)
        ):
            return False
        earlier.append(line)
    seconds = plan.block["scene_seconds"]
    tempo = story_voice_tempo(family, len(after), seconds)
    narrations = [" ".join(_plot_lines(after[i])) for i in plan.numbers]
    return not over_band_scenes(narrations, seconds, tempo) and (
        family not in SILENCE_GATED_FAMILIES or len(after) != 5 or seconds != 7
        or planned_silence_share(narrations, tempo) <= MAX_SILENCE_SHARE
    )


def _walker_sentences(plan: _Plan, n: int, rows: Mapping[int, Mapping[str, Any]]) -> list[str]:
    """Reuse whole template sentences whose props, part, place and action still fit."""
    call = _approved_call(plan, "walker4")
    if not call or not plan.name or not approved_subject(plan, "walker4"):
        return []
    section = _approved_sections()["walker4"]
    marked, _, props, _, _, replacement = _template_rows(section, "walker4")[n - 1]
    row = rows[n]
    props_match = set(props) <= _props_of(row)
    place = approved_place_code(row["background_en"])
    move = row["stage"]["move"]
    if n == 1 and place not in {"garden", "garden_path", "garden_pond"}:
        return []
    values = approved_values(plan, "walker4", call, _character_intro(plan, call))
    candidates = []
    for marker, raw in marked:
        # The part sentence names no template prop or place; its motion and
        # observed body part are checked against this scene below.
        if n == 3 and marker == "part":
            candidates.append(raw.format(**values))
            continue
        if not props_match or (n == 3 and move != "cross"):
            continue
        if n == 4 and place != "meadow" and _says(raw, "bãi cỏ"):
            continue
        if marker == "optional":
            if n == 3 and approved_place_code(rows[n + 1]["background_en"]) != "meadow":
                continue
            if n == 5 and (move != "wag" or any(_says(line, "vẫy đuôi") for line in _plot_lines(row))):
                continue
        elif not (n == 3 and marker == "part" or n == 5 and marker == "keep"):
            continue
        candidates.append(raw.format(**values))
    if n == 3 and move in TRAVEL_ACTIONS:
        source = next(line for line in section.splitlines() if line.startswith("| try | "))
        replacement_cell = source.strip("|").split("|")[-1]
        if alternative := _ALT.search(replacement_cell):
            candidates.append(alternative[2].format(**values))
        candidates.append(replacement.format(**values))
    if (
        n in (4, 5) and place == "meadow" and "ball" in _props_of(row)
        # The colour is repeated only where this scene already states it.
        and any(_says(line, "quả bóng đỏ") for line in _plot_lines(row))
    ):
        candidates.append("Quả bóng đỏ ở trên bãi cỏ.")
    return candidates


def repair_planned_silence(
    plan: _Plan, rows: Mapping[int, Mapping[str, Any]],
) -> Mapping[int, Mapping[str, Any]]:
    """Add checked template sentences while using the existing final displayed-text safety call."""
    family = motion_family(plan.subject)
    seconds = plan.block["scene_seconds"]
    if family not in SILENCE_GATED_FAMILIES or len(rows) != 5 or seconds != 7:
        return rows
    tempo = story_voice_tempo(family, len(rows), seconds)
    narrations = [" ".join(_plot_lines(rows[n])) for n in plan.numbers]
    share = planned_silence_share(narrations, tempo)
    if share <= MAX_SILENCE_SHARE:
        return rows

    repaired = dict(rows)
    limit = 12 if age_band(plan) == "3-5" else 15
    for n in plan.numbers:
        row = repaired[n]
        lines = _plot_lines(row)
        if len(lines) >= len(STORY_KEYS):
            continue
        place = approved_place_code(row["background_en"])
        if not place:
            continue
        earlier = [line for other in repaired.values() for line in _plot_lines(other)]
        for line in _walker_sentences(plan, n, repaired):
            move = row["stage"]["move"]
            if (
                not _STATEMENT.fullmatch(line) or len(line.split()) > limit
                or not narration_language_ok(line, plan.name) or not vietnamese_line(line)
                or hard_rule_categories(line) or _plot_line_issues(plan, n, line)
                or _repaired(plan, [line]) != [line]
                or any(code not in _props_of(row) for _, code in named_props(line, plan.name))
                or visual_findings(plan, n, line, row, earlier, sheet=(place, set()))
                or _modified_repeat(line, lines)
                or unsupported_motion(line, move, family)
                or (goal_travel(line) and move not in TRAVEL_ACTIONS)
            ):
                continue
            candidate = list(narrations)
            candidate[n - 1] = " ".join([*lines, line])
            if not _fits_narration(plan, candidate[n - 1]) or over_band_scenes(candidate, seconds, tempo):
                continue
            candidate_share = planned_silence_share(candidate, tempo)
            if candidate_share >= share:
                continue
            narrations, share = candidate, candidate_share
            lines.append(line)
            earlier.append(line)
            repaired[n] = _with_lines(row, lines)
            if share <= MAX_SILENCE_SHARE:
                return repaired
            if len(lines) == len(STORY_KEYS):
                break
    return repaired
