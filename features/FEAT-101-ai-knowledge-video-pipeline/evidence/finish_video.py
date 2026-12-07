"""FEAT-101: finish a video of a GPU sitting from what the sitting made. No GPU container is used.

    backend/.venv/Scripts/python.exe features/FEAT-101-ai-knowledge-video-pipeline/evidence/finish_video.py second_video butterfly

Reads ``story_raw.json``, ``pictures/`` and ``sitting_report.json`` of that folder. Only a picture
the vision check accepted in the sitting is used; any other is treated as not painted, so its scene
keeps the CPU drawing. Props are cut by their paper, as when the cutter does not answer. The voice
is the deployed CPU narration; planning, rendering, assembly and the technical check run here.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import whole_video_run as run  # noqa: E402  (puts backend and worker code on the path)

from sketch2life.application.video_pipeline.ports import VideoPipelineError  # noqa: E402

base = run.base


class Saved:
    """The pictures of the sitting that passed its check."""

    def __init__(self, folder: Path, accepted: set[tuple[str, str]]) -> None:
        self._folder, self._accepted = folder, accepted
        self.used: list[str] = []

    def paint_ahead(self, requests) -> None:
        pass

    def paint(self, requests):
        found = [self._folder / f"{item.kind}_{item.seed}.png" for item in requests]
        if not all(
            (item.kind, item.text) in self._accepted and path.is_file()
            for item, path in zip(requests, found, strict=True)
        ):
            raise VideoPipelineError("VIDEO_PICTURE_PAINT_FAILED")
        self.used += [path.name for path in found]
        return [path.read_bytes() for path in found]


class Accepted:
    def check_picture(self, picture: bytes, kind: str, asked: str):
        return ()


def main(folder_name: str, subject_name: str) -> int:
    out = HERE / folder_name
    sitting = json.loads((out / "sitting_report.json").read_text(encoding="utf-8"))
    accepted = {
        (call["kind"], call["asked"])
        for call in sitting["calls"]
        if call["step"] == "check" and call.get("problems") == []
    }
    held = json.loads((out / "story_raw.json").read_text(encoding="utf-8"))
    subject = run.SUBJECTS[subject_name]
    base.SUBJECT, base.AGE = subject[0], run.AGE
    base.DRAWING = base.DRAWING.with_name(f"{subject_name}.png")
    story, learning = run.written(lambda _input: held, subject, out / "story_raw.json")
    source = base.source_of(story, learning)

    from sketch2life.infrastructure.story_video.modal_narration import ModalNarrationSynthesizer

    saved = Saved(out / "pictures", accepted)
    preparation = base.LayersScenePreparation(
        pictures=base.load_reviewed(base.PICTURES),
        things=run.load_reviewed_things(run.PAINTED_THINGS),
        studio=run.PictureStudio(saved, Accepted()),
    )
    renderer = base.LayersSceneRenderer(encode=base.encode, processes=6)
    pipeline = base.VideoPipeline(
        timeline_generator=None, preparation=preparation, renderer=renderer,
        narration=run.KeptVoice(ModalNarrationSynthesizer()),
        assembler=base.FfmpegAssembler(executable=base.FFMPEG, label_font=base.FONT),
        validator=base.TechnicalVideoValidator(probe=base.ffprobe_in_docker),
    )
    started = time.monotonic()
    try:
        result = pipeline.run(source, progress=lambda stage, scene, count: run.say(stage, scene))
    finally:
        renderer.close()
    video = out / f"{subject_name}.mp4"
    video.write_bytes(result.video)
    (out / f"{subject_name}.vtt").write_text(result.captions_vtt, encoding="utf-8")
    report = {
        "seconds_here": round(time.monotonic() - started, 1),
        "video_seconds": round(result.plan.total_frames / 24, 2),
        "technical_ok": result.report.technical_ok,
        "findings": list(result.report.finding_codes),
        "backgrounds": {str(k): v for k, v in result.backgrounds.items()},
        "pictures_used": sorted(set(saved.used)),
    }
    (out / "finish_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    base.contact_sheet(video, report["video_seconds"], out / "frames.png")
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(*sys.argv[1:3]))
