"""FEAT-101 P3 and P4: ten videos, each with another drawing and another thing that goes wrong.

    backend/.venv/Scripts/python.exe features/FEAT-101-ai-knowledge-video-pipeline/evidence/offline_10_videos.py

The same stand-ins as ``offline_e2e.py`` (no real model, pictures drawn by code, a tone for the
voice). Ten plans through the real director, story checks, painting gates, renderer, assembly and
technical check; in each a different step fails on purpose. Passing means a video came out and passed
the technical check, and that the failed step left what the plan says it should. It says nothing about
picture or voice quality. The drawings are FEAT-099 test paintings, not a child's.
"""

from __future__ import annotations

import io
import json
import logging
import multiprocessing
import os
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import offline_e2e as base  # noqa: E402  (puts the backend and worker on the path)
from PIL import Image, ImageDraw  # noqa: E402

from sketch2life.application.services.story_knowledge import StoryKnowledge  # noqa: E402
from sketch2life.application.video_pipeline.orchestrator import VideoPipeline  # noqa: E402
from sketch2life.application.video_pipeline.ports import VideoPipelineError  # noqa: E402

OUT = HERE / "offline_10_videos"
PAINTED = base.DRAWING.parent
HITS: Counter = Counter()  # how often each broken stand-in was really used


class PoolLost(logging.Handler):
    def emit(self, record):
        if record.getMessage().startswith("layers_render_pool_lost"):
            HITS["render"] += 1


def png(picture: Image.Image) -> bytes:
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def director(subject: str, *, no_direction: bool = False):
    def answer(system: str, prompt: str, schema: dict, _length: int) -> str:
        if "reviews" in schema["properties"]:
            numbers = schema["properties"]["reviews"]["items"]["properties"]["scene"]["enum"]
            return json.dumps({"reviews": [
                {"scene": n, "new_claim": False, "age_unfit": False, "mismatch": False,
                 "unsafe": False} for n in numbers
            ]})
        called = subject.capitalize()
        lines = (
            f"{called} ra ngoài chơi.", f"{called} nhìn quanh.", f"{called} đi thật chậm.",
            f"{called} dừng lại nghỉ.", f"{called} vui trong nắng.", f"{called} chào tạm biệt.",
        )
        HITS["director"] += no_direction
        scenes = {}
        for name, shape in schema["properties"]["scenes"]["properties"].items():
            number = int(name.split("_")[1])
            free = sum(key.startswith("story_") for key in shape["properties"])
            stage = {
                key: ([] if value.get("type") == "array" else value["enum"][0])
                for key, value in shape["properties"]["stage"]["properties"].items()
            }
            places = ("garden", "meadow", "road", "pond", "forest", "farm", "room")
            stage.update(
                place=places[(number - 1) % len(places)],
                view="wide" if number == 1 else "medium",
                light=("day", "evening", "night")[(number - 1) % 3],
                move=("enter", "stay", "cross", "stay", "go_to", "leave", "stay")[(number - 1) % 7],
            )
            scenes[name] = {
                "title": f"Cảnh {number}",
                **{f"story_{k}": lines[(number + k - 2) % 6] for k in range(1, free + 1)},
                "key_term": subject,
                "background_en": "" if no_direction else (
                    "A sunny garden with round bushes." if number % 2
                    else "A wide green meadow under a blue sky."
                ),
                "props": [] if no_direction else [
                    {"name_en": "red flower", "side": "right", "size": "medium"},
                    {"name_en": "grey rock", "side": "left", "size": "small"},
                ],
                "stage": stage,
            }
        out: dict = {"scenes": scenes}
        if "title" in schema["properties"]:
            out["title"] = f"{called} đi chơi"
        return json.dumps(out, ensure_ascii=False)

    return answer


class Down:
    def paint(self, _requests):
        HITS["paint"] += 1
        raise VideoPipelineError("VIDEO_PICTURE_PAINT_FAILED")

    def paint_ahead(self, _requests):
        pass

    def check_picture(self, *_args):
        HITS["check"] += 1
        raise VideoPipelineError("VIDEO_PICTURE_CHECK_FAILED")

    def cut_things(self, _items):
        HITS["cut"] += 1
        raise VideoPipelineError("VIDEO_PICTURE_CUT_FAILED")


class RefusesAll:
    def check_picture(self, *_args):
        HITS["check"] += 1
        return ("OFF_REQUEST",)


class Accepts:
    def check_picture(self, *_args):
        return ()


class FindsNothing:
    def cut_things(self, items):
        HITS["cut"] += 1
        return [None for _item in items]


class GreyPaper(base.Painter):
    """Props painted on uneven grey, which the paper cut cannot separate."""

    def paint(self, requests):
        painted = super().paint(requests)
        for place, request in enumerate(requests):
            if request.kind == "prop":
                picture = Image.new("RGB", (768, 768), (90, 90, 90))
                draw = ImageDraw.Draw(picture)
                for step in range(0, 768, 8):
                    draw.line((0, step, 767, step), fill=(190, 190, 190), width=4)
                draw.ellipse((200, 150, 560, 700), fill=(200, 30, 40))
                painted[place] = png(picture)
        return painted


class CutsByName:
    def cut_things(self, items):
        HITS["cut"] += 1
        mask = Image.new("L", (768, 768), 0)
        ImageDraw.Draw(mask).ellipse((200, 150, 560, 700), fill=255)
        return [mask for _item in items]


class VoiceSetDown(base.Tone):
    def synthesize_many(self, _texts):
        HITS["voice"] += 1
        raise VideoPipelineError("VIDEO_NARRATION_FAILED")


def dies_in_a_child(frames, *, size, fps):
    """A render process that dies, as one out of memory would."""

    if multiprocessing.parent_process() is not None:
        os._exit(1)
    return base.encode(frames, size=size, fps=fps)


# (drawing, subject, age, what goes wrong, what the backgrounds must be, extras)
BROKEN = {  # the stand-in that must really have been used, by drawing
    "bicycle": "paint", "bus": "check", "butterfly": "check", "car": "cut", "cat": "cut",
    "dog": "cut", "dolphin": "voice", "dragonfly": "director", "fish": "render",
}
BOTH = ["grey rock", "red flower"]
PROPS = {  # the props that must have been cut, by drawing
    "bee": BOTH, "bicycle": [], "bus": [], "butterfly": [], "car": BOTH, "cat": BOTH, "dog": [],
    "dolphin": BOTH, "dragonfly": [], "fish": BOTH,
}
CASES = (
    ("bee", "con ong", 60, "nothing", "AI", {}),
    ("bicycle", "xe đạp", 42, "painter down", "SET", {"painter": Down()}),
    ("bus", "xe buýt", 72, "picture check down", "SET", {"checker": Down()}),
    ("butterfly", "con bướm", 50, "every picture refused", "SET", {"checker": RefusesAll()}),
    ("car", "ô tô", 96, "cutter down", "AI", {"cutter": Down()}),
    ("cat", "con mèo", 84, "grey paper, cut by name", "AI",
     {"painter": GreyPaper(), "cutter": CutsByName()}),
    ("dog", "con chó", 108, "grey paper, nothing found", "AI",
     {"painter": GreyPaper(), "cutter": FindsNothing()}),
    ("dolphin", "cá heo", 66, "voice set down", "AI", {"voice": VoiceSetDown()}),
    ("dragonfly", "chuồn chuồn", 54, "no picture words from the writer", "AI",
     {"no_direction": True}),
    ("fish", "con cá", 120, "render processes die", "AI", {"encode": dies_in_a_child}),
)


def one(drawing: str, subject: str, age: int, wrong: str, extras: dict) -> dict:
    features = ["phần đầu", "phần đuôi"]
    block = base.build_learning_request(
        context={"age_months": age, "interests_summary": ""}, subject=subject,
        visible_features=features, lesson_notes=None, enabled=True, pipeline=True,
    )
    request = {
        "confirmed_subject": subject, "visible_features": features, "child_age_months": age,
        "topic": "Khám phá", "adult_confirmed_idea": "", "rewrite_instruction": None,
        "learning": block,
    }
    data = dict(StoryKnowledge(None).enrich(request).worker_input)
    story, learning = base.learning_story.generate_learning_story(
        data, director(subject, no_direction=extras.get("no_direction", False))
    )
    result = base.language_audio_app._parse_story_output(
        json.dumps(story, ensure_ascii=False), data
    )
    stored: dict = {}

    class Repository:
        def complete_story_revision(self, **arguments):
            stored.update(arguments)
            return object()

    base.story_output.complete_generated_story(
        Repository(), principal=object(),
        reservation=base.ParentStoryRevisionReservation(
            run_id="r", story_revision_id="s", revision_no=1, understanding_revision=1,
            context_revision=1, source_asset_sha256="a" * 64, worker_input=data,
            request_sha256="b" * 64, receipt_id=None,
        ),
        raw_story={**result, "_learning": learning}, provider_call_id="c", model_id="m",
        model_revision="1",
    )
    path = PAINTED / f"{drawing}.png"
    original = base.DRAWING, base.SUBJECT, base.AGE
    base.DRAWING, base.SUBJECT, base.AGE = path, subject, age  # source_of reads these
    try:
        source = base.source_of(result, stored["learning"])
    finally:
        base.DRAWING, base.SUBJECT, base.AGE = original
    painter = extras.get("painter") or base.Painter()
    preparation = base.LayersScenePreparation(
        pictures=base.load_reviewed(base.PICTURES),
        studio=base.PictureStudio(
            painter, extras.get("checker") or Accepts(), extras.get("cutter"),
        ),
    )
    renderer = base.LayersSceneRenderer(encode=extras.get("encode") or base.encode, processes=6)
    voice = extras.get("voice") or base.Tone()
    pipeline = VideoPipeline(
        timeline_generator=None, preparation=preparation, renderer=renderer, narration=voice,
        assembler=base.FfmpegAssembler(executable=base.FFMPEG, label_font=base.FONT),
        validator=base.TechnicalVideoValidator(probe=base.ffprobe_in_docker),
    )
    started = time.perf_counter()
    try:
        done = pipeline.run(source)
    finally:
        renderer.close()
    seconds = round(time.perf_counter() - started, 1)
    video = OUT / f"{drawing}.mp4"
    video.write_bytes(done.video)
    length = round(done.plan.total_frames / 24, 2)
    base.contact_sheet(video, length, OUT / f"{drawing}.png", count=4)
    return {
        "drawing": drawing, "age": age, "goes_wrong": wrong, "scenes": len(done.plan.scenes),
        "video_seconds": length, "run_seconds": seconds, "technical_ok": done.report.technical_ok,
        "backgrounds": sorted(set(done.backgrounds.values())),
        "props_cut": sorted({
            key[2] for key, future in preparation._studio._kept.items()
            if key[1] == "prop" and future.result() is not None
        }),
    }


def main(argv: list[str]) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows, failed = [], []
    logging.getLogger().addHandler(PoolLost())
    for drawing, subject, age, wrong, expected, extras in CASES:
        if argv and drawing not in argv:
            continue
        HITS.clear()
        try:
            row = one(drawing, subject, age, wrong, extras)
        except Exception as error:  # noqa: BLE001 - every case is reported
            row = {"drawing": drawing, "goes_wrong": wrong, "error": f"{type(error).__name__}: {error}"}
        problems = []
        if "error" in row:
            problems.append(row["error"])
        else:
            if not row["technical_ok"]:
                problems.append("technical check failed")
            if expected not in row["backgrounds"]:
                problems.append(f"backgrounds {row['backgrounds']}, expected {expected}")
            if row["props_cut"] != PROPS[drawing]:
                problems.append(f"props cut {row['props_cut']}, expected {PROPS[drawing]}")
            used = BROKEN.get(drawing)
            row["failure_used"] = HITS[used] if used else None
            if used and not HITS[used]:
                problems.append(f"the failure was never reached: {used}")
        row["problems"] = problems
        failed += [f"{drawing}: {problem}" for problem in problems]
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    report = {"videos": len(rows), "passed": sum(not r["problems"] for r in rows), "cases": rows}
    (OUT / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(f"passed {report['passed']} of {report['videos']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
