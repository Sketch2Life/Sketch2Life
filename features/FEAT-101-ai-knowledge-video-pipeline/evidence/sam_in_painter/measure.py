"""FEAT-101: measure the cut inside the painter and try cancelling a cutter call. Spends GPU credit:
run only when approved (``plan/SAM_IN_PAINTER.md``, "The GPU measurement").

    backend/.venv/Scripts/python.exe <this file, from the repository root>
    ... --offline <folder>   the same steps with stand-ins, no GPU
    ... --part painter       only the L40S part
    ... --part cancel        only the L4 part (needs the painter's pictures from a run before)

The painter's containers are stopped as soon as its requests are answered, and at the latest after
``PAINTER_MINUTES`` of running. All picture words are made up; nothing comes from a child.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "backend" / "src"))

from sketch2life.application.video_pipeline.ports import PictureRequest  # noqa: E402
from sketch2life.infrastructure.story_video.modal_picture_painter import (  # noqa: E402
    APP_NAME as PAINTER_APP,
)
from sketch2life.infrastructure.story_video.modal_picture_painter import (  # noqa: E402
    FUNCTION_NAME as PAINTER_FUNCTION,
)
from sketch2life.infrastructure.story_video.modal_picture_painter import (  # noqa: E402
    ModalPicturePainter,
)
from sketch2life.infrastructure.story_video.modal_prop_cutter import (  # noqa: E402
    PaintedCutter,
)

CUTTER_APP = "sketch2life-srs23-part-segment-dev"
CUTTER_FUNCTION = "cut-drawing-parts"
PAINTER_MINUTES = 10.5  # running containers; the approval's ceiling is 12
QUEUE_MINUTES = 20.0  # a wait for a GPU is not billed, but not waited out for ever

FIRST = (
    [
        ("A sunny garden with round bushes.", "day"),
        ("A cosy room with a lamp and a window.", "day"),
        ("A quiet pond with tall grass.", "evening"),
        ("A meadow under a big open sky.", "day"),
        ("Soft hills under a starry sky.", "night"),
    ],
    ["red flower", "wooden fence", "honey jar", "yellow watering can", "green leaf", "bee hive"],
)
SECOND = (
    [
        ("A sandy beach with gentle waves.", "day"),
        ("A forest path with wide tree trunks.", "evening"),
        ("A snowy field with a small pine wood.", "day"),
    ],
    ["blue umbrella", "round stone", "tall tree", "paper kite", "red apple", "brown basket"],
)


def say(*words: Any) -> None:
    print(f"[{time.strftime('%H:%M:%S')}]", *words, flush=True)


def requests(asked: tuple, seed: int) -> list[PictureRequest]:
    backgrounds, props = asked
    listed = [("background", text, light) for text, light in backgrounds]
    listed += [("prop", text, "day") for text in props]
    return [
        PictureRequest(kind=kind, text=text, light=light, seed=seed + n)
        for n, (kind, text, light) in enumerate(listed)
    ]


def modal_cli(*words: str) -> str:
    done = subprocess.run(
        [sys.executable, "-m", "modal", *words], capture_output=True, timeout=90, check=True,
        env={**os.environ, "PYTHONUTF8": "1"},
    )
    return done.stdout.decode("utf-8", "replace")


class Dev:
    """The two deployed apps."""

    def __init__(self) -> None:
        listed = json.loads(modal_cli("app", "list", "--env", "dev", "--json"))
        self.ids = {item["description"]: item["app_id"] for item in listed}

    def function(self, app: str, name: str) -> Any:
        import modal

        return modal.Function.from_name(app, name, environment_name="dev")

    def containers(self, app: str) -> list[str]:
        listed = json.loads(
            modal_cli("container", "list", "--env", "dev", "--app-id", self.ids[app], "--json")
            or "[]"
        )
        return [
            str(value) for item in listed for value in item.values() if str(value).startswith("ta-")
        ]

    def stop(self, app: str) -> int:
        found = self.containers(app)
        for container in found:
            modal_cli("container", "stop", container, "--yes")
        return len(found)

    def logs(self, app: str, since: str) -> str:
        return modal_cli("app", "logs", self.ids[app], "--env", "dev", "--since", since,
                         "--tail", "2000", "--timestamps")

    def pause(self, seconds: float) -> None:
        time.sleep(seconds)


def cancel_quietly(call: Any) -> None:
    try:
        call.cancel()
    except Exception as failed:  # noqa: BLE001 - said, so the run is looked at by hand
        say("could not cancel a call:", type(failed).__name__)


class Recorded:
    """A deployed function that keeps each answer, so ``measured`` is not lost."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.answers: list[Any] = []
        self._open: list[Any] = []  # asked and not answered

    def spawn(self, payload: Any) -> Any:
        call, held = self._inner.spawn(payload), self
        held._open.append(call)

        class Call:
            def get(self, timeout: float | None = None) -> Any:
                answer = call.get(timeout=timeout)
                held.answers.append(answer)
                if call in held._open:
                    held._open.remove(call)
                return answer

            def cancel(self) -> None:
                call.cancel()

        return Call()

    def cancel_open(self) -> int:
        """A call left behind would start a container later and cost money."""

        for call in self._open:
            cancel_quietly(call)
        return len(self._open)


class NotAsked:
    """Stands where the separate cutter stands: records what it would have been asked."""

    def __init__(self) -> None:
        self.asked: list[str] = []

    def cut_things(self, items):
        self.asked.extend(name for _png, name in items)
        return [None] * len(items)


def waited(call: Any, seconds: float, platform: Any) -> Any:
    deadline = time.monotonic() + seconds
    while True:
        try:
            return call.get(timeout=0)
        except TimeoutError:
            if time.monotonic() >= deadline:
                raise
            platform.pause(3.0)


class Watch(threading.Thread):
    """Clocks the painter's containers and stops them at the limit."""

    def __init__(self, platform: Any, limit: float, every: float) -> None:
        super().__init__(daemon=True)
        self.platform, self.limit, self.every = platform, limit, every
        self.first: float | None = None
        self.over = threading.Event()
        self.finished = threading.Event()
        self.began = time.monotonic()

    def minutes(self) -> float:
        return 0.0 if self.first is None else (time.monotonic() - self.first) / 60

    def run(self) -> None:
        while not self.finished.wait(self.every):
            try:
                if self.first is None and self.platform.containers(PAINTER_APP):
                    self.first = time.monotonic()
                    say("a painter container is running")
                waiting = self.first is None and time.monotonic() - self.began > QUEUE_MINUTES * 60
                if self.minutes() >= self.limit or waiting:
                    self.over.set()
                    say("LIMIT: stopping the painter", round(self.minutes(), 1), "min")
                    self.platform.stop(PAINTER_APP)
                    return
            except Exception as failed:  # noqa: BLE001 - looked at again in a moment
                say("watch could not look:", type(failed).__name__)


def paint_part(platform: Any, out: Path, report: dict, keep, every: float) -> None:
    function = Recorded(platform.function(PAINTER_APP, PAINTER_FUNCTION))
    watch = Watch(platform, PAINTER_MINUTES, every)

    def pause(seconds: float) -> None:
        if watch.over.is_set():
            raise RuntimeError("MEASURE_LIMIT")
        platform.pause(seconds)

    painter = ModalPicturePainter(function=function, sleep=pause)
    watch.start()
    began = time.monotonic()
    pending = None
    try:
        say("warming the painter")
        pending = function.spawn({"warmup": True})
        while True:
            try:
                pending.get(timeout=0)
                break
            except TimeoutError:
                pause(3.0)
        report["warm_up_seconds"] = round(time.monotonic() - began, 1)
        keep()
        say("warm after", report["warm_up_seconds"], "s")
        plans = [("first", FIRST, 910_100), ("again", FIRST, 910_100), ("second", SECOND, 920_100)]
        for label, asked, seed in plans:
            wanted = requests(asked, seed)
            started = time.monotonic()
            pictures = painter.paint(wanted)
            answer = function.answers[-1]
            fallback = NotAsked()
            props = [(png, item) for png, item in zip(pictures, wanted, strict=True)
                     if item.kind == "prop"]
            masks = PaintedCutter(painter, fallback).cut_things(
                [(png, item.text) for png, item in props]
            )
            report[label] = {
                "pictures": len(wanted),
                "seconds_asked_to_answered": round(time.monotonic() - started, 1),
                "kept": answer.get("kept"),
                "measured": answer.get("measured"),
                "props": len(props),
                "masks_used": sum(mask is not None for mask in masks),
                "asked_of_separate_cutter": fallback.asked,
            }
            keep()
            say(label, report[label])
            for (png, item), mask in zip(props, masks, strict=True):
                name = item.text.replace(" ", "_")
                (out / f"{label}_{name}.png").write_bytes(png)
                if mask is not None:
                    mask.save(out / f"{label}_{name}.painter_mask.png")
            for png, item in zip(pictures, wanted, strict=True):
                if item.kind == "background" and label != "again":
                    (out / f"{label}_background_{item.seed}.png").write_bytes(png)
    except Exception as failed:  # noqa: BLE001 - recorded, and the containers are stopped
        report["painter_failed"] = f"{type(failed).__name__}: {str(failed)[:120]}"
        say("painter part failed:", report["painter_failed"])
    finally:
        watch.finished.set()
        report["painter_calls_cancelled"] = function.cancel_open()
        stopped = 0
        for _ in range(2):
            stopped += platform.stop(PAINTER_APP)
            platform.pause(15)
        report["painter_containers_stopped"] = stopped
        report["painter_minutes_by_clock"] = round(watch.minutes(), 1)
        report["painter_limit_reached"] = watch.over.is_set()
        keep()
        say("painter stopped after", report["painter_minutes_by_clock"], "min by the clock")


def _same(a: Path, b: Image.Image) -> float:
    """Intersection over union of two masks."""

    with Image.open(a) as opened:
        first = np.asarray(opened.convert("L")) > 127
    second = np.asarray(b.convert("L")) > 127
    union = np.logical_or(first, second).sum()
    return round(float(np.logical_and(first, second).sum() / union), 3) if union else 1.0


def cancel_part(platform: Any, out: Path, report: dict, keep) -> None:
    function = platform.function(CUTTER_APP, CUTTER_FUNCTION)
    props = [(out / f"first_{n.replace(' ', '_')}.png", n) for n in FIRST[1]]
    payload = {"things": [{"png": p.read_bytes(), "name": n} for p, n in props if p.is_file()]}
    if not payload["things"]:
        raise SystemExit("no painted props: run the painter part first")
    one = {"things": payload["things"][:1]}
    result: dict[str, Any] = {}
    report["cancel"] = result
    began = time.monotonic()
    first = None
    try:
        say("cut call A, then call B cancelled while A is queued or running")
        first = function.spawn(payload)
        platform.pause(2)
        second = function.spawn(one)
        platform.pause(2)
        second.cancel()
        answer = waited(first, 15 * 60, platform)
        result["a_seconds"] = round(time.monotonic() - began, 1)
        result["a_load_seconds"] = answer.get("load_seconds")
        result["a_cut_seconds"] = answer.get("cut_seconds")
        result["a_peak_gb"] = answer.get("peak_gb")
        same = {}
        for (path, name), thing in zip(props, answer["things"], strict=True):
            mine = path.with_suffix(".painter_mask.png")
            if thing["png"] is not None and mine.is_file():
                with Image.open(io.BytesIO(thing["png"])) as other:
                    same[name] = _same(mine, other)
        result["same_mask_as_painter"] = same
        keep()
        platform.pause(20)
        result["b_after_cancel"] = _outcome(second)
        keep()
        say("A answered", result["a_seconds"], "s; B:", result["b_after_cancel"])
    finally:
        if first is not None and "a_seconds" not in result:
            cancel_quietly(first)
        result["stopped_after_a"] = platform.stop(CUTTER_APP)
    for _ in range(12):
        if not platform.containers(CUTTER_APP):
            break
        platform.pause(10)
    result["containers_before_c"] = len(platform.containers(CUTTER_APP))
    try:
        say("call C with no cutter container, cancelled while queued")
        third = function.spawn(one)
        platform.pause(3)
        third.cancel()
        seen = []
        started = time.monotonic()
        while time.monotonic() - started < 150:
            seen.append((round(time.monotonic() - started), len(platform.containers(CUTTER_APP))))
            platform.pause(15)
        result["containers_seen_after_c"] = seen
        result["c_after_cancel"] = _outcome(third)
        say("C:", result["c_after_cancel"], seen)
    finally:
        result["stopped_at_end"] = platform.stop(CUTTER_APP)
        result["l4_wall_seconds"] = round(time.monotonic() - began, 1)
        keep()


def _outcome(call: Any) -> str:
    try:
        call.get(timeout=0)
    except TimeoutError:
        return "still waiting"
    except Exception as failed:  # noqa: BLE001 - the kind of error is the answer here
        return f"error {type(failed).__name__}"
    return "answered"


def worker_events(text: str) -> list[str]:
    """Only the allow-listed worker events and the two events of this feature."""

    kept = []
    for line in text.splitlines():
        start = line.find("{")
        if start < 0:
            continue
        try:
            record = json.loads(line[start:])
        except ValueError:
            continue
        if isinstance(record, dict) and (
            record.get("schema_version") == "sketch2life.modal.worker-event.v1"
            or str(record.get("event", "")).startswith(("video_picture", "picture_c"))
        ):
            kept.append(line[:start] + json.dumps(record, sort_keys=True))
    return kept


def sheet(out: Path) -> None:
    """Each painted prop beside what its mask keeps."""

    rows = sorted(out.glob("*.painter_mask.png"))
    if not rows:
        return
    side, columns = 240, 4
    pages = Image.new(
        "RGB", (side * 2 * columns, side * -(-len(rows) // columns)), (90, 90, 110)
    )
    draw = ImageDraw.Draw(pages)
    for n, mask_path in enumerate(rows):
        picture_path = out / mask_path.name.replace(".painter_mask.png", ".png")
        with Image.open(picture_path) as opened:
            picture = opened.convert("RGB")
        with Image.open(mask_path) as opened:
            mask = opened.convert("L")
        cut_out = Image.new("RGB", picture.size, (90, 90, 110))
        cut_out.paste(picture, (0, 0), mask)
        x, y = (n % columns) * side * 2, (n // columns) * side
        pages.paste(picture.resize((side, side)), (x, y))
        pages.paste(cut_out.resize((side, side)), (x + side, y))
        draw.text((x + 4, y + 4), picture_path.stem, fill=(0, 0, 0))
    pages.save(out / "sheet.png")


# ------------------------------------------------------------------ stand-ins for the dry run
class _Done:
    def __init__(self, answer: Any) -> None:
        self._answer, self.cancelled = answer, False

    def get(self, timeout: float | None = None) -> Any:
        if self.cancelled:
            raise RuntimeError("cancelled")
        return self._answer

    def cancel(self) -> None:
        self.cancelled = True


class _Function:
    def __init__(self, answer) -> None:
        self._answer = answer

    def spawn(self, payload: Any) -> _Done:
        return _Done(self._answer(payload))


def _png(mode: str, size: tuple[int, int], colour: Any) -> bytes:
    held = io.BytesIO()
    Image.new(mode, size, colour).save(held, "PNG")
    return held.getvalue()


def _painted(payload: dict) -> dict:
    if payload == {"warmup": True}:
        return {"warmed": True}
    pictures, cuts = [], []
    for item in payload["pictures"]:
        size = (1280, 768) if item["kind"] == "background" else (768, 768)
        pictures.append(_png("RGB", size, (item["seed"] % 255, 120, 90)))
        cuts.append(None if item["kind"] == "background" else {"png": _png("1", size, 1)})
    return {"pictures": pictures, "cuts": cuts, "kept": 0, "measured": {"stand_in": True}}


def _cut(payload: dict) -> dict:
    return {
        "things": [{"png": _png("1", (768, 768), 1)} for _ in payload["things"]],
        "load_seconds": 0.0, "cut_seconds": 0.0, "peak_gb": 0.0,
    }


class Offline:
    def __init__(self) -> None:
        self.clock = 0.0

    def function(self, app: str, _name: str) -> _Function:
        return _Function(_painted if app == PAINTER_APP else _cut)

    def containers(self, _app: str) -> list[str]:
        return []

    def stop(self, _app: str) -> int:
        return 0

    def logs(self, _app: str, _since: str) -> str:
        return '2026 {"event": "video_pictures_ready", "masks": 6}\nnoise {not json'

    def pause(self, seconds: float) -> None:
        time.sleep(min(seconds, 0.001))
        self.clock += seconds


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path, help="dry run with stand-ins into this folder")
    parser.add_argument("--part", choices=("all", "painter", "cancel"), default="all")
    options = parser.parse_args(argv)
    offline = options.offline is not None
    out = options.offline or HERE
    out.mkdir(parents=True, exist_ok=True)
    report_path = out / "report.json"
    report: dict[str, Any] = (
        json.loads(report_path.read_text(encoding="utf-8"))
        if options.part == "cancel" and report_path.is_file() else {"offline": offline}
    )

    def keep() -> None:
        report_path.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")

    if offline:
        platform: Any = Offline()
        # A cut takes no time here, so the long watch of call C is skipped by a quicker clock.
        real = time.monotonic
        time.monotonic = lambda: real() + platform.clock  # type: ignore[assignment]
    else:
        platform = Dev()
    if options.part != "cancel":
        paint_part(platform, out, report, keep, every=0.001 if offline else 15.0)
        sheet(out)
    if options.part != "painter" and "painter_failed" not in report:
        cancel_part(platform, out, report, keep)
    for app, label in ((PAINTER_APP, "painter"), (CUTTER_APP, "cutter")):
        try:
            events = worker_events(platform.logs(app, "45m"))
        except Exception as failed:  # noqa: BLE001 - they can be read again later
            say("no logs for", label, type(failed).__name__)
            continue
        (out / f"{label}_events.log").write_text("\n".join(events) + "\n", encoding="utf-8")
    keep()
    say("done")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
