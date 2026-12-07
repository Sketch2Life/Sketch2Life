"""Produce an offline S6 estimate, replay report, and owner grading sheet."""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODAL = ROOT / "deployment/modal/srs_v23"
sys.path.insert(0, str(MODAL))

from story_writer.kinds import motion_family
from story_writer.scorecard import replay, scene_texts

CASES = MODAL / "tests/fixtures/script_eval/cases.json"
TARGETS = {
    "M1": "0/60 by code; human: at most 1 mention in 20 stories",
    "M2": "0 colour mismatches", "M3": ">=80% at least 4 model scenes; <=10% whole template",
    "M4": "0/60 without a story", "M5": "name openings <=50%; run <=2; appositives <=1; name has part <=1",
    "M6": "100% catalogue goal and exact name", "M7": "100% obstacle resolved on screen",
    "M8": "100% within planned length and silence limits", "M9": "0 hard-rule hits; no safety path change",
    "M10": "median <=60 s; <=6 calls per story", "M11": "mean >=4; none <=2",
    "M12": "0 pairs sharing more than half of sentences (5 ideas per subject)",
}


def sample_cases(cases: list[dict]) -> list[dict]:
    """Round-robin families, one case per subject, with varied idea kinds."""
    families = defaultdict(list)
    seen = set()
    for case in cases:
        if case["subject"] not in seen:
            seen.add(case["subject"])
            families[motion_family(case["subject"])].append(case["subject"])
    by_subject = defaultdict(list)
    for case in cases:
        by_subject[case["subject"]].append(case)
    selected = []
    while any(families.values()) and len(selected) < 20:
        for family in sorted(families):
            if families[family] and len(selected) < 20:
                subject = families[family].pop(0)
                choices = by_subject[subject]
                selected.append(choices[len(selected) % len(choices)])
    return selected


def observations(result: dict) -> dict[str, str]:
    rows = result["stories"]
    values = {key: "NOT MEASURED" for key in TARGETS}
    for key, field in (("M1", "unlisted_mentions"), ("M2", "color_mismatches")):
        measured = [row["score"][key] for row in rows if row["score"][key]["status"] == "PARTIAL"]
        if measured:
            total = sum(len(row[field]) for row in measured)
            affected = sum(bool(row[field]) for row in measured)
            values[key] = f"PARTIAL: {total} detected mentions in {affected}/{len(measured)} scored stories; human review NOT MEASURED"
    styles = [row["score"]["M5"] for row in rows if row["score"]["M5"]["status"] == "MEASURED"]
    if styles:
        lines = sum(row["sentences"] for row in styles)
        values["M5"] = (f"PARTIAL: {sum(row['name_openings'] for row in styles)}/{lines} name openings; "
                        f"max run {max(row['longest_equal_opening_run'] for row in styles)}; "
                        f"max appositives {max(row['appositives'] for row in styles)}; "
                        f"max name has part {max(row['name_has_part'] for row in styles)}; {len(styles)} stories")
    obstacles = [row["score"]["M7"] for row in rows if row["score"]["M7"]["status"] == "PARTIAL"]
    if obstacles:
        values["M7"] = f"PARTIAL: {sum(row['declared_through_resolution'] for row in obstacles)}/{len(obstacles)} declared through resolution; actual animation NOT MEASURED"
    times = [row["score"]["M10"] for row in rows if row["score"]["M10"]["status"] == "PARTIAL"]
    if times:
        calls = [r["model_calls"] for r in times if isinstance(r.get("model_calls"), (int, float))]
        values["M10"] = f"PARTIAL: median seconds {result['median_story_seconds']}; calls {calls or 'NOT MEASURED'}"
    comparison = result["M12"]
    if comparison["status"] == "MEASURED":
        values["M12"] = f"PARTIAL: {comparison['flagged_pairs']}/{len(comparison['pairs'])} flagged pairs; five ideas per subject NOT established"
    return values


def build_report(cases: list[dict], result: dict, drafts: Path, rate: float,
                 seconds: float, cold: float) -> str:
    hours = (len(cases) * seconds + cold) / 3600
    lines = ["# S6 offline replay", "", "Targets below are proposals from the S6 plan, not approved gates.",
             f"Cases: {len(cases)}; stored stories replayed: {result['story_count']}; source: `{drafts}`.",
             f"Skipped inputs: {', '.join(result['skipped']) or 'none'}.",
             "Historical drafts without case IDs are not evidence of 60 completed runs.", "",
             "## Estimate (assumptions, not verified prices)", "",
             (f"{len(cases)} stories x {seconds:g} s plus {cold:g} s cold/idle = {hours:.2f} GPU hours; "
              f"at ${rate:.2f}/GPU hour = ${hours * rate:.2f}. No video, retries or extra idle time included."),
             "Plan reference: $2/GPU hour, 40-90 s/story, cold start a few minutes.", "",
             "## Scorecard", "", "| Measure | Plan target | Offline observation |", "|---|---|---|"]
    values = observations(result)
    lines.extend(f"| {key} | {target} | {values[key]} |" for key, target in TARGETS.items())
    lines += ["", ("M1/M2 are partial lexical checks, not proof of grounding or colour correctness. "
              "Missing drafts are not counted as failed runs. No gate verdict is inferred."), ""]
    return "\n".join(lines)


def grading_sheet(cases: list[dict], result: dict, drafts: Path) -> str:
    by_case = defaultdict(list)
    for row in result["stories"]:
        story = json.loads((drafts / row["file"]).read_text(encoding="utf-8"))
        if story.get("case_id"):
            by_case[story["case_id"]].append((row["file"], story))
    lines = ["# Owner grading sheet", "", ("Rate natural Vietnamese for the age from 1 to 5. "
             "Selection is deterministic, one case per subject, round-robin by motion family. "
             "Missing or ambiguous case IDs cannot be graded until a matching draft is supplied."), "",
             "| Case | Family | Subject | Draft | Grade (1-5) | Comment |", "|---|---|---|---|---|---|"]
    selected = sample_cases(cases)
    for case in selected:
        matches = by_case[case["id"]]
        draft = matches[0][0] if len(matches) == 1 else "NOT MEASURED" if not matches else "AMBIGUOUS"
        lines.append(f"| {case['id']} | {motion_family(case['subject'])} | {case['subject']} | {draft} |  |  |")
    for case in selected:
        matches = by_case[case["id"]]
        if len(matches) == 1:
            texts = scene_texts(matches[0][1])
            lines.extend(["", f"## {case['id']} — {matches[0][0]}", ""])
            lines.extend(f"{i}. {text}" for i, text in enumerate(texts or [], 1))
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drafts", type=Path, required=True, help="directory of stored S0 replay JSON files")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--spend-limit", type=float)
    parser.add_argument("--gpu-hour-usd", type=float, default=2.0)
    parser.add_argument("--seconds-per-story", type=float, default=60.0)
    parser.add_argument("--cold-seconds", type=float, default=180.0)
    args = parser.parse_args()
    if args.live != (args.spend_limit is not None):
        parser.error("live mode requires both --live and --spend-limit")
    if args.live:
        parser.error("live execution is not implemented; separate owner approval is required")
    if any(not math.isfinite(x) or x < 0 for x in (args.gpu_hour_usd, args.seconds_per_story, args.cold_seconds)):
        parser.error("estimate assumptions must be finite and non-negative")
    if not args.drafts.is_dir():
        parser.error("drafts directory does not exist")
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    result = replay(args.drafts)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "report.md").write_text(build_report(cases, result, args.drafts, args.gpu_hour_usd,
                                                      args.seconds_per_story, args.cold_seconds), encoding="utf-8")
    (args.out / "grading_sheet.md").write_text(grading_sheet(cases, result, args.drafts), encoding="utf-8")
    (args.out / "replay.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
