"""FEAT-099 P4: paint the background set, show it for review, and publish what was approved.

    python features/FEAT-099-video-motion-and-guide-level/evidence/backgrounds.py paint
    ... backgrounds.py paint-new
    ... backgrounds.py sheet
    ... backgrounds.py approve meadow-1 road-2 hive-1 --by owner

``paint`` (every place) and ``paint-new`` (the new places and the things on paper) call Modal (L40S)
and run only after the owner has said yes to the batch. Painted pictures are drafts under
``assets/generated/`` with their words, model and hash. ``approve`` copies the named ones into the
product sets and records who said yes; run it only with the owner's own yes to each picture.
``--ground ID=0.78`` moves a place's ground line before it is approved.
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "backend" / "src"))

from sketch2life.infrastructure.story_video.layers.backdrop import add_draft, approve
from sketch2life.infrastructure.story_video.layers.things import add_thing_draft

DRAFTS = HERE.parent / "assets" / "generated" / "backgrounds"
PRODUCT = ROOT / "backend" / "src" / "sketch2life" / "resources" / "video_backgrounds"
THING_DRAFTS = HERE.parent / "assets" / "generated" / "things"
THING_PRODUCT = PRODUCT.with_name("video_things")
APP = "sketch2life-srs23-flux-image-dev"
GROUND = 0.79


def today() -> str:
    return datetime.datetime.now(tz=datetime.UTC).date().isoformat()


def paint() -> None:
    import modal

    function = modal.Function.from_name(APP, "paint-background-set", environment_name="dev")
    result = function.remote()
    for picture in result["pictures"]:
        add_draft(
            DRAFTS, picture["id"], picture["place"], picture["png"], ground_y=GROUND,
            provenance={
                "model": result["model"], "prompt": picture["prompt"], "seed": picture["seed"],
                "painted_on": today(),
            },
        )
    print(f"{len(result['pictures'])} drafts in {DRAFTS}")


def paint_new() -> None:
    import modal

    function = modal.Function.from_name(APP, "paint-library-additions", environment_name="dev")
    result = function.remote()
    for picture in result["pictures"]:
        origin = {
            "model": result["model"], "prompt": picture["prompt"], "seed": picture["seed"],
            "painted_on": today(),
        }
        if picture["kind"] == "thing":
            add_thing_draft(
                THING_DRAFTS, picture["id"], picture["name"], picture["png"], provenance=origin
            )
        else:
            add_draft(
                DRAFTS, picture["id"], picture["name"], picture["png"], ground_y=GROUND,
                provenance=origin,
            )
    print(f"{len(result['pictures'])} drafts in {DRAFTS.parent}")


def drafts(directory: Path = DRAFTS) -> list[dict]:
    path = directory / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))["pictures"] if path.is_file() else []


def sheet() -> None:
    """Every draft with its ground line, where the child's subject would stand."""

    entries = sorted(drafts(), key=lambda item: item["id"])
    if not entries:
        raise SystemExit("no drafts: paint first")
    width, height, columns = 640, 360, 2
    page = Image.new(
        "RGB", (width * columns, (height + 24) * ((len(entries) + 1) // columns)), "white"
    )
    draw = ImageDraw.Draw(page)
    for number, entry in enumerate(entries):
        left, top = width * (number % columns), (height + 24) * (number // columns)
        with Image.open(DRAFTS / entry["file"]) as opened:
            page.paste(opened.convert("RGB").resize((width, height)), (left, top + 24))
        level = top + 24 + round(entry["ground_y"] * height)
        draw.line((left + 170, level, left + width - 170, level), fill=(255, 0, 0), width=2)
        draw.text((left + 8, top + 6), f"{entry['id']}  ground {entry['ground_y']}", fill="black")
    page.save(DRAFTS / "review_sheet.png")
    print(DRAFTS / "review_sheet.png")


def thing_sheet() -> None:
    """Every painted thing, as cut from its paper, on a green background."""

    from sketch2life.infrastructure.story_video.layers.art import (
        cut_subject,
        paper_mask,
    )

    entries = sorted(drafts(THING_DRAFTS), key=lambda item: item["id"])
    if not entries:
        return
    width, height, columns = 320, 260, 4
    rows = (len(entries) + columns - 1) // columns
    page = Image.new("RGB", (width * columns, height * rows), (206, 228, 196))
    draw = ImageDraw.Draw(page)
    for number, entry in enumerate(entries):
        left, top = width * (number % columns), height * (number // columns)
        with Image.open(THING_DRAFTS / entry["file"]) as opened:
            picture = opened.convert("RGB")
        art = cut_subject(picture, paper_mask(picture))
        cut = art.image.convert("RGBA")
        cut.thumbnail((width - 20, height - 40))
        page.paste(cut, (left + (width - cut.width) // 2, top + 30), cut)
        note = "  NOT CUT FROM ITS PAPER" if art.whole_card else ""
        draw.text((left + 8, top + 8), entry["id"] + note, fill="black")
    page.save(THING_DRAFTS / "review_sheet.png")
    print(THING_DRAFTS / "review_sheet.png")


def publish(ids: list[str], by: str, grounds: list[str]) -> None:
    moved = dict(item.split("=", 1) for item in grounds)
    for entry in drafts():
        if entry["id"] in moved:
            add_draft(
                DRAFTS, entry["id"], entry["place"], (DRAFTS / entry["file"]).read_bytes(),
                ground_y=float(moved[entry["id"]]), provenance=entry["provenance"],
            )
    things = {entry["id"] for entry in drafts(THING_DRAFTS)}
    for generated, product, chosen in (
        (DRAFTS, PRODUCT, [item for item in ids if item not in things]),
        (THING_DRAFTS, THING_PRODUCT, [item for item in ids if item in things]),
    ):
        if chosen:
            approve(generated, product, chosen, approved_by=by, on=today())
            print(f"approved {', '.join(chosen)} into {product}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=("paint", "paint-new", "sheet", "approve"))
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--by")
    parser.add_argument("--ground", action="append", default=[])
    options = parser.parse_args()
    if options.step == "paint":
        paint()
    elif options.step == "paint-new":
        paint_new()
    elif options.step == "sheet":
        sheet()
        thing_sheet()
    elif not options.ids or not options.by:
        raise SystemExit("name the pictures and who approved them (--by)")
    else:
        publish(options.ids, options.by, options.ground)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
