"""FEAT-101: the stored real answers read again with the new rules (``plan/STABLE_OUTPUT.md``).

    backend/.venv/Scripts/python.exe <this file, from the repository root>

No model and no GPU: 12 stories of earlier sittings and 12 painted props with their SAM 3 masks.
It shows what the readers do with those answers, not what the writer says to the new prompt.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT / "deployment" / "modal" / "srs_v23"))

import learning_story  # noqa: E402
import video_director  # noqa: E402
from sketch2life.domain.layer_stage import SceneWords, plan_stages  # noqa: E402
from sketch2life.infrastructure.story_video.layers import painted  # noqa: E402

# Broader than the rule, so that talk the rule misses is seen.
LOOSE = re.compile(r"\b(tranh|khung|giấy|xem)\b")
FACT = re.compile(r"^(Đây là|Tranh của con có|Bức tranh này vẽ)|đang ở trong bức tranh\.$")


def stories() -> list[tuple[str, dict]]:
    report = json.loads((EVIDENCE / "p0/results/p0a_report.json").read_text(encoding="utf-8"))
    found = [(item["subject"], item["story"]) for item in report["director"]]
    for name, subject in (("whole_video", "con ong"), ("second_video", "con bướm")):
        path = EVIDENCE / name / "story_raw.json"
        found.append((subject, json.loads(path.read_text(encoding="utf-8"))))
    return found


def read_stories(say) -> None:
    told = dropped = left = 0
    talk, missed, props_kept, toward = [], [], [], []
    why: dict[str, list[str]] = {"scenery": [], "other (background, frame, twice)": []}
    for subject, story in stories():
        learning = story.get("_learning", {}).get("scenes", [])
        for index, scene in enumerate(story["scenes"]):
            for sentence in re.split(r"(?<=[.!?])\s+", scene["narration"]):
                low = learning_story._normal(sentence)
                if re.search(r"về (phía|hướng)", low):
                    stage = plan_stages(
                        (SceneWords(1, sentence),), base_place="garden", family="wings",
                        subject=subject,
                    )[0]
                    toward.append((sentence, stage.action, stage.goal))
                if FACT.search(sentence):
                    continue
                told += 1
                rest = low.replace(learning_story._normal(subject), " ")
                if video_director._ABOUT_THE_PICTURE.search(rest):
                    dropped += 1
                    talk.append(sentence)
                elif LOOSE.search(rest):
                    missed.append(sentence)
                    left += 1
            direction = (learning[index].get("direction") if index < len(learning) else None) or {}
            listed = direction.get("props", [])
            kept = video_director._props(
                {"props": listed}, set(), direction.get("background_en", "")
            )
            names = {item["name_en"] for item in kept}
            props_kept += sorted(names)
            for item in listed:
                name = item["name_en"]
                if name not in names:
                    key = "scenery" if video_director._scenery(name) else (
                        "other (background, frame, twice)"
                    )
                    why[key].append(name)
    say(f"stories {len(stories())}, story sentences {told}")
    say(f"about the picture or viewer, dropped by the rule: {dropped}; "
        f"left although they name a picture, frame, paper or looking: {left}")
    for sentence in missed:
        say(f"  left: {sentence}")
    for sentence in talk:
        say(f"  dropped: {sentence}")
    gone = sum(map(len, why.values()))
    say(f"props stored {len(props_kept) + gone}: kept {len(props_kept)}, dropped {gone}")
    say(f"  kept: {', '.join(props_kept)}")
    for reason, names_dropped in why.items():
        say(f"  dropped, {reason} ({len(names_dropped)}): {', '.join(names_dropped)}")
    for sentence, action, goal in toward:
        say(f"'{sentence}' -> movement {action}, goal {goal}")


def old_cut(picture: Image.Image, named: Image.Image) -> Image.Image:
    paper = painted._one_thing(painted.paper_mask(picture), picture.size)
    chosen = painted._one_thing(named, picture.size)
    shared = ImageChops.darker(chosen, paper).histogram()[255]
    chosen = paper if shared < 0.8 * paper.histogram()[255] else chosen
    return painted.cut_subject(picture, chosen).image


def read_cuts(say) -> None:
    pictures = EVIDENCE / "sam_in_painter"
    masks = sorted(pictures.glob("*.painter_mask.png"))
    side = 240
    sheet = Image.new("RGB", (side * 8, side * -(-len(masks) // 4)), (90, 90, 110))
    for number, path in enumerate(masks):
        name = path.name.replace(".painter_mask.png", "")
        with Image.open(pictures / f"{name}.png") as opened:
            picture = opened.convert("RGB")
        with Image.open(path) as opened:
            named = opened.convert("L")
        new = painted._cut(picture, named)
        before = old_cut(picture, named)
        solid = [image.getchannel("A").histogram()[255] for image in (before, new)]
        say(f"{name}: solid pixels {solid[0]} before, {solid[1]} now "
            f"({(solid[1] - solid[0]) / solid[0]:+.1%})")
        for place, image in enumerate((before, new)):
            small = image.convert("RGBA")
            small.thumbnail((side, side))
            at = (((number % 4) * 2 + place) * side, (number // 4) * side)
            sheet.paste(small, at, small)
    sheet.save(HERE / "cuts_before_now.png")


def main() -> None:
    lines: list[str] = []

    def say(line: str) -> None:
        lines.append(line)
        print(line)

    read_stories(say)
    say("")
    read_cuts(say)
    (HERE / "replay.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
