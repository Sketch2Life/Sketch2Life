"""FEAT-101: where the time goes in drawing, encoding and assembling a layers video.

    backend/.venv/Scripts/python.exe features/FEAT-101-ai-knowledge-video-pipeline/evidence/offline_speed.py OUT_DIR

Offline on this machine: the FEAT-099 bee drawing, its kept reading, saved part masks and kept
narration; no model, GPU or network call. Videos go to OUT_DIR, figures to offline_speed.json.
"""

from __future__ import annotations

import cProfile
import json
import os
import pstats
import re
import runpy
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EARLIER = ROOT / "features" / "FEAT-099-video-motion-and-guide-level" / "evidence"
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(EARLIER))

# Name, extra libx264 options.
ENCODERS = (
    ("medium_crf18_today", ["-preset", "medium", "-crf", "18"]),
    ("faster_crf19", ["-preset", "faster", "-crf", "19"]),
    ("veryfast_crf19", ["-preset", "veryfast", "-crf", "19"]),
    ("veryfast_crf21_animation", ["-preset", "veryfast", "-crf", "21", "-tune", "animation"]),
    ("ultrafast_crf21", ["-preset", "ultrafast", "-crf", "21"]),
)


def video() -> dict:
    """The names of the FEAT-099 video script, which brings the whole pipeline."""

    return runpy.run_path(str(EARLIER / "full_video.py"), run_name="speed")


def preparation_of(module: dict):
    from saved_parts import SavedCut
    from sketch2life.infrastructure.story_video.modal_part_cutter import ModalPartCutter

    return module["LayersScenePreparation"](
        reader=module["KeptReader"](module["OUT"] / "reading-bee.json", None),
        cutter=ModalPartCutter("chain", threshold=0.3, function=SavedCut("bee")),
        pictures=module["draft_pictures"](),
    )


class KeptVoice:
    def __init__(self, module: dict) -> None:
        self._voice = module["Voice"].__new__(module["Voice"])
        self._voice._folder = module["OUT"] / "voice"
        self._voice._live = None

    def synthesize(self, spoken: str) -> bytes:
        return self._voice.synthesize(spoken)


def lossless(frames: bytes, size: tuple[int, int], ffmpeg: str, target: Path) -> None:
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
         f"{size[0]}x{size[1]}", "-r", "24", "-i", "-", "-c:v", "libx264", "-preset", "ultrafast",
         "-qp", "0", "-pix_fmt", "yuv420p", str(target)],
        input=frames, check=True,
    )


def encoder_table(frames: bytes, size: tuple[int, int], ffmpeg: str, work: Path) -> list[dict]:
    reference = work / "reference.mp4"
    lossless(frames, size, ffmpeg, reference)
    rows = []
    for name, options in ENCODERS:
        target = work / f"{name}.mp4"
        command = [
            ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
            f"{size[0]}x{size[1]}", "-r", "24", "-i", "-", "-c:v", "libx264", *options,
            "-pix_fmt", "yuv420p", str(target),
        ]
        times = []
        for _run in range(3):
            started = time.perf_counter()
            subprocess.run(command, input=frames, check=True)
            times.append(time.perf_counter() - started)
        compared = subprocess.run(
            [ffmpeg, "-i", str(target), "-i", str(reference), "-lavfi", "ssim", "-f", "null", "-"],
            capture_output=True, text=True, check=True,
        )
        rows.append({
            "encoder": name, "seconds": round(sorted(times)[1], 2),
            "kilobytes": round(target.stat().st_size / 1024),
            "ssim": float(re.findall(r"All:([0-9.]+)", compared.stderr)[-1]),
        })
    return rows


_WARM: dict = {}


def warm(prep_job) -> None:
    """Load the pipeline and prepare the drawing once in this process, outside the timing."""

    module = video()
    _WARM.update(module=module, prepared=preparation_of(module).prepare(prep_job))


def ready(_number: int) -> None:
    time.sleep(3)


def renderer_of(module: dict, encode=None):
    return module["LayersSceneRenderer"](
        encode=encode or (lambda frames, *, size, fps: module["encode_mp4"](
            frames, size=size, fps=fps, executable=module["FFMPEG"], timeout=900
        ))
    )


def one_scene(job) -> float:
    started = time.perf_counter()
    renderer_of(_WARM["module"]).render(replace(job, layers=_WARM["prepared"].layers))
    return time.perf_counter() - started


def hot_spots(job, prep_job) -> list[dict]:
    """The functions that take the most time of their own while one scene is drawn."""

    warm(prep_job)

    def drain(frames, **_options):
        for _frame in frames:
            pass
        return b""

    profile = cProfile.Profile()
    profile.enable()
    renderer_of(_WARM["module"], drain).render(replace(job, layers=_WARM["prepared"].layers))
    profile.disable()
    stats = pstats.Stats(profile).stats
    total = sum(own for _cc, _nc, own, _cum, _callers in stats.values())
    top = sorted(stats.items(), key=lambda item: -item[1][2])[:8]
    return [
        {
            "function": f"{Path(file).name}:{name}", "calls": calls,
            "own_seconds": round(own, 2), "share": round(own / total, 2),
        }
        for (file, _line, name), (_cc, calls, own, _cum, _callers) in top
    ]


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    module = video()
    ffmpeg = module["FFMPEG"]
    source = module["source_of"]("bee")
    scenes: list[dict] = []
    jobs: list = []
    prep_jobs: list = []
    kept_frames: dict = {}

    def encode(frames, *, size, fps):
        started = time.perf_counter()
        raw = b"".join(frame.tobytes() for frame in frames)
        drawn = time.perf_counter() - started
        if not kept_frames:
            kept_frames.update(raw=raw, size=size)

        class Ready:
            def __init__(self, data: bytes) -> None:
                self.data = data

            def tobytes(self) -> bytes:
                return self.data

        started = time.perf_counter()
        clip = module["encode_mp4"](
            [Ready(raw)], size=size, fps=fps, executable=ffmpeg, timeout=900
        )
        scenes.append({
            "frames": len(raw) // (size[0] * size[1] * 3), "draw_seconds": round(drawn, 2),
            "encode_seconds": round(time.perf_counter() - started, 2),
        })
        return clip

    class Renderer(module["LayersSceneRenderer"]):
        def render(self, job):
            jobs.append(replace(job, layers=None))
            return super().render(job)

    base = preparation_of(module)
    preparing: list[float] = []

    class Preparation:
        def prepare(self, job):
            if not prep_jobs:
                prep_jobs.append(job)
            started = time.perf_counter()
            result = base.prepare(job)
            preparing.append(round(time.perf_counter() - started, 2))
            return result

    commands: list[dict] = []

    def runner(command):
        from sketch2life.infrastructure.story_video.ffmpeg_assembler import subprocess_runner

        started = time.perf_counter()
        subprocess_runner(command)
        kind = "mux" if "-filter_complex" in command else (
            "concat" if "concat" in command else "encode_scene_again"
        )
        commands.append({"step": kind, "seconds": round(time.perf_counter() - started, 2)})

    class Unchecked:
        def validate(self, _video, _plan):
            from sketch2life.application.video_pipeline.ports import ValidationReport

            return ValidationReport()

    pipeline = module["VideoPipeline"](
        timeline_generator=None, preparation=Preparation(), renderer=Renderer(encode=encode),
        narration=KeptVoice(module),
        assembler=module["FfmpegAssembler"](
            executable=ffmpeg, runner=runner, label_font=module["FONT"]
        ),
        validator=Unchecked(),
    )
    started = time.perf_counter()
    result = pipeline.run(source)
    total = time.perf_counter() - started
    (out / "bee.mp4").write_bytes(result.video)

    parallel = []
    for workers in (1, 3, 6):
        with ProcessPoolExecutor(
            max_workers=workers, initializer=warm, initargs=(prep_jobs[0],)
        ) as pool:
            list(pool.map(ready, range(workers)))
            started = time.perf_counter()
            each = list(pool.map(one_scene, jobs))
            wall = time.perf_counter() - started
        parallel.append({
            "processes": workers, "render_wall_seconds": round(wall, 1),
            "slowest_scene_seconds": round(max(each), 1),
        })
        print(parallel[-1], flush=True)
    slowest = max(range(len(jobs)), key=lambda index: scenes[index]["draw_seconds"])
    spots = hot_spots(jobs[slowest], prep_jobs[0])

    with tempfile.TemporaryDirectory() as folder:
        table = encoder_table(kept_frames["raw"], kept_frames["size"], ffmpeg, Path(folder))

    figures = {
        "machine_logical_cpus": os.cpu_count(),
        "video_seconds": round(result.plan.total_frames / 24, 2),
        "pipeline_seconds_without_models": round(total, 1),
        "first_preparation_seconds_with_saved_part_lookup": preparing[0],
        "scenes": scenes,
        "assembly": commands,
        "scenes_in_warm_processes": parallel,
        "slowest_scene_hot_spots": spots,
        "encoders_on_first_scene": table,
    }
    text = json.dumps(figures, indent=1) + "\n"
    (HERE / "offline_speed.json").write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(Path(sys.argv[1]).resolve())
