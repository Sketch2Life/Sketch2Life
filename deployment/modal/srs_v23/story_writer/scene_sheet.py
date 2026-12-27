"""Step 1 of the story writer: what is on screen, in codes, decided before a word is written.

The model plans five rows in catalogue codes; code checks them and, when they break a rule, uses the
staging of the approved template instead, so this step cannot fail a run. The same module holds the
checks a story made of model and template scenes has to pass as a whole (owner decision OD-3).
"""

from __future__ import annotations

import copy
import json
import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

import learning_story as ls

from story_writer.checks import (
    _EXTRA_PARTS,
    _FLOWERS,
    _HARD_OBSTACLES,
    _PART_ALIASES,
    OBSTACLE_CODES,
    _near_duplicate,
    _plot_name_problem,
    _says,
    _subject_core,
    obstacle_findings,
)
from story_writer.draft_adapter import (
    BEATS,
    approved_places,
    character_call,
    narration_place,
    place_transition_issue,
)
from story_writer.fallback import approved_scene_rows
from story_writer.kinds import (
    APPROVED_PROPS,
    FAMILY_ACTIONS,
    TRAVEL_ACTIONS,
    approved_place_code,
    motion_family,
)
from story_writer.lexicon import PLACE_WORDS, PROP_WORDS, named_props, spoken
from story_writer.plan import STORY_KEYS, _idea_text, _Plan, template_name
from story_writer.prompts import prompt_text

_LOG = logging.getLogger("video_director")


def wished_codes(plan: _Plan) -> set[str]:
    """Recognize catalogue wishes without treating adult text as executable instructions."""
    from story_writer.kinds import _PLACE_PATTERNS, _PROP_WORDS

    text = spoken(" ".join(str(plan.data.get(key) or "") for key in
                           ("adult_confirmed_idea", "adult_rewrite_hint")), plan.name)
    found = {code for _, code in named_props(text)}
    places = {**PLACE_WORDS, "biển": ("beach",)}
    for word, codes in places.items():
        if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text):
            found.add(codes[0])
    for code, pattern in _PLACE_PATTERNS:
        if re.search(rf"(?<!\w)(?:{pattern})(?!\w)", text):
            found.add(code)
    for code, words in _PROP_WORDS:
        if any(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text) for word in words):
            found.add(code)
    return found & (set(approved_places(motion_family(plan.subject))) | set(APPROVED_PROPS))


def sheet_codes(sheet: Sheet) -> set[str]:
    return {code for row in sheet.rows for code in (row["place"], *row["props"])}

# The Vietnamese words the writer is given for each place code.
_PLACE_NAMES = {
    "garden": "khu vườn", "garden_pond": "ao trong vườn", "garden_path": "lối đi trong vườn",
    "meadow": "bãi cỏ", "yard": "sân", "tree_branch": "trên cành cây", "sky_clouds": "bầu trời",
    "lake_bottom": "đáy hồ", "lake_surface": "mặt hồ", "village_road": "đường làng",
    "village_market": "chợ", "classroom": "lớp học",
    "beach": "bãi biển", "snowy_field": "cánh đồng tuyết", "mountain_meadow": "đồi núi",
    "living_room": "phòng khách", "kitchen": "nhà bếp", "stream": "con suối", "airport": "sân bay",
    "hospital_room": "phòng khám", "police_station": "đồn công an", "fire_station": "trạm cứu hỏa",
    "parking_lot": "bãi đỗ xe",
}


@dataclass(frozen=True)
class Sheet:
    """Five rows of screen codes; ``default`` says they are the staging of the approved template.

    ``idea_scenes`` are the scenes of a default sheet whose template row tells another goal than
    the one the adult asked for: the approved wording of such a row does not fit beside model text.
    """

    rows: list[dict[str, Any]]
    default: bool
    idea_scenes: tuple[int, ...] = ()


def goal_codes(plan: _Plan) -> list[str]:
    """The things of the catalogue the adult idea asks for: the goal of the story. The drawn
    subject is not its own goal ("Bông hoa đón những hạt mưa")."""

    return [code for word, code in named_props(_idea_text(plan), plan.name)
            if code not in OBSTACLE_CODES and not _says(plan.subject, word)]


def allowed_parts(plan: _Plan) -> set[str]:
    evidence = " ".join(plan.data.get("visible_features", ()))
    return {
        alias for mapping in (_PART_ALIASES, _EXTRA_PARTS) for name, aliases in mapping.items()
        for alias in aliases
        if alias.isascii() and (_says(evidence, name) or _says(evidence, alias))
    }


def goal_of(props: Sequence[Sequence[str]], actions: Sequence[str]) -> str:
    """The first thing, apart from what stands in a way, of the first scene that goes to one."""

    return next((prop for names, action in zip(props, actions, strict=True) if action == "go_to"
                 for prop in names if prop not in OBSTACLE_CODES), "")


def _goal_too_early(props: Sequence[Sequence[str]], actions: Sequence[str]) -> bool:
    """Is the goal listed before the scene that goes to it?"""

    goal = goal_of(props, actions)
    if not goal:
        return False
    reached = next(i for i, action in enumerate(actions) if action == "go_to" and goal in props[i])
    return any(goal in names for names in props[:reached])


def sheet_faults(plan: _Plan, rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """The rules a planned sheet breaks, by code."""

    family = motion_family(plan.subject)
    faults = []
    if len(rows) != len(BEATS):
        return ["SHEET_SHAPE"]
    for row, beat in zip(rows, BEATS, strict=True):
        if (
            not isinstance(row, Mapping) or row.get("beat") != beat
            or row.get("place") not in approved_places(family)
            or row.get("action") not in FAMILY_ACTIONS[family]
            or not isinstance(row.get("props"), list) or len(row["props"]) > 3
            or any(prop not in APPROVED_PROPS for prop in row["props"])
        ):
            return ["SHEET_SHAPE"]
    for before, row in pairwise(rows):
        if narration_place(row["place"]) != narration_place(before["place"]) and row["action"] not in TRAVEL_ACTIONS:
            faults.append("SHEET_PLACE_CHANGE")
    if _goal_too_early([row["props"] for row in rows], [row["action"] for row in rows]):
        faults.append("SHEET_GOAL_EARLY")
    goals = goal_codes(plan)
    if goals:
        # A drawn flower shows a bush of flowers, and a bush shows flowers.
        asked = set(goals) | (_FLOWERS if _FLOWERS.intersection(goals) else set())
        listed = [i for i, row in enumerate(rows) if asked & set(row["props"])]
        # A character that cannot travel is not asked to: its goal comes to it (rain, a rainbow).
        if not listed or family != "static" and not any(
            rows[i]["action"] in TRAVEL_ACTIONS for i in range(listed[0] + 1)
        ):
            faults.append("SHEET_GOAL")
    # A thing that blocks the way stays listed until a later scene travels past it.
    if family == "static" and any(set(row["props"]) & set(_HARD_OBSTACLES) - set(goals) for row in rows):
        faults.append("SHEET_OBSTACLE")
    elif family != "static":
        for code in set(rows[1]["props"]) & set(_HARD_OBSTACLES) - set(goals):
            passed = False
            for row in rows[2:]:
                if code not in row["props"]:
                    break
                if row["action"] in TRAVEL_ACTIONS:
                    passed = True
                    break
            if not passed:
                faults.append("SHEET_OBSTACLE")
    return faults


def repaired_rows(plan: _Plan, rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Code repairs of a planned sheet (repair ladder, step 1): the rules of ``sheet_faults`` are
    met by the smallest change, and no rule is relaxed. The rows must have the sheet's shape."""

    family = motion_family(plan.subject)
    fixed = [{**row, "props": list(dict.fromkeys(row["props"]))} for row in rows]
    # A rainbow is not walked into: as in the approved templates, the scene that reaches it crosses.
    if family != "flyer" and "cross" in FAMILY_ACTIONS[family]:
        for row in fixed:
            if row["action"] == "go_to" and "rainbow" in row["props"] and not (
                set(row["props"]) - {"rainbow"} - set(OBSTACLE_CODES)
            ):
                row["action"] = "cross"
    # A scene that does not travel stays in the place of the scene before it.
    for before, row in pairwise(fixed):
        if narration_place(row["place"]) != narration_place(before["place"]) and row["action"] not in TRAVEL_ACTIONS:
            row["place"] = before["place"]
    # The goal is drawn from the scene that travels to it, and not before.
    wanted = [*goal_codes(plan), goal_of([row["props"] for row in fixed], [row["action"] for row in fixed])]
    for goal in dict.fromkeys(filter(None, wanted)):
        reached = next((i for i, row in enumerate(fixed)
                        if i and goal in row["props"] and row["action"] in TRAVEL_ACTIONS), None)
        if reached is not None:
            for row in fixed[:reached]:
                row["props"] = [prop for prop in row["props"] if prop != goal]
    # A thing in the way stays listed through the scene that travels past it; when no later scene
    # travels, no obstacle is planned.
    if family == "static" and any(
        set(row["props"]) & set(_HARD_OBSTACLES) - set(goal_codes(plan)) for row in fixed
    ):
        obstacles = set(_HARD_OBSTACLES) - set(goal_codes(plan))
        for i, row in enumerate(fixed):
            row["props"] = [prop for prop in row["props"] if prop not in obstacles]
            if i in (1, 2, 3):
                needed = "raindrops" if i in (1, 2) else "cloud"
                incompatible = "cloud" if i in (1, 2) else "raindrops"
                row["props"] = [prop for prop in row["props"] if prop != incompatible and prop != needed]
                if len(row["props"]) == 3:
                    removable = next((prop for prop in reversed(row["props"])
                                      if prop not in goal_codes(plan)), None)
                    if removable is not None:
                        row["props"].remove(removable)
                row["props"].insert(0, needed)
    elif family != "static":
        goals = set(goal_codes(plan))
        for code in [prop for prop in fixed[1]["props"] if prop in _HARD_OBSTACLES and prop not in goals]:
            passing = next((i for i in range(2, len(fixed)) if fixed[i]["action"] in TRAVEL_ACTIONS), None)
            for i, row in enumerate(fixed[1:], 1):
                keep = passing is not None and i <= passing
                if keep and code not in row["props"] and len(row["props"]) < 3:
                    row["props"].append(code)
                elif not keep and i <= 2:
                    row["props"] = [prop for prop in row["props"] if prop != code]
    return fixed


def sheet_schema(family: str) -> dict[str, Any]:
    row = ls._object({
        "beat": {"type": "string", "enum": list(BEATS)},
        "place": {"type": "string", "enum": approved_places(family)},
        "props": {"type": "array", "maxItems": 3,
                  "items": {"type": "string", "enum": list(APPROVED_PROPS)}},
        "action": {"type": "string", "enum": list(FAMILY_ACTIONS[family])},
        "part": {"anyOf": [ls._string(40), {"type": "null"}]},
    })
    return ls._object({"sheet": {"type": "array", "minItems": 5, "maxItems": 5, "items": row}})


def _with_idea_goal(plan: _Plan, rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[int, ...]]:
    """The template staging with the goal the adult asked for in the place of the template's own.

    The template's goal is what its last scene shows and its first three do not. Nothing else of
    the staging changes; when the rows then break a sheet rule the template staging is kept.
    """

    wanted = goal_codes(plan)
    early = {prop for row in rows[:3] for prop in row["props"]}
    own = [prop for prop in rows[-1]["props"] if prop not in early and prop not in OBSTACLE_CODES]
    if not wanted or not own or set(wanted) & set(own) or wanted[0] in early or (
        wanted[0] in _FLOWERS and own[0] in _FLOWERS  # the drawn flower shows a bush of flowers
    ):
        return rows, ()
    swapped = [{**row, "props": list(dict.fromkeys(
        wanted[0] if prop == own[0] else prop for prop in row["props"]
    ))} for row in rows]
    if sheet_faults(plan, swapped):
        return rows, ()
    changed = [n for n, (old, new) in enumerate(zip(rows, swapped, strict=True), 1)
               if old["props"] != new["props"]]
    # The wish scene names the goal too, so its template row tells the template's goal.
    return swapped, tuple(dict.fromkeys((1, *changed)))


def default_sheet(plan: _Plan) -> Sheet:
    """The staging of the approved template, with the goal of the adult idea when it names one;
    a family without a template stays in one place with no prop."""

    named = copy.copy(plan)
    named.name = plan.name or template_name(plan, 0)
    template = approved_scene_rows(named)
    if template:
        rows = [{
            "beat": beat,
            "place": approved_place_code(template[n]["background_en"]),
            "props": [prop["name_en"] for prop in template[n]["props"]],
            "action": template[n]["stage"]["move"],
            "part": None,
        } for n, beat in enumerate(BEATS, 1)]
    else:
        family = motion_family(plan.subject)
        actions = FAMILY_ACTIONS[family]
        moving = next((action for action in ("cross", "enter") if action in actions), actions[0])
        resting = "stay" if "stay" in actions else actions[0]
        place = {"flyer": "sky_clouds", "swimmer": "lake_bottom", "vehicle": "village_road"}.get(family, "garden")
        rows = [{"beat": beat, "place": place, "props": [], "action": action, "part": None}
                for beat, action in zip(BEATS, (moving, resting, moving, moving, resting), strict=True)]
        return Sheet(rows, True)
    rows, idea_scenes = _with_idea_goal(plan, rows)
    return Sheet(rows, True, idea_scenes)


# The scenes of the try and the success: a story in which the character only stands is dull.
_MOVING_BEATS = (2, 3)


def lively_rows(plan: _Plan, rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """A planned sheet in which a character that can travel does so when it tries and when it
    succeeds. The planned rows are kept when that change would break a sheet rule."""

    actions = FAMILY_ACTIONS[motion_family(plan.subject)]
    ways = ("cross", "go_to", *actions)
    way = next((a for a in ways if a in actions and a in TRAVEL_ACTIONS), None)
    moved = [dict(row) for row in rows]
    if way is not None:
        for i in _MOVING_BEATS:
            if moved[i]["action"] not in TRAVEL_ACTIONS:
                moved[i]["action"] = way
    return moved if not sheet_faults(plan, moved) else [dict(row) for row in rows]


def read_sheet(plan: _Plan, context: str, model: ls.GenerateJson) -> Sheet:
    family = motion_family(plan.subject)
    try:
        answer = ls._load(model(
            prompt_text("writer", "sheet_planner"),
            f"{context}\nGOAL_PROPS: {json.dumps(goal_codes(plan))}", sheet_schema(family), 700,
        ))
        rows = answer.get("sheet")
        if not isinstance(rows, list):
            faults = ["SHEET_SHAPE"]
        else:
            faults = sheet_faults(plan, rows)
            if faults and "SHEET_SHAPE" not in faults:
                repaired = repaired_rows(plan, rows)
                if not sheet_faults(plan, repaired):
                    _LOG.warning("story_sheet_repaired codes=%s", ",".join(sorted(set(faults))))
                    rows, faults = repaired, []
    except (ls.LearningStoryError, ValueError):
        faults = ["SHEET_UNREADABLE"]
    if faults:
        _LOG.warning("story_sheet_default codes=%s", ",".join(sorted(set(faults))))
        return default_sheet(plan)
    rows = lively_rows(plan, rows)
    parts = allowed_parts(plan)
    return Sheet([{
        "beat": row["beat"], "place": row["place"], "props": list(dict.fromkeys(row["props"])),
        "action": row["action"], "part": row["part"] if row.get("part") in parts else None,
    } for row in rows], False)


def sheet_context(sheet: Sheet) -> str:
    """The locked sheet as the writer reads it, with the Vietnamese words of its place and props."""

    shown = [{
        "scene": n, "beat": row["beat"], "place": row["place"], "place_words": _PLACE_NAMES[row["place"]],
        "props": row["props"], "prop_words": [PROP_WORDS[code][0] for code in row["props"]],
        "action": row["action"], "part": row["part"],
    } for n, row in enumerate(sheet.rows, 1)]
    return f"SCENE_SHEET: {json.dumps(shown, ensure_ascii=False)}"


def draft_scenes(sheet: Sheet, narrations: Sequence[Sequence[str]]) -> list[dict[str, Any]]:
    """The draft the checks read: the sheet's screen with the writer's words."""

    return [
        {**row, "props": list(row["props"]), "narration": list(lines)}
        for row, lines in zip(sheet.rows, narrations, strict=True)
    ]


def _lines(row: Mapping[str, Any]) -> list[str]:
    return [row[key] for key in STORY_KEYS if row.get(key)]


def _listed(row: Mapping[str, Any]) -> list[str]:
    return [prop["name_en"] for prop in row["props"]]


def obstacle_scenes(
    plan: _Plan, narrations: Sequence[Sequence[str]], props: Sequence[Sequence[str]],
    actions: Sequence[str],
) -> list[tuple[str, list[int]]]:
    """Every broken obstacle rule with the numbers of the scenes it concerns."""

    found = []
    for kind, code in obstacle_findings(plan, narrations, props, actions, goal_of(props, actions)):
        scenes = [
            n for n, (lines, listed) in enumerate(zip(narrations, props, strict=True), 1)
            if n > 1 and (code in listed or any(
                named == code for line in lines for _, named in named_props(line, plan.name)
            ))
        ]
        found.append((kind, scenes or [2]))
    return found


_OTHER_CALLS = ("chú", "cô", "cậu", "anh", "chị", "bác")


def mixed_findings(plan: _Plan, rows: Mapping[int, Mapping[str, Any]]) -> list[str]:
    """Why model and template scenes together do not make one story; empty when they do."""

    narrations = [_lines(rows[n]) for n in plan.numbers]
    props = [_listed(rows[n]) for n in plan.numbers]
    actions = [rows[n]["stage"]["move"] for n in plan.numbers]
    found = [kind for kind, _ in obstacle_scenes(plan, narrations, props, actions)]
    for previous, n in pairwise(plan.numbers):
        before, after = rows[previous], rows[n]
        if bool(before.get("approved_template")) == bool(after.get("approved_template")):
            continue
        places = [narration_place(code) if (code := approved_place_code(row["background_en"]))
                  else row["stage"]["place"] for row in (before, after)]
        if places[0] != places[1] and (issue := place_transition_issue(*places, narrations[n - 1])):
            found.append(issue)
    if _goal_too_early(props, actions):
        found.append("GOAL_PROP_BEFORE_REACHED")
    call = character_call(plan)
    core = ls._normal(_subject_core(plan))
    short = core.split()[-1] if core else ""
    named = "|".join(map(re.escape, filter(None, (ls._normal(plan.name), core, short))))
    earlier: list[str] = []
    for lines in narrations:
        for line in lines:
            if _plot_name_problem(plan, line):
                found.append("NAME")
            if call in _OTHER_CALLS and any(
                match[1] != call
                for match in re.finditer(rf"\b({'|'.join(_OTHER_CALLS)}) (?:{named})\b", ls._normal(line))
            ):
                found.append("CALL_WORD")
            if _near_duplicate(line, earlier):
                found.append("REPEAT")
            earlier.append(line)
    if not ls.subject_repeated(
        [" ".join(lines) for lines in narrations], subject=plan.subject, character_name=plan.name,
    ):
        found.append("SUBJECT_NOT_REPEATED")
    return found
