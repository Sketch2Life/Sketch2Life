"""FEAT-099 S7: which synthetic drawings may move their parts, and how that looks (CPU only).

Every suggested subject that has a family of moving parts is cut and checked. ``parts/report.json`` says which pass and
why the others stay still; ``parts/contact_sheet.png`` shows four moments of each; ``parts/moving.mp4`` plays the ones
that pass, one after another. The drawings come from the app's drawing recipes, so part boxes are exact: this does not
measure how well parts would be found on a real drawing.

    python features/FEAT-099-video-motion-and-guide-level/evidence/parts_demo.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_demo  # noqa: E402  (also puts the backend sources on the path)

from sketch2life.domain.layer_profiles import RIG_FAMILIES, profile_for_subject  # noqa: E402
from sketch2life.domain.layer_scene import Event, LayerScene  # noqa: E402
from sketch2life.infrastructure.story_video.layers.art import cut_subject, paper_mask  # noqa: E402
from sketch2life.infrastructure.story_video.layers.encoder import encode_mp4  # noqa: E402
from sketch2life.infrastructure.story_video.layers.renderer import LayerRenderer  # noqa: E402

OUT = HERE / "parts"
FPS, SIZE, SCENE_MS = 24, (960, 540), 5_000
# What the moving event of each family says; the movement itself comes from the subject's profile.
WORDS = {"legs": ("chạy", "travel"), "wheels": ("lăn", "travel"), "swim": ("bơi", "float"), "wings": ("bay", "float")}


def shares_of(picture: Image.Image, parts) -> dict:
    left, top, right, bottom = paper_mask(picture).getbbox()
    width, height = right - left, bottom - top
    return {
        part: tuple(
            (max(0.0, (a - left) / width), max(0.0, (b - top) / height), min(1.0, (c - left) / width),
             min(1.0, (d - top) / height))
            for a, b, c, d in boxes
        )
        for part, boxes in parts.items()
    }


def main() -> None:
    OUT.mkdir(exist_ok=True)
    report, rows, passing = [], [], []
    for subject, family in sorted(RIG_FAMILIES.items(), key=lambda item: (item[1], item[0])):
        if not (engine_demo.RESOURCES / "drawing_recipes" / f"vi.{subject}.simple.json").is_file():
            continue
        picture, _name, parts = engine_demo.drawing_of(subject)
        art = cut_subject(picture, paper_mask(picture))
        renderer = LayerRenderer(art, family=family, parts=shares_of(picture, parts), size=SIZE, fps=FPS)
        status = renderer.report.rig
        entry = {"subject": subject, "family": family, "status": status}
        report.append(entry)
        print(entry, flush=True)
        if status != "ok":
            continue
        word, motion = WORDS[family]
        if family == "legs":
            motion = "travel"
        scene = LayerScene(SCENE_MS, profile_for_subject(subject)[0], profile_for_subject(subject)[1],
                           (Event("move", 300, SCENE_MS - 100, word, motion=motion),))
        passing.append((renderer, scene, subject))
    started = time.perf_counter()

    def frames():
        for renderer, scene, subject in passing:
            row = Image.new("RGB", (320 * 4 + 130, 180), "white")
            ImageDraw.Draw(row).text((8, 80), subject, font=engine_demo.FONT, fill="black")
            moments = [0, round(1.6 * FPS), round(2.45 * FPS), SCENE_MS * FPS // 1000 - 1]
            for index, frame in enumerate(renderer.frames(scene)):
                if index in moments:
                    row.paste(frame.resize((320, 180), Image.LANCZOS), (130 + 320 * moments.index(index), 0))
                yield frame
            entry = next(item for item in report if item["subject"] == subject)
            entry["walked_px"] = round(renderer.report.walked_px)
            entry["outside_frame"] = renderer.report.outside_frame
            rows.append(row)

    video = encode_mp4(frames(), size=SIZE, fps=FPS, executable=imageio_ffmpeg.get_ffmpeg_exe(), timeout=900)
    seconds = time.perf_counter() - started
    (OUT / "moving.mp4").write_bytes(video)
    sheet = Image.new("RGB", (rows[0].width, 184 * len(rows)), (90, 90, 90))
    for index, row in enumerate(rows):
        sheet.paste(row, (0, 184 * index))
    sheet.save(OUT / "contact_sheet.png")
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"pass {len(passing)} of {len(report)}; {len(passing) * SCENE_MS / 1000:.0f} s of video in {seconds:.1f} s")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
