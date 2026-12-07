"""FEAT-099 Rev 9 F5: the four painted animals going across a meadow, for the owner to judge.

    python features/FEAT-099-video-motion-and-guide-level/evidence/rev9_animals.py

Each goes through the product's preparation and renderer with the saved reading and the saved part
masks of the second batch (no model is called). The report says which cut was used and whether the
legs move; ``rev9-animals.mp4`` shows one 5 s scene per animal.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import imageio_ffmpeg
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "backend" / "src"))
sys.path.insert(0, str(HERE))

from saved_parts import SavedCut  # noqa: E402
from sketch2life.application.video_pipeline.ports import SceneRenderJob  # noqa: E402
from sketch2life.application.video_pipeline.video_plan import ScenePlan  # noqa: E402
from sketch2life.domain.layer_stage import SceneWords  # noqa: E402
from sketch2life.infrastructure.story_video.layers.art import paper_mask  # noqa: E402
from sketch2life.infrastructure.story_video.layers.encoder import encode_mp4  # noqa: E402
from sketch2life.infrastructure.story_video.layers.engine import (  # noqa: E402
    LayersScenePreparation,
    LayersSceneRenderer,
)
from sketch2life.infrastructure.story_video.modal_part_cutter import ModalPartCutter  # noqa: E402
from sketch2life.infrastructure.story_video.modal_part_reading import PartReading  # noqa: E402

BENCH = HERE / "parts_bench"
OUT = HERE / "rev9_animals"
ANIMALS = (("dog", "con chó"), ("horse", "con ngựa"), ("rabbit", "con thỏ"), ("cat", "con mèo"))
FRAMES = 120  # 5 s


class SavedReading:
    def __init__(self, subject: str) -> None:
        readings = json.loads((BENCH / "readings.json").read_text(encoding="utf-8"))
        self._kept = readings[f"painted-{subject}"]

    def read(self, crop_png: bytes) -> PartReading:
        parts = tuple((concept, tuple(box)) for concept, box in self._kept["parts"])
        return PartReading(self._kept["family"], self._kept["facing"], parts)


def prepared(subject: str, label: str):
    path = BENCH / "painted" / f"{subject}.png"
    data = path.read_bytes()
    with Image.open(path) as opened:
        picture = opened.convert("RGB")
    left, top, right, bottom = paper_mask(picture).getbbox()
    box = (
        math.floor(20 * left / picture.width), math.floor(20 * top / picture.height),
        math.ceil(20 * right / picture.width), math.ceil(20 * bottom / picture.height),
    )
    preparation = LayersScenePreparation(
        reader=SavedReading(subject), cutter=ModalPartCutter("chain", function=SavedCut(subject))
    )
    return preparation.assets(
        data, hashlib.sha256(data).hexdigest(), {"main": box}, {"main": label}, "main"
    )[0]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    frames: list[Image.Image] = []
    report = []

    def keep(shown, *, size, fps) -> bytes:
        frames.extend(frame.resize((640, 360), Image.Resampling.LANCZOS) for frame in shown)
        return b""

    for subject, label in ANIMALS:
        assets = prepared(subject, label)
        renderer = LayersSceneRenderer(encode=keep)
        scene = ScenePlan(
            index=1, scene_id=subject, start_frame=0, target_frames=FRAMES, model_frames=FRAMES + 1,
            hold_frames=0, seed=1, title=subject, visual_prompt="", background_prompt="",
            subjects=("main",), interactions=(), ladders=(), lines=(),
        )
        words = (SceneWords(1, f"{label.capitalize()} chạy trên đồng cỏ."),)
        renderer.render(SceneRenderJob(
            scene=scene, keyframe_png=b"", scene_count=2, age_months=84, layers=assets,
            words=words,
        ))
        seen = renderer.last_report
        report.append({
            "animal": subject, "legs_found": len(assets.parts.get("chân", ())),
            "legs_move": seen.rig == "ok", "rig": seen.rig, "motion": assets.motion,
            "walked_px": round(seen.walked_px), "outside_frame": seen.outside_frame,
        })
        print(report[-1], flush=True)
    video = encode_mp4(
        iter(frames), size=(640, 360), fps=24, executable=imageio_ffmpeg.get_ffmpeg_exe(),
        timeout=600,
    )
    (OUT / "rev9-animals.mp4").write_bytes(video)
    (OUT / "report.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
