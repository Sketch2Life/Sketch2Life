"""The fixed-joint rig of a fish: loaded only when it fits the drawing, and the swim it drives."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.skeleton_fit import load_rig
from sketch2life.infrastructure.story_video.layers.families.swimmer import rig_swim

_JOINTS = {
    "mouth": [20, 500], "eye": [120, 480], "body_mid": [400, 500], "tail_base": [720, 500],
    "tail_top": [950, 250], "tail_bottom": [950, 750], "dorsal_root": [400, 300],
    "dorsal_tip": [450, 150], "pectoral_root": None, "pectoral_tip": None,
}


def _fish() -> Image.Image:
    picture = Image.new("RGBA", (400, 200))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((4, 60, 290, 140), fill=(240, 120, 20, 255))  # body
    draw.polygon([(280, 100), (390, 30), (390, 170)], fill=(240, 120, 20, 255))  # tail
    draw.polygon([(150, 62), (180, 10), (200, 62)], fill=(240, 120, 20, 255))  # back fin
    return picture


def _library(folder: Path, joints: dict) -> Path:
    (folder / "fish").mkdir(parents=True)
    (folder / "fish" / "rig.json").write_text(
        json.dumps({"class": "fish", "joints": joints}), encoding="utf8")
    return folder


def test_load_rig_keeps_joints_that_lie_on_the_drawing(tmp_path: Path) -> None:
    rig = load_rig("fish", _fish(), _library(tmp_path, {
        **_JOINTS, "tail_top": [950, 200], "tail_bottom": [950, 800],
    }))
    assert rig is not None
    assert rig["class"] == "fish"
    assert rig["mouth"] == [20, 500]
    assert "pectoral_root" not in rig  # a joint the drawing lacks is never invented


def test_load_rig_refuses_a_rig_made_for_another_drawing(tmp_path: Path) -> None:
    moved = {**_JOINTS, "tail_top": [900, 10]}  # far from any ink
    assert load_rig("fish", _fish(), _library(tmp_path, moved)) is None


def test_load_rig_without_a_file_or_subject_is_the_old_behaviour(tmp_path: Path) -> None:
    assert load_rig("fish", _fish(), tmp_path) is None
    assert load_rig(None, _fish(), tmp_path) is None


def test_swim_warps_one_picture_and_keeps_the_head_still() -> None:
    rig = {"class": "fish", **{k: v for k, v in _JOINTS.items() if v}}
    assert rig_swim.usable(rig)
    picture = _fish()
    early = rig_swim.swum(picture, rig, "left", 0.1, 1.0)
    later = rig_swim.swum(picture, rig, "left", 0.5, 1.0)
    assert early.size == later.size
    assert early.height > picture.height  # room kept for the swing
    assert early.tobytes() != later.tobytes()
    margin = (early.height - picture.height) // 2
    head = (0, 0, 30, early.height)
    top_a, bottom_a = early.crop(head).getchannel("A").getbbox()[1::2]
    top_b, bottom_b = later.crop(head).getchannel("A").getbbox()[1::2]
    assert abs(top_a - top_b) <= 2 and abs(bottom_a - bottom_b) <= 2  # the head stays
    assert margin > 0


def test_swim_needs_the_fish_joints() -> None:
    assert not rig_swim.usable(None)
    assert not rig_swim.usable({"class": "fish", "mouth": [1, 2]})


def test_a_joint_just_off_a_redrawn_fish_is_moved_onto_it(tmp_path: Path) -> None:
    near = {**_JOINTS, "tail_bottom": [950, 960]}  # a little below the tail's lower corner
    rig = load_rig("fish", _fish(), _library(tmp_path, near))

    assert rig is not None
    assert rig["tail_bottom"][1] < 960  # moved up onto the drawing
    assert rig["mouth"] == [20, 500]  # the joints that fit stay where they are


def test_a_fish_needing_more_than_two_joints_moved_is_another_drawing(tmp_path: Path) -> None:
    far = {**_JOINTS, "tail_bottom": [950, 960], "tail_top": [950, 60], "eye": [120, 150]}
    assert load_rig("fish", _fish(), _library(tmp_path, far)) is None
