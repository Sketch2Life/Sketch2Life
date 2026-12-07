"""Preview Vietnamese story prompts and check a pasted draft offline."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import learning_story as ls
from story_writer.checks import _plot_line_issues, visual_findings
from story_writer.plan import STORY_KEYS, _Plan, _make_plot_plan, _observed_facts
from story_writer.prompts import prompt_text
from story_writer.write import _DIRECTOR, _PLOT_FIXES, _plot_prompt


def _preview_plan(data: Mapping[str, Any]) -> _Plan:
    facts = data["learning"]["facts"]
    if not facts:
        facts = _observed_facts(str(data["confirmed_subject"]), data["visible_features"])
    return _make_plot_plan(data, facts)


def preview_plot_prompt(data: Mapping[str, Any]) -> None:
    """Print the initial writer request offline with locally available facts."""
    print(_DIRECTOR)
    print(_plot_prompt(_preview_plan(data), {}, {})[0])


def _pasted_rows(text: str) -> dict[int, dict[str, Any]]:
    if text.lstrip().startswith("{"):
        draft = json.loads(text)
        scenes = draft.get("scenes")
        if not isinstance(scenes, dict) or not 1 <= len(scenes) <= 5:
            raise ValueError("Expected a writer response with scenes.scene_1 through scenes.scene_5.")
        rows = {}
        for key, row in scenes.items():
            if re.fullmatch(r"scene_[1-5]", key) is None or not isinstance(row, dict):
                raise ValueError(f"Invalid scene entry {key!r}.")
            if any(not isinstance(row.get(field, ""), str) for field in (*STORY_KEYS, "background_en")):
                raise ValueError(f"Expected text fields in {key}.")
            props = row.get("props", [])
            if not isinstance(props, list) or any(
                not isinstance(prop, dict) or not isinstance(prop.get("name_en"), str) for prop in props
            ):
                raise ValueError(f"Expected a props array with name_en in {key}.")
            if not isinstance(row.get("stage", {}), dict):
                raise ValueError(f"Expected a stage object in {key}.")
            rows[int(key[-1])] = row
        return rows
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not 1 <= len(lines) <= 5:
        raise ValueError("Paste one scene per nonblank line, up to five scenes.")
    rows = {}
    for n, line in enumerate(lines, 1):
        sentences = re.split(r"(?<=[.!?…])\s+", line)
        if len(sentences) > len(STORY_KEYS):
            raise ValueError(f"Expected at most three sentences in scene {n}.")
        rows[n] = dict(zip(STORY_KEYS, sentences))
    return rows


def _report(
    plan: _Plan, rows: Mapping[int, Mapping[str, Any]],
) -> dict[int, list[dict[str, str]]]:
    earlier: list[str] = []
    found: dict[int, list[dict[str, str]]] = {}
    for n, row in sorted(rows.items()):
        for key in STORY_KEYS:
            if not (line := row.get(key)):
                continue
            issues = visual_findings(plan, n, line, row, earlier)
            try:
                basic = _plot_line_issues(plan, n, line)
            except ls.LearningStoryError:
                basic = ("SAFETY", "LEARNING_UNSAFE")
            if basic:
                issues.append(basic)
            earlier.append(line)
            for code, detail in issues:
                found.setdefault(n, []).append({
                    "field": key, "rule": code, "text": line, "detail": detail,
                    "fix": _PLOT_FIXES.get(code, code),
                })
    return found


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Print the story prompts offline and optionally check a pasted draft.",
    )
    parser.add_argument("subject")
    parser.add_argument("idea")
    parser.add_argument("--feature", action="append", default=[], help="Visible detail in Vietnamese. Repeat as needed.")
    parser.add_argument("--age-months", type=int, default=60, choices=range(36, 121), metavar="36–120")
    parser.add_argument("--max-words", type=int, default=25, help="Request's age-specific word limit per scene.")
    parser.add_argument(
        "--story-stdin", action="store_true",
        help="Paste one scene per line, or writer JSON to supply each scene's background and props.",
    )
    args = parser.parse_args()
    if args.max_words < ls.MIN_NARRATION_WORDS:
        parser.error(f"--max-words must be at least {ls.MIN_NARRATION_WORDS}")
    data = {
        "confirmed_subject": args.subject,
        "adult_confirmed_idea": args.idea,
        "visible_features": args.feature,
        "child_age_months": args.age_months,
        "learning": {"plot": True, "scene_count": 5, "max_words": args.max_words, "fact_count": 3,
                     "fact_source": "OBSERVATION", "facts": []},
    }
    plan = _preview_plan(data)
    print("Writer")
    print(_DIRECTOR)
    print(_plot_prompt(plan, {}, {})[0])
    print("\nQuality reviewer")
    print(prompt_text("reviewer", "quality_system"))
    print(prompt_text("reviewer", "quality_rubric"))
    print("Quality rewrite")
    print(prompt_text("rewrite", "quality_repair").format(age_rules=ls._age_rules(args.age_months, script=True)))
    if not args.story_stdin:
        return
    try:
        rows = _pasted_rows(sys.stdin.read())
    except ValueError as exc:
        parser.error(str(exc))
    findings = _report(plan, rows)
    print("Rule findings")
    print(json.dumps({"scenes": findings, "fallback_used": False}, ensure_ascii=False, indent=2))
    repairable = {
        n: [issue for issue in issues if issue["rule"] != "SAFETY"]
        for n, issues in findings.items()
    }
    repairable = {n: issues for n, issues in repairable.items() if issues}
    if repairable:
        print("\nSentence rewrite")
        print(_plot_prompt(plan, repairable, rows)[0])


if __name__ == "__main__":
    main()
