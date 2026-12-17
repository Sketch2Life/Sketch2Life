"""FEAT-099 Rev 9 P4: painted things, used only after a person has approved each picture."""

from __future__ import annotations

import io
import json

from PIL import Image, ImageDraw

from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.backdrop import approve, load_reviewed
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.core.things import (
    add_thing_draft,
    load_reviewed_things,
    things_for,
)

PAPER = (247, 244, 236)


def painted(colour=(30, 60, 210)) -> bytes:
    picture = Image.new("RGB", (300, 300), PAPER)
    ImageDraw.Draw(picture).ellipse((60, 90, 240, 250), fill=colour, outline=(20, 20, 20), width=8)
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def library(tmp_path, *approved: str):
    generated, product = tmp_path / "generated", tmp_path / "product"
    add_thing_draft(generated, "rock-1", "rock", painted(), provenance={"seed": 1})
    add_thing_draft(generated, "rock-2", "rock", painted((200, 30, 30)), provenance={"seed": 2})
    if approved:
        approve(generated, product, approved, approved_by="owner", on="2026-11-29")
    return generated, product


def test_a_draft_thing_is_not_used(tmp_path) -> None:
    generated, product = library(tmp_path)

    assert load_reviewed_things(generated) == {} and load_reviewed_things(product) == {}


def test_an_approved_thing_is_cut_from_its_paper(tmp_path) -> None:
    _generated, product = library(tmp_path, "rock-1")

    chosen = things_for(load_reviewed_things(product), "drawing")

    picture = chosen["rock"]
    assert picture.mode == "RGBA" and picture.width < 260 and picture.getpixel((0, 0))[3] == 0
    assert picture.getpixel((picture.width // 2, picture.height // 2))[:3] == (30, 60, 210)
    assert load_reviewed(product) == {}  # a thing is not a place


def test_one_video_keeps_the_same_picture_of_a_thing(tmp_path) -> None:
    _generated, product = library(tmp_path, "rock-1", "rock-2")
    found = load_reviewed_things(product)

    colours = {
        things_for(found, f"drawing-{number}")["rock"].convert("RGB").getpixel((40, 40))
        for number in range(12)
    }
    again = [things_for(found, "drawing-3")["rock"].tobytes() for _ in range(2)]

    assert len(colours) == 2 and again[0] == again[1]


def test_a_changed_or_unknown_picture_is_left_out(tmp_path) -> None:
    _generated, product = library(tmp_path, "rock-1", "rock-2")
    (product / "rock-1.png").write_bytes(painted((0, 0, 0)))
    manifest = json.loads((product / "manifest.json").read_text(encoding="utf-8"))
    next(e for e in manifest["pictures"] if e["id"] == "rock-2")["thing"] = "spaceship"
    (product / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    assert load_reviewed_things(product) == {}


def test_a_scene_shows_the_painted_thing_in_place_of_the_drawn_one(tmp_path) -> None:
    _generated, product = library(tmp_path, "rock-1")
    stage = Stage("meadow", things=("rock",))
    chosen = things_for(load_reviewed_things(product), "drawing")

    drawn = setting_for(stage, 1, (640, 360), key="drawing")
    shown = setting_for(stage, 1, (640, 360), key="drawing", painted_things=chosen)

    middle = (shown.things[0].picture.width // 2, shown.things[0].picture.height // 2)
    assert shown.things[0].picture.getpixel(middle)[:3] == (30, 60, 210)
    assert drawn.things[0].picture.size != shown.things[0].picture.size


def test_rainbow_bands_touch_at_the_centre() -> None:
    from sketch2life.infrastructure.story_video.layers.core.things import prop_picture

    picture = prop_picture("rainbow", 300)
    alpha = picture.getchannel("A")
    x = picture.width // 2
    assert all(alpha.getpixel((x, y)) > 0 for y in range(22, 145))
