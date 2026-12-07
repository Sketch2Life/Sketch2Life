"""FEAT-099 P3: which synthetic drawings move their parts with exact masks, and how that looks.

Every recipe subject with moving parts is drawn in three styles and given the true masks, so this
measures cutting, filling and bending, not how well a model finds parts. CPU only.

    python features/FEAT-099-video-motion-and-guide-level/evidence/bend_demo.py [subject ...]
"""

from __future__ import annotations

import collections
import json
import sys
import time
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "backend" / "src"))

from sketch2life.benchmark.part_masks.scoring_set import (
    STYLES,
    draw_subject,
    load_recipe,
    scored_subjects,
)
from sketch2life.domain.layer_rig import plan_walk
from sketch2life.infrastructure.story_video.layers.art import cut_subject, paper_mask
from sketch2life.infrastructure.story_video.layers.bend import build_bending_rig
from sketch2life.infrastructure.story_video.layers.encoder import encode_mp4
from sketch2life.infrastructure.story_video.layers.parts import cropped

OUT = HERE / "bend"
FPS, SECONDS, CELL = 24, 4, (320, 220)
FONT = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 16)


def rig_for(subject: str, family: str, style: str):
    drawing = draw_subject(load_recipe(subject), style)
    mask = paper_mask(drawing.image)
    art = cut_subject(drawing.image, mask)
    scale = min(420 / art.image.width, 300 / art.image.height)
    shown = art.image.resize(
        (round(art.image.width * scale), round(art.image.height * scale)), Image.Resampling.LANCZOS
    )
    started = time.perf_counter()
    rig, status = build_bending_rig(shown, family, cropped(drawing.parts, mask.getbbox()),
                                    art.paper)
    return rig, status, time.perf_counter() - started


def posed(rig, walk, seconds: float) -> tuple[Image.Image, float]:
    """The frame of one instant and how far the subject has come."""

    if rig.family == "legs":
        if walk is None:
            return rig.walking(None, 0.0), 0.0
        gone = walk.body(seconds)
        return rig.walking(walk, seconds), -gone if rig.facing == "left" else gone
    if rig.family == "wheels":
        gone = 40 * seconds
        return rig.rolling(gone), min(gone, 60)
    return rig.waving(seconds, 1.0), 0.0


def cell(rig, walk, seconds: float) -> Image.Image:
    frame, gone = posed(rig, walk, seconds)
    page = Image.new("RGBA", (rig.size[0] + 2 * rig.pad + 140, rig.size[1] + 2 * rig.pad),
                     (247, 244, 236, 255))
    page.alpha_composite(frame, (70 + round(gone), 0))
    page = page.convert("RGB")
    page.thumbnail(CELL)
    placed = Image.new("RGB", CELL, (247, 244, 236))
    placed.paste(page, ((CELL[0] - page.width) // 2, (CELL[1] - page.height) // 2))
    return placed


def main(names: list[str]) -> None:
    OUT.mkdir(exist_ok=True)
    report, shown = [], []
    for subject, family in scored_subjects():
        if names and subject not in names:
            continue
        for style in STYLES:
            rig, status, seconds = rig_for(subject, family, style)
            report.append({"subject": subject, "family": family, "style": style, "status": status,
                           "build_seconds": round(seconds, 2)})
            print(subject, style, status, round(seconds, 2), flush=True)
            if rig is not None and style == "filled":
                walk = None
                if family == "legs":
                    walk = plan_walk(distance=80, duration=SECONDS, legs=len(
                        [p for p in rig.pieces if p.kind == "leg"]), leg_length=rig.leg_length)
                shown.append((subject, rig, walk))
    statuses = collections.Counter(entry["status"] for entry in report)
    summary = {"drawings": len(report), "moving": statuses["ok"],
               "share": round(statuses["ok"] / len(report), 3), "statuses": dict(statuses),
               "by_style": {style: sum(e["status"] == "ok" for e in report if e["style"] == style)
                            for style in STYLES}}
    (OUT / "report.json").write_text(
        json.dumps({"summary": summary, "drawings": report}, indent=1) + "\n", encoding="utf-8"
    )
    print(summary)
    if not shown:
        return
    moments = (0.0, 1.35, 1.65, 2.2, 3.1)
    sheet = Image.new("RGB", (CELL[0] * len(moments) + 100, (CELL[1] + 4) * len(shown)),
                      (90, 90, 90))
    for row, (subject, rig, walk) in enumerate(shown):
        top = row * (CELL[1] + 4)
        sheet.paste((255, 255, 255), (0, top, 100, top + CELL[1]))
        ImageDraw.Draw(sheet).text((6, top + 100), subject, font=FONT, fill="black")
        for column, moment in enumerate(moments):
            sheet.paste(cell(rig, walk, moment), (100 + CELL[0] * column, top))
    sheet.save(OUT / "contact_sheet.png")
    columns = 4
    rows = (len(shown) + columns - 1) // columns

    def frames():
        for index in range(FPS * SECONDS):
            page = Image.new("RGB", (CELL[0] * columns, CELL[1] * rows), (247, 244, 236))
            for number, (_subject, rig, walk) in enumerate(shown):
                page.paste(cell(rig, walk, index / FPS),
                           (CELL[0] * (number % columns), CELL[1] * (number // columns)))
            yield page

    started = time.perf_counter()
    video = encode_mp4(frames(), size=(CELL[0] * columns, CELL[1] * rows), fps=FPS,
                       executable=imageio_ffmpeg.get_ffmpeg_exe(), timeout=900)
    (OUT / "moving.mp4").write_bytes(video)
    print(f"{len(shown)} drawings moving, {SECONDS} s each, rendered in "
          f"{time.perf_counter() - started:.1f} s")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
