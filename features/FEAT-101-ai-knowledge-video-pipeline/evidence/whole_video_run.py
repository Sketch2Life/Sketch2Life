"""FEAT-101: one whole video on the deployed workers. Spends GPU credit: run only when approved.

    backend/.venv/Scripts/python.exe features/FEAT-101-ai-knowledge-video-pipeline/evidence/whole_video_run.py
    ... --story <story_raw.json> use a story already written; the writer is only warmed up
    ... --used-minutes 3.5       L40S minutes of this approval already spent
    ... --offline <folder>       the same steps with stand-ins for every model, no GPU
    ... --subject butterfly      another test painting (default bee)
    ... --out <folder> --ceiling 19.3   where to write, and the L40S minute limit

As the app does, the painter and the voice are asked to start when the story is asked for. The
painter cuts the props it paints; the separate cutter is asked only for what it did not cut.

Order, chosen to keep GPU containers short: the story of a bee is written (Qwen), or a written one
is loaded while the writer loads again for the picture check; its pictures and voice are asked for;
the scenes are prepared (paint, check, cut); the GPU containers are stopped; the video is rendered
and checked on this computer. At the minute limit a watchdog stops the containers, no new GPU call
is made and the video keeps what is drawn on the CPU. All inputs are made up and the drawing is the
FEAT-099 test painting; no child's drawing or data.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "p0"))

import offline_e2e as base  # noqa: E402  (also puts backend and worker code on the path)
import p0a_trials as trials  # noqa: E402

from sketch2life.application.services import story_output  # noqa: E402
from sketch2life.application.ports.parent_story_runs import (  # noqa: E402
    ParentStoryRevisionReservation,
)
from sketch2life.application.services.story_knowledge import StoryKnowledge  # noqa: E402
from sketch2life.application.story_staging import split_story_staging  # noqa: E402
from sketch2life.application.video_pipeline import orchestrator  # noqa: E402
from sketch2life.application.video_pipeline.ports import VideoPipelineError  # noqa: E402
from sketch2life.infrastructure.story_video.layers.engine import PAINTED_THINGS  # noqa: E402
from sketch2life.infrastructure.story_video.layers.painted import PictureStudio  # noqa: E402
from sketch2life.infrastructure.story_video.layers.things import (  # noqa: E402
    load_reviewed_things,
)

OUT = HERE / "whole_video"
AGE = 60
# test painting -> (subject, what is seen, topic, age in months)
SUBJECTS = {
    "bee": ("con ong", ("đôi cánh", "sọc vàng"), "Côn trùng", AGE),
    "butterfly": ("con bướm", ("hai cái râu", "đôi cánh to"), "Côn trùng", AGE),
}
CEILING_MINUTES = 14.5  # L40S minutes; the approval is about 15 and a stop takes a moment
OUR_APPS = (
    "language-audio-dev", "flux-image-dev", "part-segment-dev",
    "ap-5TKsrzIxKnH3pNZUM4ptgE", "ap-rOQ80DUiVceQwvjIi7TXPO", "ap-GAoJ7emAqkKdH1IDZEAJEk",
)


def say(*words: Any) -> None:
    print(f"[{time.strftime('%H:%M:%S')}]", *words, flush=True)


def modal_cli(*words: str) -> str:
    done = subprocess.run(
        [sys.executable, "-m", "modal", *words], capture_output=True, timeout=90, check=True,
        env={**os.environ, "PYTHONUTF8": "1"},
    )
    return done.stdout.decode("utf-8", "replace")


def stop_containers() -> int:
    """Stop every container of the three apps this run calls; returns how many were stopped."""

    stopped = 0
    for item in json.loads(modal_cli("container", "list", "--env", "dev", "--json") or "[]"):
        values = [str(value) for value in item.values()]
        if not any(app in value for value in values for app in OUR_APPS):
            continue
        for value in values:
            if value.startswith("ta-"):
                modal_cli("container", "stop", value, "--yes")
                stopped += 1
    return stopped


class Meter:
    """L40S minutes by the clock: the writer and the painter, each from its first call."""

    def __init__(self, limit: float) -> None:
        self.limit = limit
        self.expired = False
        self.started: dict[str, float] = {}
        self.ended: float | None = None
        self.began = time.monotonic()

    def at(self) -> float:
        """Seconds since the run began."""

        return round(time.monotonic() - self.began, 1)

    def start(self, name: str) -> None:
        self.started.setdefault(name, time.monotonic())

    def pause(self, seconds: float) -> None:
        """The wait between two looks at a running call; it ends the call after the limit."""

        if self.expired:
            raise VideoPipelineError("VIDEO_TRIAL_LIMIT")
        time.sleep(seconds)

    def open(self) -> None:
        if self.expired:
            raise VideoPipelineError("VIDEO_TRIAL_LIMIT")

    def minutes(self) -> float:
        end = self.ended or time.monotonic()
        return sum(end - start for start in self.started.values()) / 60


def watch(meter: Meter, offline: bool) -> None:
    while meter.ended is None:
        if meter.minutes() >= meter.limit:
            meter.expired = True
            say("LIMIT REACHED: stopping containers", round(meter.minutes(), 1))
            if not offline:
                stop_containers()
            return
        time.sleep(5)


class Painter:
    def __init__(self, inner: Any, meter: Meter, log: list, out: Path) -> None:
        self._inner, self._meter, self._log, self._out = inner, meter, log, out

    def paint_ahead(self, requests) -> None:
        if self._meter.expired:
            return
        self._meter.start("painter")
        self._inner.paint_ahead(requests)

    def paint(self, requests):
        self._meter.open()
        self._meter.start("painter")
        started, at = time.monotonic(), self._meter.at()
        painted = self._inner.paint(requests)
        seconds = round(time.monotonic() - started, 1)
        # Scenes run side by side, so another entry may be the last one by now.
        self._log.append({"step": "paint", "pictures": len(requests), "at": at, "seconds": seconds})
        for request, png in zip(requests, painted, strict=True):
            (self._out / f"{request.kind}_{request.seed}.png").write_bytes(png)
        say("painted", len(requests), "in", seconds, "s")
        return painted


class Checker:
    def __init__(self, inner: Any, meter: Meter, log: list) -> None:
        self._inner, self._meter, self._log = inner, meter, log

    def check_picture(self, picture: bytes, kind: str, asked: str):
        self._meter.open()
        started = time.monotonic()
        entry = {"step": "check", "kind": kind, "asked": asked, "at": self._meter.at()}
        self._log.append(entry)
        try:
            problems = self._inner.check_picture(picture, kind, asked)
            entry["problems"] = list(problems)
            return problems
        except VideoPipelineError as error:
            entry["error"] = error.code
            raise
        finally:
            entry["seconds"] = round(time.monotonic() - started, 1)
            say("checked", kind, entry.get("problems", entry.get("error")), entry["seconds"], "s")


class Cutter:
    def __init__(self, inner: Any, meter: Meter, log: list, out: Path) -> None:
        self._inner, self._meter, self._log, self._out = inner, meter, log, out

    def cut_things(self, things):
        self._meter.open()
        started = time.monotonic()
        entry = {
            "step": "cut", "asked": [asked for _png, asked in things], "at": self._meter.at(),
        }
        self._log.append(entry)
        try:
            masks = self._inner.cut_things(things)
            entry["found"] = [mask is not None for mask in masks]
            for (_png, asked), mask in zip(things, masks, strict=True):
                if mask is not None:
                    name = "".join(c if c.isalnum() else "_" for c in asked)[:40]
                    mask.save(self._out / f"mask_{name}.png")
            return masks
        except VideoPipelineError as error:
            entry["error"] = error.code
            raise
        finally:
            entry["seconds"] = round(time.monotonic() - started, 1)
            say("cut", entry.get("found", entry.get("error")), entry["seconds"], "s")


class KeptVoice:
    """The voice asked for while the painter loads, as the app does during script review."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self._kept: dict[str, bytes] = {}

    def synthesize_many(self, texts):
        missing = [text for text in dict.fromkeys(texts) if text not in self._kept]
        if missing:
            many = getattr(self._inner, "synthesize_many", None)
            sounds = many(missing) if many else [self._inner.synthesize(t) for t in missing]
            self._kept.update(zip(missing, sounds, strict=True))
        return [self._kept[text] for text in texts]

    def synthesize(self, text: str) -> bytes:
        return self.synthesize_many([text])[0]


def written(generate, subject: tuple, keep_raw: Path) -> tuple[dict, dict]:
    """One story through the writer and the backend's own checks."""

    held = trials.SUBJECTS
    trials.SUBJECTS = (subject,)
    try:
        worker_input = trials.story_inputs()[0]
    finally:
        trials.SUBJECTS = held
    raw = generate(worker_input)
    keep_raw.write_text(json.dumps(raw, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # As the story route does: the staging that rides beside the story is taken off first.
    raw, _staging, _issue = split_story_staging(
        dict(raw), worker_input, scene_count=len(raw["scenes"])
    )
    stored: dict = {}

    class Repository:
        def complete_story_revision(self, **arguments):
            stored.update(arguments)
            return object()

        def fail_story_revision(self, **arguments):
            stored["failed"] = arguments["error_code"]

    reservation = ParentStoryRevisionReservation(
        run_id="whole", story_revision_id="rev-1", revision_no=1, understanding_revision=1,
        context_revision=1, source_asset_sha256="a" * 64, worker_input=worker_input,
        request_sha256="b" * 64, receipt_id=None,
    )
    story_output.complete_generated_story(
        Repository(), principal=object(), reservation=reservation, raw_story=raw,
        provider_call_id="trial", model_id="trial", model_revision="1",
        fact_sources=StoryKnowledge(None).enrich(worker_input).sources,
    )
    return stored["story"], stored["learning"]


def adult_text(story: dict, learning: dict) -> dict:
    scenes = learning.get("scenes") or []
    return {
        "title": story["title"],
        "scenes": [
            {
                "narration": scene["narration"],
                "direction": (scenes[n] if n < len(scenes) else {}).get("direction"),
            }
            for n, scene in enumerate(story["scenes"])
        ],
        "review": learning.get("review"),
    }


def ports(offline: bool, meter: Meter):
    if offline:
        def generate(worker_input):
            story, learning = base.learning_story.generate_learning_story(
                worker_input, base.director_model
            )
            parsed = base.language_audio_app._parse_story_output(
                json.dumps(story, ensure_ascii=False), worker_input
            )
            return {**parsed, "_learning": learning, "_staging": None, "_staging_issue": None}

        return generate, base.Painter(), base.Looking(), None, base.Tone()
    from sketch2life.infrastructure.ai.modal_function_client import ModalStoryFunctionClient
    from sketch2life.infrastructure.story_video.modal_narration import ModalNarrationSynthesizer
    from sketch2life.infrastructure.story_video.modal_picture_check import ModalPictureCheck
    from sketch2life.infrastructure.story_video.modal_picture_painter import ModalPicturePainter
    from sketch2life.infrastructure.story_video.modal_prop_cutter import (
        ModalPropCutter,
        PaintedCutter,
    )

    client = ModalStoryFunctionClient(timeout_seconds=600)
    painter = ModalPicturePainter(sleep=meter.pause)
    return (
        lambda worker_input: client.generate({"worker_input": worker_input})[0],
        painter, ModalPictureCheck(sleep=meter.pause),
        PaintedCutter(painter, ModalPropCutter(sleep=meter.pause)), ModalNarrationSynthesizer(),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path, help="dry run with stand-ins into this folder")
    parser.add_argument("--story", type=Path, help="a story_raw.json already written")
    parser.add_argument("--used-minutes", type=float, default=0.0)
    parser.add_argument("--subject", choices=sorted(SUBJECTS), default="bee")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--ceiling", type=float, default=CEILING_MINUTES)
    options = parser.parse_args(argv)
    offline = options.offline is not None
    out = options.offline or options.out or OUT
    subject = SUBJECTS[options.subject]
    base.SUBJECT = subject[0]
    base.DRAWING = base.DRAWING.with_name(f"{options.subject}.png")
    pictures = out / "pictures"
    pictures.mkdir(parents=True, exist_ok=True)
    logging.getLogger("sketch2life.infrastructure.story_video").setLevel(logging.INFO)
    studio_log = logging.FileHandler(out / "studio.log", mode="w", encoding="utf-8")
    logging.getLogger("sketch2life.infrastructure.story_video").addHandler(studio_log)

    report: dict[str, Any] = {
        "offline": offline, "used_minutes_before": options.used_minutes, "calls": [],
    }

    def keep(**fields: Any) -> None:
        report.update(fields)
        (out / "report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )

    meter = Meter(options.ceiling - options.used_minutes)
    generate, raw_painter, raw_checker, raw_cutter, raw_voice = ports(offline, meter)
    if options.story is not None:
        held = json.loads(options.story.read_text(encoding="utf-8"))
        generate = lambda _worker_input: held  # noqa: E731
    log = report["calls"]
    painter = Painter(raw_painter, meter, log, pictures)
    checker = Checker(raw_checker, meter, log)
    cutter = None if raw_cutter is None else Cutter(raw_cutter, meter, log, pictures)
    voice = KeptVoice(raw_voice)
    preparation = base.LayersScenePreparation(
        pictures=base.load_reviewed(base.PICTURES),
        things=load_reviewed_things(PAINTED_THINGS),
        studio=PictureStudio(painter, checker, cutter),
    )
    renderer = base.LayersSceneRenderer(encode=base.encode, processes=6)
    began = time.monotonic()
    threading.Thread(target=watch, args=(meter, offline), daemon=True).start()
    voice_pool = ThreadPoolExecutor(max_workers=1)
    try:
        meter.start("writer")
        if options.story is not None and not offline:
            from sketch2life.infrastructure.ai.modal_qwen_warm_up import QwenWarmUp

            keep(writer_warm_up=QwenWarmUp().request())
        elif not offline:
            from sketch2life.infrastructure.story_video.modal_media_warm_up import (
                StoryMediaWarmUp,
            )

            meter.start("painter")
            StoryMediaWarmUp().request()
        say("loading the video story" if options.story else "writing the video story")
        started = time.monotonic()
        story, learning = written(generate, subject, out / "story_raw.json")
        keep(script_seconds=round(time.monotonic() - started, 1),
             story=adult_text(story, learning))
        say("story ready in", report["script_seconds"], "s")

        base.AGE = AGE
        source = base.source_of(story, learning)
        main_id = next(item.entity_id for item in source.subjects if item.role == "main")
        timeline = orchestrator.timeline_from_learning(source)
        plan, labels, staged = orchestrator._lay_out(source, timeline, main_id)
        jobs = [
            orchestrator._prep_job(scene, source, labels, main_id, staged)
            for scene in plan.scenes
        ]
        asked_at = time.monotonic()

        def speak() -> float:
            voice.synthesize_many(orchestrator._spoken_clauses(plan))
            return round(time.monotonic() - asked_at, 1)

        spoken = voice_pool.submit(speak)
        for job in jobs:
            preparation.prepare_ahead(job)
        say("pictures and voice asked for")

        started = time.monotonic()
        with ThreadPoolExecutor(max_workers=preparation.parallel) as pool:
            prepared = list(pool.map(preparation.prepare, jobs))
        keep(prepare_seconds=round(time.monotonic() - started, 1),
             scenes_painted=[item.background for item in prepared])
        say("scenes prepared in", report["prepare_seconds"], "s")

        report["voice_seconds"] = spoken.result(timeout=600)
    finally:
        if not offline:
            for _ in range(2):
                say("stopped containers:", stop_containers())
                time.sleep(20)
        meter.ended = time.monotonic()
        keep(gpu_minutes_by_clock=round(meter.minutes(), 1), limit_reached=meter.expired)

    pipeline = base.VideoPipeline(
        timeline_generator=None, preparation=preparation, renderer=renderer, narration=voice,
        assembler=base.FfmpegAssembler(executable=base.FFMPEG, label_font=base.FONT),
        validator=base.TechnicalVideoValidator(probe=base.ffprobe_in_docker),
    )
    started = time.monotonic()
    try:
        result = pipeline.run(source, progress=lambda stage, scene, count: say(stage, scene))
    finally:
        renderer.close()
    video = out / f"{options.subject}.mp4"
    video.write_bytes(result.video)
    (out / f"{options.subject}.vtt").write_text(result.captions_vtt, encoding="utf-8")
    keep(
        render_seconds=round(time.monotonic() - started, 1),
        whole_seconds=round(time.monotonic() - began, 1),
        video_seconds=round(result.plan.total_frames / 24, 2),
        technical_ok=result.report.technical_ok, findings=list(result.report.finding_codes),
        backgrounds={str(k): v for k, v in result.backgrounds.items()},
    )
    base.contact_sheet(video, report["video_seconds"], out / "frames.png")
    say("done", report["video_seconds"], "s video, technical_ok", report["technical_ok"])
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
