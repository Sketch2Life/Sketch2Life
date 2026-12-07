"""FEAT-099 P1: measure the part-cutting routes on synthetic drawings.

Steps, in order. ``paint``, ``read`` and ``cut`` call Modal and spend GPU time: they run only after the
owner has said yes to the batch (``plan/GPU_BATCH_P1.md``). ``plan`` and ``score`` are offline.

    python features/FEAT-099-video-motion-and-guide-level/evidence/parts_bench.py plan
    ... parts_bench.py paint     # FLUX paints the 12 drawings (L40S)
    ... parts_bench.py read      # the vision model reads family, facing and part boxes (L40S)
    ... parts_bench.py cut       # SAM 3 by name and by box, SAM 2.1 by box (L4)
    ... parts_bench.py cut --routes sam3_text     # by name only: needs no part reading
    ... parts_bench.py score     # report.json, REPORT.md and contact sheets

``--subjects dog,car`` limits a step to some recipe drawings; ``--out DIR`` writes elsewhere.
Every step skips what it already has, so an interrupted run can be repeated.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "backend" / "src"))

from sketch2life.benchmark.part_masks.report import (
    Case,
    box_answer,
    overlay,
    painted_case,
    painted_table,
    route_found,
    route_table,
    scoring_cases,
)
from sketch2life.benchmark.part_masks.scoring_set import PAINTED_PROMPTS
from sketch2life.domain.layer_rig import PART_CONCEPTS, facing_of
from sketch2life.infrastructure.story_video.layers.parts import (
    part_boxes_from_masks,
)

FLUX_APP = "sketch2life-srs23-flux-image-dev"
CUT_APP = "sketch2life-srs23-part-segment-dev"
CHUNK = 40


def painted_cases(out: Path) -> list[Case]:
    return [
        painted_case(subject, family, path.read_bytes())
        for subject, family, _prompt in PAINTED_PROMPTS
        if (path := out / "painted" / f"{subject}.png").is_file()
    ]


def load(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def save(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def paint(out: Path) -> None:
    import modal

    (out / "painted").mkdir(exist_ok=True)
    if len(painted_cases(out)) == len(PAINTED_PROMPTS):
        print("all drawings are there")
        return
    function = modal.Function.from_name(FLUX_APP, "paint-part-benchmark-drawings",
                                        environment_name="dev")
    started = time.perf_counter()
    result = function.remote()
    for drawing in result["drawings"]:
        (out / "painted" / f"{drawing['subject']}.png").write_bytes(drawing["png"])
    print(f"{len(result['drawings'])} drawings in {time.perf_counter() - started:.0f} s")


def read(out: Path, cases: list[Case]) -> None:
    from sketch2life.application.video_pipeline.ports import VideoPipelineError
    from sketch2life.infrastructure.story_video.modal_part_reading import (
        ModalPartReading,
    )

    path = out / "readings.json"
    readings = load(path, {})
    reader = ModalPartReading()
    for case in cases:
        if case.name in readings and not readings[case.name].get("error"):
            continue
        started = time.perf_counter()
        try:
            found = reader.read(case.crop_png)
            entry = {**asdict(found), "error": None}
        except VideoPipelineError as failed:
            entry = {"family": None, "facing": None, "parts": [], "error": failed.code}
        entry["seconds"] = round(time.perf_counter() - started, 1)
        readings[case.name] = entry
        save(path, readings)
        print(case.name, entry["family"], len(entry["parts"]), entry["seconds"], flush=True)


def cut(out: Path, cases: list[Case], routes: tuple[str, ...]) -> None:
    import modal

    readings = load(out / "readings.json", {})
    if set(routes) - {"sam3_text"}:
        missing = [case.name for case in cases if case.name not in readings]
        if missing:
            raise SystemExit(f"read these first: {', '.join(missing[:5])} ({len(missing)} in all)")
    path = out / "answers.json"
    kept = load(path, {"answers": [], "runs": []})
    done = {(item["id"], item["route"]) for item in kept["answers"]}
    waiting = [case for case in cases if any((case.name, route) not in done for route in routes)]
    function = modal.Function.from_name(CUT_APP, "cut-drawing-parts", environment_name="dev")
    for start in range(0, len(waiting), CHUNK):
        batch = waiting[start : start + CHUNK]
        started = time.perf_counter()
        result = function.remote(
            {
                "drawings": [
                    {
                        "id": case.name,
                        "png": case.crop_png,
                        "boxes": [
                            {"concept": concept, "box": box}
                            for concept, box in readings.get(case.name, {}).get("parts", [])
                        ],
                    }
                    for case in batch
                ],
                "routes": list(routes),
            }
        )
        for answer in result.pop("answers"):
            for part in answer["parts"]:
                part["png"] = base64.b64encode(part["png"]).decode("ascii")
            kept["answers"].append(answer)
        kept["runs"].append({**result, "drawings": len(batch),
                             "seconds": round(time.perf_counter() - started, 1)})
        save(path, kept)
        print(kept["runs"][-1], flush=True)


def answers_of(out: Path, cases: list[Case]) -> list[dict]:
    kept = load(out / "answers.json", {"answers": []})["answers"]
    for answer in kept:
        for part in answer["parts"]:
            part["png"] = base64.b64decode(part["png"])
    readings = load(out / "readings.json", {})
    boxed = [
        box_answer(case, [(concept, tuple(box)) for concept, box in readings[case.name]["parts"]])
        for case in cases
        if case.name in readings
    ]
    return kept + boxed


def reading_summary(cases: list[Case], readings: dict) -> dict:
    """How often the model named the right family and the way the subject looks."""

    family, facing = [], []
    for case in cases:
        entry = readings.get(case.name)
        if entry is None:
            continue
        family.append(entry["family"] == case.family)
        truth = case.drawing.parts
        if truth:
            subject = case.drawing.ink.getbbox()
            drawn = facing_of(part_boxes_from_masks(truth, subject))
            if drawn is not None:
                facing.append(entry["facing"] == drawn)
    return {
        "drawings": len(family),
        "family_right": sum(family),
        "facing_checked": len(facing),
        "facing_right": sum(facing),
        "errors": sum(bool(entry.get("error")) for entry in readings.values()),
    }


def sheet(path: Path, cases: list[Case], answers: list[dict], columns: list[tuple]) -> None:
    width, height = 260, 200
    page = Image.new("RGB", (width * (len(columns) + 1), (height + 18) * len(cases)), "white")
    draw = ImageDraw.Draw(page)
    for row, case in enumerate(cases):
        top = row * (height + 18)
        draw.text((6, top + 3), case.name, fill="black")
        shown = [case.drawing.image.crop(case.window)]
        for column, (route, threshold) in enumerate(columns, start=1):
            draw.text((column * width + 6, top + 3), f"{route} {threshold or ''}", fill="black")
            shown.append(overlay(case, route_found(case, answers, route, threshold)))
        for column, picture in enumerate(shown):
            picture.thumbnail((width - 8, height - 4))
            page.paste(picture, (column * width + 4, top + 18))
    page.save(path)


def score(out: Path, recipes: list[Case]) -> None:
    painted = painted_cases(out)
    answers = answers_of(out, recipes + painted)
    rows = route_table(recipes, answers)
    painted_rows = painted_table(painted, answers) if painted else []
    kept = load(out / "answers.json", {"runs": []})
    report = {
        "reading": reading_summary(recipes + painted, load(out / "readings.json", {})),
        "recipe_drawings": [asdict(row) for row in rows],
        "painted_drawings": [asdict(row) for row in painted_rows],
        "runs": kept.get("runs", []),
    }
    save(out / "report.json", report)
    bar = (
        "Bar (plan Rev 8): mean overlap at least 0.60, every needed part on at least 70% of the "
        "recipe drawings, at least 7 of 12 painted drawings moving a part."
    )
    lines = ["# Part-cutting routes on synthetic drawings", "", bar, "",
             "| Route | Score from | Overlap | All parts | Engine ok | Passes | Errors | s |",
             "|---|---|---|---|---|---|---|---|"]
    lines += [
        f"| {r.route} | {r.threshold or '-'} | {r.mean_overlap:.2f} | {r.share_all_found:.0%} | "
        f"{r.gate_ok}/{r.drawings} | {'yes' if r.passes else 'no'} | {r.errors} | "
        f"{r.median_seconds:.2f} |"
        for r in rows
    ]
    if painted_rows:
        lines += ["", "Painted drawings:", "", "| Route | Score from | Engine ok | Refused for |",
                  "|---|---|---|---|"]
        lines += [
            f"| {r.route} | {r.threshold or '-'} | {r.gate_ok}/{r.drawings} | "
            f"{', '.join(f'{k} {v}' for k, v in r.reasons.items()) or '-'} |"
            for r in painted_rows
        ]
    lines += ["", f"Reading: {json.dumps(report['reading'])}", ""]
    (out / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    best = {}
    for row in rows:
        kept_row = best.get(row.route)
        if kept_row is None or (row.gate_ok, row.mean_overlap) > (kept_row.gate_ok,
                                                                  kept_row.mean_overlap):
            best[row.route] = row
    columns = [(row.route, row.threshold) for row in best.values()]
    if painted:
        sheet(out / "painted_sheet.png", painted, answers, columns)
    sheet(out / "recipe_sheet.png", recipes[::3], answers, columns)
    print((out / "REPORT.md").read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=("plan", "paint", "read", "cut", "score"))
    parser.add_argument("--subjects")
    parser.add_argument("--routes", default="sam3_text,sam3_box,sam2_box")
    parser.add_argument("--out", type=Path, default=HERE / "parts_bench")
    options = parser.parse_args()
    options.out.mkdir(parents=True, exist_ok=True)
    if options.step == "paint":
        paint(options.out)
        return
    subjects = tuple(options.subjects.split(",")) if options.subjects else None
    recipes = scoring_cases(subjects)
    cases = recipes + painted_cases(options.out)
    if options.step == "plan":
        size = sum(len(case.crop_png) for case in cases)
        print(f"{len(recipes)} recipe drawings, {len(cases) - len(recipes)} painted, "
              f"{size / 1e6:.1f} MB of crops, parts asked: {', '.join(PART_CONCEPTS)}")
    elif options.step == "read":
        read(options.out, cases)
    elif options.step == "cut":
        cut(options.out, cases, tuple(options.routes.split(",")))
    else:
        score(options.out, recipes)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
