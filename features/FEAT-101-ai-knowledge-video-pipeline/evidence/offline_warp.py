"""FEAT-101: what a coarser warp cell saves on the slowest scene, and how much the picture changes.

    backend/.venv/Scripts/python.exe features/FEAT-101-ai-knowledge-video-pipeline/evidence/offline_warp.py OUT_DIR

Offline, the same saved inputs as offline_speed.py. Only this process changes the cell size; no
product file is edited. Figures go to offline_warp.json, sample frames to OUT_DIR.
"""

from __future__ import annotations

import json
import runpy
import sys
import time
from dataclasses import replace
from pathlib import Path

from PIL import ImageChops

HERE = Path(__file__).resolve().parent
SPEED = runpy.run_path(str(HERE / "offline_speed.py"), run_name="speed")
CELLS = (8, 16, 24)  # pixels; 8 is today's value
SCENE = 3  # the slowest scene of offline_speed.json, counted from 0


def main(out: Path) -> None:
    from sketch2life.infrastructure.story_video.layers import bend

    out.mkdir(parents=True, exist_ok=True)
    module = SPEED["video"]()
    source = module["source_of"]("bee")
    preparation = SPEED["preparation_of"](module)
    jobs: list = []
    prepared: dict = {}

    class Stop(Exception):
        pass

    class Preparation:
        def prepare(self, job):
            if "item" not in prepared:
                prepared["item"] = preparation.prepare(job)
            return prepared["item"]

    class Renderer(module["LayersSceneRenderer"]):
        def render(self, job):
            jobs.append(job)
            if len(jobs) > SCENE:
                raise Stop
            return super().render(job)

    kept: dict = {}

    def collect(frames, *, size, fps):
        kept["frames"] = [frame.copy() for frame in frames]
        return b""

    pipeline = module["VideoPipeline"](
        timeline_generator=None, preparation=Preparation(),
        renderer=Renderer(encode=lambda frames, *, size, fps: module["encode_mp4"](
            frames, size=size, fps=fps, executable=module["FFMPEG"], timeout=900
        )),
        narration=SPEED["KeptVoice"](module),
        assembler=module["FfmpegAssembler"](executable=module["FFMPEG"], label_font=module["FONT"]),
        validator=None,
    )
    try:
        pipeline.run(source)
    except Stop:
        pass
    job = replace(jobs[SCENE], layers=prepared["item"].layers)
    renderer = module["LayersSceneRenderer"](encode=collect)
    renderer.render(job)  # loads fonts and pictures before anything is timed

    rows: list[dict] = []
    today: list = []
    for cell in CELLS:
        bend._STEP = cell
        times = []
        for _run in range(3):
            started = time.perf_counter()
            renderer.render(job)
            times.append(time.perf_counter() - started)
        frames = kept["frames"]
        if cell == CELLS[0]:
            today = frames
        changed = []
        for one, other in zip(today, frames, strict=True):
            histogram = ImageChops.difference(one, other).convert("L").histogram()
            changed.append(sum(histogram[24:]) / (one.width * one.height))
        middle = len(frames) // 2
        frames[middle].save(out / f"cell-{cell}.png")
        rows.append({
            "cell_pixels": cell, "frames": len(frames),
            "draw_seconds": round(sorted(times)[1], 2),
            "worst_frame_share_of_pixels_changed": round(max(changed), 5),
        })
        print(rows[-1], flush=True)
    text = json.dumps({"scene_number": SCENE + 1, "cells": rows}, indent=1) + "\n"
    (HERE / "offline_warp.json").write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(Path(sys.argv[1]).resolve())
