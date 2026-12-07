"""FEAT-101: the fixes after the first whole video, looked at offline (no GPU, no model).

    backend/.venv/Scripts/python.exe features/FEAT-101-ai-knowledge-video-pipeline/evidence/fixes_check.py

1. ``replay``: the video pipeline run again on the story of the first whole video with the pictures
   the painter returned then (``whole_video/``), the writer's new prop rule applied to its scenes,
   and a tone in place of the voice. The scene that was never painted stays unpainted.
2. ``sweep``: twelve test drawings, every movement and view, on a plain painted picture: whether a
   label changes place, covers what it names, or the subject leaves the frame.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import whole_video_run as run  # noqa: E402  (puts backend and worker code on the path)
import video_director  # noqa: E402
from PIL import Image  # noqa: E402

from sketch2life.application.video_pipeline.ports import VideoPipelineError  # noqa: E402
from sketch2life.domain.layer_scene import Event, LayerScene  # noqa: E402
from sketch2life.domain.layer_stage import ACTIONS, VIEWS, Stage  # noqa: E402
from sketch2life.infrastructure.story_video.layers.art import (  # noqa: E402
    cut_subject,
    paper_mask,
)
from sketch2life.infrastructure.story_video.layers.painted import ScenePictures  # noqa: E402
from sketch2life.infrastructure.story_video.layers.renderer import LayerRenderer  # noqa: E402
from sketch2life.infrastructure.story_video.layers.setting import setting_for  # noqa: E402

base = run.base
FIRST = HERE / "whole_video"
OUT = FIRST / "after_fixes"


class Painted:
    """Returns what the painter returned in the first video, by kind and seed."""

    def paint_ahead(self, requests) -> None:
        pass

    def paint(self, requests):
        found = [FIRST / "pictures" / f"{item.kind}_{item.seed}.png" for item in requests]
        if not all(path.is_file() for path in found):
            raise VideoPipelineError("VIDEO_PICTURE_PAINT_FAILED")
        return [path.read_bytes() for path in found]


class Accepts:
    def check_picture(self, picture: bytes, kind: str, asked: str):
        return ()


def replay() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    held = json.loads((FIRST / "story_raw.json").read_text(encoding="utf-8"))
    story, learning = run.written(lambda _input: held, run.SUBJECTS["bee"], OUT / "story_raw.json")
    (OUT / "story_raw.json").unlink()
    props = []
    for entry in learning["scenes"]:
        direction = entry["direction"]
        before = [item["name_en"] for item in direction["props"]]
        direction["props"] = video_director._props(
            {"props": direction["props"], "stage": entry.get("stage")}, set(),
            direction["background_en"],
        )
        props.append({"before": before, "after": [i["name_en"] for i in direction["props"]]})
    base.AGE = run.AGE
    source = base.source_of(story, learning)
    preparation = base.LayersScenePreparation(
        pictures=base.load_reviewed(base.PICTURES),
        things=run.load_reviewed_things(run.PAINTED_THINGS),
        studio=run.PictureStudio(Painted(), Accepts()),
    )
    renderer = base.LayersSceneRenderer(encode=base.encode, processes=6)
    pipeline = base.VideoPipeline(
        timeline_generator=None, preparation=preparation, renderer=renderer,
        narration=base.Tone(),
        assembler=base.FfmpegAssembler(executable=base.FFMPEG, label_font=base.FONT),
        validator=base.TechnicalVideoValidator(probe=base.ffprobe_in_docker),
    )
    try:
        result = pipeline.run(source)
    finally:
        renderer.close()
    video = OUT / "bee.mp4"
    video.write_bytes(result.video)
    seconds = round(result.plan.total_frames / 24, 2)
    base.contact_sheet(video, seconds, OUT / "frames.png")
    return {
        "video_seconds": seconds, "technical_ok": result.report.technical_ok,
        "backgrounds": {str(k): v for k, v in result.backgrounds.items()}, "props": props,
    }


def sweep() -> dict:
    size = (640, 360)
    painted = ScenePictures(Image.new("RGB", (1280, 768), (150, 190, 140)))
    score = {
        "scenes": 0, "label_moved_once": 0, "label_moved_more": 0,
        "label_frames": 0, "label_frames_over_subject": 0, "subject_outside_scenes": 0,
    }
    drawings = sorted(base.DRAWING.parent.glob("*.png"))
    for path in drawings:
        with Image.open(path) as opened:
            drawing = opened.convert("RGB")
        art = cut_subject(drawing, paper_mask(drawing))
        for action in ACTIONS:
            for view in VIEWS:
                renderer = LayerRenderer(art, size=size, fps=12)
                setting = setting_for(
                    Stage("garden", view=view, action=action), 1, size, key="sweep",
                    painted=painted,
                )
                scene = LayerScene(
                    duration_ms=4_000, motion="float", effect="sparkles",
                    events=(Event("name", 0, 4_000, path.stem),),
                )
                list(renderer.frames(scene, setting))
                report = renderer.report
                score["scenes"] += 1
                spots = report.label_spots
                moves = sum(a != b for a, b in zip(spots, spots[1:]))
                score["label_moved_once"] += moves == 1
                score["label_moved_more"] += moves > 1
                score["label_frames"] += len(report.label_spots)
                score["label_frames_over_subject"] += report.label_over_subject
                score["subject_outside_scenes"] += report.outside_frame > 0
    return {"drawings": len(drawings), **score}


def main() -> int:
    report = {"replay": replay(), "sweep": sweep()}
    (OUT / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
