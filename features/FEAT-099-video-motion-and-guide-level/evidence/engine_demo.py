"""FEAT-099 T1: whole videos from the ``layers`` engine on synthetic drawings, for the owner to watch. No GPU, no voice.

What is real: the planner, the renderer, its gates, the movement profiles, the facts of the knowledge cards (drafts, not
yet approved). What stands in for later work: the drawings are made from the app's drawing recipes, so the parts are
located from the recipe instead of a model or a tap (S7); the captions are drawn here instead of by the assembler; the
sentence times are estimated instead of measured from a voice.

Run from the repository root:

    backend/.venv/Scripts/python.exe features/FEAT-099-video-motion-and-guide-level/evidence/engine_demo.py [name ...]
"""

from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE / "engine"
sys.path.insert(0, str(HERE.parents[2] / "backend" / "src"))

from sketch2life.domain.drawing_recipe import parse_recipe  # noqa: E402
from sketch2life.domain.layer_profiles import profile_for_subject, rig_family_for_subject  # noqa: E402
from sketch2life.domain.layer_scene import INVITATION_TEXT, Beat, Subject, plan_scene  # noqa: E402
from sketch2life.infrastructure.story_video.layers.art import cut_subject, paper_mask  # noqa: E402
from sketch2life.infrastructure.story_video.layers.encoder import encode_mp4  # noqa: E402
from sketch2life.infrastructure.story_video.layers.renderer import LayerRenderer  # noqa: E402

RESOURCES = HERE.parents[2] / "backend" / "src" / "sketch2life" / "resources"
SIZE, FPS, SCENE_MS = (960, 540), 24, 7_000
FONT = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 24)
COLOURS = [(150, 85, 40), (210, 60, 50), (45, 110, 190), (60, 140, 70), (230, 130, 20), (120, 70, 160)]
# The cards name parts a little differently from the drawing steps.
PART_NAMES = {
    "chân trước": "chân", "chân sau": "chân", "cánh trên": "cánh", "cánh dưới": "cánh", "bánh sau": "bánh xe",
    "bánh trước": "bánh xe", "nhị hoa": "nhụy", "yên": "yên xe",
}
FLOWER_NAMES = {"cánh trên": "cánh hoa", "cánh dưới": "cánh hoa"}
# name -> (age in months, facts as (kind, part, sentence)); ``None`` takes the facts of the knowledge card.
OWN_FACTS = {
    "house": [
        ("WHAT_IT_IS", None, "Đây là ngôi nhà con vẽ."),
        ("PART", "cửa sổ", "Ngôi nhà có hai cửa sổ."),
        ("PART", "mái", "Mái nhà ở trên cùng."),
        ("PART", "cửa", "Cửa ra vào ở phía dưới."),
    ],
    "rocket": [
        ("WHAT_IT_IS", None, "Đây là tên lửa con vẽ."),
        ("PART", "cánh", "Tên lửa có hai cánh."),
        ("PART", "cửa sổ", "Cửa sổ tròn ở giữa thân."),
        ("PART", "lửa", "Ngọn lửa ở dưới cùng."),
    ],
}
DEMOS = {
    "cat": 90, "dog": 90, "chicken": 48, "elephant": 90, "deer": 114, "butterfly": 48, "fish": 90, "turtle": 66,
    "car": 90, "flower": 48, "house": 66, "rocket": 48,
}
EXTRA_FACTS = {"chicken": ("PART", "chân", "Gà đi trên hai chân.")}
# Parts drawn as separate pieces of one kind. Later a part finder or the adult's taps say this (S7).
COUNTABLE = frozenset({"chân", "tai", "cánh", "cánh hoa", "cửa sổ", "bánh xe"})


def drawing_of(subject: str) -> tuple[Image.Image, str, dict[str, list[tuple[float, float, float, float]]]]:
    """A crayon-like drawing made from the recipe, its Vietnamese name, and where each of its parts was drawn."""

    recipe = parse_recipe(json.loads((RESOURCES / "drawing_recipes" / f"vi.{subject}.simple.json").read_text("utf-8")))
    picture = Image.new("RGB", (800, 600), (247, 244, 236))
    draw = ImageDraw.Draw(picture)
    jitter = random.Random(subject)

    def place(point: tuple[float, float]) -> tuple[float, float]:
        return 100 + 6 * point[0], 6 * point[1]

    parts: dict[str, list[tuple[float, float, float, float]]] = {}
    for number, step in enumerate(recipe.steps):
        colour = COLOURS[number % len(COLOURS)]
        for stroke in step.strokes:
            points = [place(point) for point in stroke.samples]
            if number == 0 and len(points) > 3:
                draw.polygon(points, fill=tuple(min(255, c + 130) for c in colour))
            for _pass in range(3):
                wobbly = [(x + jitter.uniform(-1.6, 1.6), y + jitter.uniform(-1.6, 1.6)) for x, y in points]
                if len(wobbly) > 1:
                    draw.line(wobbly, fill=colour, width=5, joint="curve")
            if len(points) == 1:
                x, y = points[0]
                draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill=colour)
            xs, ys = [x for x, _ in points], [y for _, y in points]
            key = (FLOWER_NAMES if subject == "flower" else {}).get(step.part) or PART_NAMES.get(step.part, step.part)
            parts.setdefault(key, []).append((min(xs) - 5, min(ys) - 5, max(xs) + 5, max(ys) + 5))
    name = recipe.title.removeprefix("Vẽ ").strip()
    return picture, name, parts


def facts_of(subject: str) -> list[tuple[str, str | None, str]]:
    if subject in OWN_FACTS:
        return OWN_FACTS[subject]
    path = next((RESOURCES / "knowledge_cards").glob(f"vi.*.{subject}.json"))
    card = json.loads(path.read_text(encoding="utf-8"))
    facts = [(fact["kind"], fact.get("part"), fact["text"]) for fact in card["facts"]]
    first, last = facts[0], facts[-1]
    drawn = drawing_of(subject)[2]
    middle = sorted((f for f in facts[1:-1]), key=lambda f: f[1] not in drawn)[:3]
    if subject in EXTRA_FACTS:
        middle = [EXTRA_FACTS[subject], *middle[:2]]
    return [first, *middle, last]


def caption(frames, beat: Beat | None, invitation, number: int):
    for index, frame in enumerate(frames):
        ms = index * 1000 / FPS
        text = beat.text if beat and beat.start_ms <= ms else ""
        if invitation and invitation[0] <= ms < invitation[1]:
            text = f"{INVITATION_TEXT}!"
        if text:
            draw = ImageDraw.Draw(frame)
            width = draw.textlength(text, font=FONT)
            draw.rounded_rectangle(((SIZE[0] - width) / 2 - 14, 480, (SIZE[0] + width) / 2 + 14, 524), 12,
                                   fill=(30, 30, 45))
            draw.text(((SIZE[0] - width) / 2, 488), text, font=FONT, fill=(255, 255, 255))
        yield frame


def render(subject: str) -> tuple[dict, list[Image.Image]]:
    age = DEMOS[subject]
    picture, name, parts = drawing_of(subject)
    mask = paper_mask(picture)
    art = cut_subject(picture, mask)
    left, top, right, bottom = mask.getbbox()
    width, height = right - left, bottom - top
    shares = {
        part: tuple(
            (max(0.0, (a - left) / width), max(0.0, (b - top) / height), min(1.0, (c - left) / width),
             min(1.0, (d - top) / height))
            for a, b, c, d in boxes
        )
        for part, boxes in parts.items()
    }
    facts = facts_of(subject)
    motion, effect = profile_for_subject(subject)
    # The recap goes over the parts that were talked about (and any group a child can count).
    spoken = [part for _kind, part, _text in facts if part in shares]
    scenes: list[tuple[Beat | None, object]] = []
    total = len(facts) + 1
    for index in range(total):
        beat = None
        if index < len(facts):
            kind, part, text = facts[index]
            start = 1_800 if index == 0 else 700
            beat = Beat(text, start, min(start + 330 * len(text.split()), SCENE_MS - 500), kind, part)
        known = shares if index < len(facts) else {part: shares[part] for part in dict.fromkeys(spoken)}
        scene = plan_scene(
            beats=[beat] if beat else [],
            subject=Subject(name, known, countable=COUNTABLE, motion=motion, effect=effect),
            duration_ms=SCENE_MS, age_months=age, is_first=index == 0, is_last=index == total - 1,
        )
        scenes.append((beat, scene))
    renderer = LayerRenderer(art, family=rig_family_for_subject(subject), parts=shares, size=SIZE, fps=FPS)
    summary = {"subject": subject, "age_months": age, "video_seconds": total * SCENE_MS / 1000, "outside_frame": 0,
               "label_over_taught": 0, "label_over_subject": 0, "events": [], "fallbacks": [],
               "parts_move": renderer.report.rig}
    stills: list[Image.Image] = []

    def frames():
        for number, (beat, scene) in enumerate(scenes):
            events = scene.events
            wanted_at = (events[0].start_ms + events[0].end_ms) // 2 if events else SCENE_MS // 2
            summary["events"] += [event.template for event in events]
            summary["fallbacks"] += [f"{e.wanted}->{e.template}: {beat.text}" for e in events if e.wanted and beat]
            for index, frame in enumerate(caption(renderer.frames(scene), beat, scene.invitation, number)):
                if index == min(round(wanted_at * FPS / 1000), SCENE_MS * FPS // 1000 - 1):
                    stills.append(frame.copy())
                yield frame
            summary["outside_frame"] += renderer.report.outside_frame
            summary["label_over_taught"] += renderer.report.label_over_taught
            summary["label_over_subject"] += renderer.report.label_over_subject

    started = time.perf_counter()
    video = encode_mp4(frames(), size=SIZE, fps=FPS, executable=imageio_ffmpeg.get_ffmpeg_exe(), timeout=600)
    summary["render_seconds"] = round(time.perf_counter() - started, 1)
    summary["bytes"] = len(video)
    (OUT / f"{subject}.mp4").write_bytes(video)
    return summary, stills


def main(names: list[str]) -> None:
    OUT.mkdir(exist_ok=True)
    report, rows = [], []
    for subject in names or list(DEMOS):
        summary, stills = render(subject)
        report.append(summary)
        row = Image.new("RGB", (320 * 6 + 120, 180), "white")
        ImageDraw.Draw(row).text((8, 70), f"{subject}\n{summary['age_months']} th", font=FONT, fill="black")
        for column, still in enumerate(stills[:6]):
            row.paste(still.resize((320, 180), Image.LANCZOS), (120 + 320 * column, 0))
        rows.append(row)
        shown = ("subject", "render_seconds", "outside_frame", "label_over_taught", "label_over_subject")
        print({key: summary[key] for key in shown}, flush=True)
    sheet = Image.new("RGB", (rows[0].width, 184 * len(rows)), (90, 90, 90))
    for index, row in enumerate(rows):
        sheet.paste(row, (0, 184 * index))
    sheet.save(OUT / "contact_sheet.png")
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
