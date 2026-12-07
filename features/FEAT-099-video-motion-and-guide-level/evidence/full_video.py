"""FEAT-099: one complete video with the ``layers`` engine, outside the app.

    python features/FEAT-099-video-motion-and-guide-level/evidence/full_video.py read   # the vision model (L40S)
    ... full_video.py make --route sam3_text                       # cutting (L4), narration (CPU), assembly here
    ... full_video.py make --route sam3_text --pictures drawn      # with the places drawn by code

The real pipeline runs: timeline from a learning script, part reading and cutting, the layers renderer, the narration
voice, ffmpeg assembly, captions and the technical check. What stands in for the app: a drawing painted by FLUX (no
child's drawing), a learning script written by hand below, and, for viewing only, background pictures that are still
drafts. The part reading is kept in ``reading-<subject>.json``, so ``make`` does not ask the vision model again.
The technical check runs ``ffprobe`` from the local ``sketch2life-video-worker`` image.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import io
import json
import logging
import math
import re
import subprocess
import sys
import time
from pathlib import Path

import imageio_ffmpeg
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "backend" / "src"))

from sketch2life.application.video_pipeline.orchestrator import VideoPipeline  # noqa: E402
from sketch2life.application.video_pipeline.ports import VideoSource  # noqa: E402
from sketch2life.application.video_pipeline.timeline_planner import PlannerSubject  # noqa: E402
from sketch2life.infrastructure.story_video.ffmpeg_assembler import (  # noqa: E402
    FfmpegAssembler,
)
from sketch2life.infrastructure.story_video.layers.art import paper_mask  # noqa: E402
from sketch2life.infrastructure.story_video.layers.backdrop import Picture, load_reviewed  # noqa: E402
from sketch2life.infrastructure.story_video.layers.encoder import encode_mp4  # noqa: E402
from sketch2life.infrastructure.story_video.layers.engine import (  # noqa: E402
    PICTURES,
    LayersScenePreparation,
    LayersSceneRenderer,
)
from sketch2life.infrastructure.story_video.modal_narration import ModalNarrationSynthesizer  # noqa: E402
from sketch2life.infrastructure.story_video.modal_part_cutter import ModalPartCutter  # noqa: E402
from sketch2life.infrastructure.story_video.modal_part_reading import (  # noqa: E402
    ModalPartReading,
    PartReading,
)
from sketch2life.infrastructure.story_video.technical_validator import TechnicalVideoValidator  # noqa: E402

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FONT = "C:/Windows/Fonts/arialbd.ttf"
DRAFTS = HERE.parent / "assets" / "generated" / "backgrounds"
OUT = HERE / "full_video"
AGE_MONTHS = 84


def scene(index: int, title: str, narration: str, *, fact: str | None = None, part: str | None = None) -> dict:
    return {
        "scene_index": index, "title": title, "narration": narration, "fact_id": fact, "part": part,
        "action_en": "The drawn bee flies in the garden.", "setting_en": "A sunny garden with flowers.",
    }


# Written by hand for the bee that was painted: it shows two wings and six legs.
STORIES = {
    "bee": {
        "label": "con ong",
        "learning": {
            "title": "Bạn ong chăm chỉ",
            "facts": [
                {"id": "f1", "kind": "WHAT_IT_IS", "part": None, "text": "Ong là một loài côn trùng.",
                 "key_terms": ["côn trùng"]},
                {"id": "f2", "kind": "PART", "part": "cánh", "text": "Bạn ong có hai cánh.",
                 "key_terms": ["hai cánh"]},
                {"id": "f3", "kind": "PART", "part": "chân", "text": "Ong có sáu cái chân.",
                 "key_terms": ["sáu", "chân"]},
                {"id": "f4", "kind": "USE", "part": None, "text": "Ong giúp hoa kết trái.",
                 "key_terms": ["hoa", "kết trái"]},
            ],
            "scenes": [
                scene(1, "Bạn ong", "Đây là bạn ong trong bức tranh của con. Ong là một loài côn trùng nhỏ bé.",
                      fact="f1"),
                scene(2, "Đôi cánh", "Nhìn kìa, bạn ong có hai cánh mỏng. Cánh vỗ thật nhanh để đưa bạn lên cao.",
                      fact="f2", part="cánh"),
                scene(3, "Sáu chân", "Ong có sáu cái chân nhỏ xinh. Chân giúp bạn đậu thật chắc trên bông hoa.",
                      fact="f3", part="chân"),
                scene(4, "Đi tìm mật", "Bạn ong đi hết bông hoa này đến bông hoa khác. Bạn tìm mật ngọt mang về tổ."),
                scene(5, "Giúp hoa", "Ong giúp hoa kết trái. Nhờ vậy cây trong vườn cho chúng mình nhiều quả ngon.",
                      fact="f4"),
                scene(6, "Tạm biệt", "Bạn ong của con thật chăm chỉ. Chiều xuống, bạn bay về tổ để nghỉ ngơi."),
            ],
        },
    },
}


def drawing_of(subject: str) -> bytes:
    return (HERE / "parts_bench" / "painted" / f"{subject}.png").read_bytes()


def source_of(subject: str) -> VideoSource:
    story = STORIES[subject]
    drawing = drawing_of(subject)
    with Image.open(io.BytesIO(drawing)) as opened:
        picture = opened.convert("RGB")
    left, top, right, bottom = paper_mask(picture).getbbox()
    box = (
        math.floor(20 * left / picture.width), math.floor(20 * top / picture.height),
        math.ceil(20 * right / picture.width), math.ceil(20 * bottom / picture.height),
    )
    text = json.dumps(story["learning"], ensure_ascii=False, sort_keys=True)
    return VideoSource(
        run_id=f"feat099-{subject}", story_sha256=hashlib.sha256(text.encode()).hexdigest(),
        story={"title": story["learning"]["title"]}, topic="Động vật", age_months=AGE_MONTHS,
        subjects=(PlannerSubject("main", story["label"], "main"),),
        activity={"title": "Quan sát", "objective": "Quan sát con vật trong tranh"},
        drawing_png=drawing, drawing_sha256=hashlib.sha256(drawing).hexdigest(), subject_boxes={"main": box},
        learning=story["learning"],
    )


class KeptReader:
    """The vision model's reading of this crop, asked once and kept in a file."""

    def __init__(self, path: Path, live: ModalPartReading | None) -> None:
        self._path, self._live = path, live

    def read(self, crop_png: bytes) -> PartReading:
        sha = hashlib.sha256(crop_png).hexdigest()
        if self._path.is_file():
            kept = json.loads(self._path.read_text(encoding="utf-8"))
            if kept["crop_sha256"] == sha:
                parts = tuple((concept, tuple(box)) for concept, box in kept["parts"])
                return PartReading(kept["family"], kept["facing"], parts)
        if self._live is None:
            raise SystemExit(f"no kept reading for this crop: run `read` first ({self._path.name})")
        found = self._live.read(crop_png)
        self._path.write_text(
            json.dumps({"crop_sha256": sha, **dataclasses.asdict(found)}, indent=1) + "\n", encoding="utf-8"
        )
        return found


class ReadingOnly(Exception):
    pass


class StopAfterReading:
    def cut(self, *_args):
        raise ReadingOnly


def read(subject: str) -> None:
    source = source_of(subject)
    preparation = LayersScenePreparation(
        reader=KeptReader(OUT / f"reading-{subject}.json", ModalPartReading()), cutter=StopAfterReading()
    )
    started = time.perf_counter()
    try:
        preparation.assets(source.drawing_png, source.drawing_sha256, source.subject_boxes,
                           {"main": STORIES[subject]["label"]}, "main")
    except ReadingOnly:
        pass
    print(f"read in {time.perf_counter() - started:.0f} s")
    print((OUT / f"reading-{subject}.json").read_text(encoding="utf-8"))


def draft_pictures() -> dict[str, list[Picture]]:
    """Every draft by place, for a viewing video only: the product uses approved pictures alone."""

    entries = json.loads((DRAFTS / "manifest.json").read_text(encoding="utf-8"))["pictures"]
    found: dict[str, list[Picture]] = {}
    for entry in sorted(entries, key=lambda item: item["id"]):
        found.setdefault(entry["place"], []).append(
            Picture(entry["id"], entry["place"], DRAFTS / entry["file"], entry["ground_y"])
        )
    return found


class Voice:
    """The live narration, kept on disk by sentence so a second video does not ask for it again."""

    def __init__(self, folder: Path) -> None:
        self._folder, self._live = folder, ModalNarrationSynthesizer()

    def synthesize(self, spoken: str) -> bytes:
        path = self._folder / f"{hashlib.sha256(spoken.encode()).hexdigest()[:16]}.wav"
        if path.is_file():
            return path.read_bytes()
        wav = self._live.synthesize(spoken)
        self._folder.mkdir(parents=True, exist_ok=True)
        path.write_bytes(wav)
        return wav


class Recorded(LayersScenePreparation):
    place = ""
    parts: tuple = ()

    def prepare(self, job):
        prepared = super().prepare(job)
        assets = prepared.layers
        self.place = assets.place
        self.parts = tuple(sorted(part.concept for part in assets.masks))
        return prepared


class Rendered(LayersSceneRenderer):
    def __init__(self) -> None:
        super().__init__(
            encode=lambda frames, *, size, fps: encode_mp4(
                frames, size=size, fps=fps, executable=FFMPEG, timeout=900
            )
        )
        self.scenes: list[dict] = []

    def render(self, job):
        started = time.perf_counter()
        clip = super().render(job)
        seen = dataclasses.asdict(self.last_report)
        seen["texts"] = sorted(seen["texts"])
        del seen["subject_boxes"]  # one per frame
        self.scenes.append({
            "scene": job.scene.index, "seconds_to_render": round(time.perf_counter() - started, 1),
            "frames": clip.frames, "beats": [[b.kind, b.part, b.start_ms, b.end_ms] for b in job.beats],
            "report": seen,
        })
        print("scene", job.scene.index, self.scenes[-1]["seconds_to_render"], "s", flush=True)
        return clip


def ffprobe_in_docker(path: Path) -> dict:
    done = subprocess.run(
        ["docker", "run", "--rm", "--network", "none", "-v", f"{path.parent}:/v:ro", "--entrypoint", "ffprobe",
         "sketch2life-video-worker:latest", "-v", "error", "-print_format", "json", "-show_format",
         "-show_streams", f"/v/{path.name}"],
        check=True, capture_output=True, timeout=120,
    )
    return json.loads(done.stdout)


def make(subject: str, route: str, threshold: float, pictures: str, name: str) -> None:
    source = source_of(subject)
    preparation = Recorded(
        reader=KeptReader(OUT / f"reading-{subject}.json", None),
        cutter=ModalPartCutter(route, threshold=threshold),
        pictures=draft_pictures() if pictures == "drafts" else load_reviewed(PICTURES),
    )
    renderer = Rendered()
    pipeline = VideoPipeline(
        timeline_generator=None,  # a learning script is planned without a model
        preparation=preparation,
        renderer=renderer,
        narration=Voice(OUT / "voice"),
        assembler=FfmpegAssembler(executable=FFMPEG, label_font=FONT),
        validator=TechnicalVideoValidator(probe=ffprobe_in_docker),
    )
    started = time.perf_counter()
    result = pipeline.run(source, progress=lambda stage, number, count: print(stage, number, count, flush=True))
    taken = time.perf_counter() - started
    (OUT / f"{name}.mp4").write_bytes(result.video)
    (OUT / f"{name}.vtt").write_text(result.captions_vtt, encoding="utf-8")
    report = {
        "subject": subject, "route": route, "threshold": threshold, "pictures": pictures,
        "age_months": AGE_MONTHS, "place": preparation.place, "parts_cut": list(preparation.parts),
        "seconds_total": round(taken, 1), "video_seconds": round(result.plan.total_frames / 24, 2),
        "technical_ok": result.report.technical_ok, "findings": list(result.report.finding_codes),
        "scenes": renderer.scenes,
    }
    (OUT / f"{name}.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "scenes"}, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=("read", "make"))
    parser.add_argument("--subject", default="bee", choices=sorted(STORIES))
    parser.add_argument("--route", default="sam3_text")
    parser.add_argument("--threshold", type=float, default=0.3)
    parser.add_argument("--pictures", default="drafts", choices=("drafts", "drawn"))
    parser.add_argument("--name")
    options = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(name)s %(message)s")
    if options.step == "read":
        read(options.subject)
    else:
        make(options.subject, options.route, options.threshold, options.pictures,
             options.name or f"{options.subject}-{options.route}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
