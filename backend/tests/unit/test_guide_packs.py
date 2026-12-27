"""Every guide pack matches its recipe and obeys the pack rules (FEAT-113)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sketch2life.domain.drawing_recipe import parse_recipe
from sketch2life.domain.guide_pack import (
    MAX_CLAUSE,
    check_pack,
    clip_sha256,
    content_sha256,
    region_of,
)

RESOURCES = Path(__file__).resolve().parents[2] / "src" / "sketch2life" / "resources"
PACKS = sorted((RESOURCES / "guide_packs").glob("vi.*.pack.json"))
SHARED = [item["id"] for item in json.loads((RESOURCES / "guide_packs" / "_sources.json").read_text("utf-8"))]
WAVE_ONE = {
    "animals": {"cat", "dog", "chicken", "fish", "elephant"},
    "transport": {"car", "bicycle", "boat", "train", "airplane"},
    "professions": {"doctor", "teacher", "chef", "firefighter", "police"},
}


def _load(path: Path):
    raw = json.loads(path.read_text("utf-8"))
    recipe_path = RESOURCES / "drawing_recipes" / f"vi.{raw['subject_id']}.simple.json"
    recipe = parse_recipe(json.loads(recipe_path.read_text("utf-8")))
    return raw, recipe


def test_wave_one_has_exactly_the_fifteen_packs() -> None:
    found: dict[str, set[str]] = {}
    for path in PACKS:
        raw, _ = _load(path)
        found.setdefault(raw["topic_id"], set()).add(raw["subject_id"])
    assert found == WAVE_ONE


@pytest.mark.parametrize("path", PACKS, ids=lambda p: p.name)
def test_pack_follows_its_recipe_and_rules(path: Path) -> None:
    raw, recipe = _load(path)
    broken = check_pack(
        raw,
        [step.part for step in recipe.steps],
        [len(step.strokes) for step in recipe.steps],
        SHARED,
    )
    assert broken == []


@pytest.mark.parametrize("path", PACKS, ids=lambda p: p.name)
def test_every_clause_fits_the_voice_engine(path: Path) -> None:
    raw, _ = _load(path)
    clips = [raw["overview"]["intro_say_vi"], raw["closing"]["say_vi"]]
    for step in raw["steps"]:
        clips += [step["voice"]["core"], step["voice"]["more"]]
    assert all(len(clause) <= MAX_CLAUSE for clip in clips for clause in clip)
    hashes = {clip_sha256(clip, "voice") for clip in clips}
    assert len(hashes) == len(clips), "two clips share one text"


def test_review_hash_ignores_the_review_block() -> None:
    raw, _ = _load(PACKS[0])
    before = content_sha256(raw)
    raw["review"] = {"reviewed_by": "someone", "reviewed_on": "2026-12-13", "approved_sha256": before}
    assert content_sha256(raw) == before


def test_region_pads_and_clamps() -> None:
    assert region_of([(10, 10, 20, 30)]) == {"x": 7.0, "y": 7.0, "w": 16.0, "h": 26.0}
    assert region_of([(0, 0, 5, 5), (90, 90, 100, 100)], [1]) == {"x": 87.0, "y": 87.0, "w": 13.0, "h": 13.0}


def test_learning_block_follows_the_guide_and_stays_on_the_grid() -> None:
    from sketch2life.infrastructure.svg.parent_guide import build_parent_svg_guide
    from sketch2life.infrastructure.svg.guide_pack_library import (
        all_clips,
        build_learning,
        subject_ids_with_pack,
    )

    assert len(subject_ids_with_pack()) == 15
    for subject in subject_ids_with_pack():
        block = build_learning(subject)
        assert block is not None and block["review_status"] == "DRAFT"
        for step in block["steps"]:
            region = step["region"]
            assert 0 <= region["x"] and region["x"] + region["w"] <= 100.01
            assert 0 <= region["y"] and region["y"] + region["h"] <= 100.01
        clips = all_clips(subject)
        assert len({clip["clip_id"] for clip in clips}) == len(clips)

    guide = build_parent_svg_guide(topic="Động vật", intended_subject="con mèo")
    assert guide is not None
    assert [s["step_index"] for s in guide["learning"]["steps"]] == [
        s["step_index"] for s in guide["guide"]["stages"]
    ]


def test_a_subject_without_a_pack_has_no_learning_block() -> None:
    from sketch2life.infrastructure.svg.parent_guide import build_parent_svg_guide

    guide = build_parent_svg_guide(topic="Động vật", intended_subject="con bướm")
    assert guide is not None and guide["learning"] is None


def test_a_broken_pack_is_never_served(tmp_path, monkeypatch) -> None:
    import shutil

    from sketch2life.domain.guide_pack import GuidePackError
    from sketch2life.infrastructure.svg import guide_pack_library as library

    shutil.copytree(RESOURCES / "guide_packs", tmp_path / "packs")
    cat = tmp_path / "packs" / "vi.cat.pack.json"
    raw = json.loads(cat.read_text("utf-8"))
    raw["steps"][0]["callout_vi"] = "x" * 80
    cat.write_text(json.dumps(raw, ensure_ascii=False), "utf-8")
    monkeypatch.setattr(library, "PACK_DIRECTORY", tmp_path / "packs")
    library._library.cache_clear()
    library._shared_source_ids.cache_clear()
    try:
        with pytest.raises(GuidePackError):
            library._library()
    finally:
        library._library.cache_clear()
        library._shared_source_ids.cache_clear()


def test_extra_facts_are_checked_and_a_step_photo_must_exist() -> None:
    raw, recipe = _load(RESOURCES / "guide_packs" / "vi.cat.pack.json")
    parts = [step.part for step in recipe.steps]
    counts = [len(step.strokes) for step in recipe.steps]
    assert all(step["knowledge"]["facts_vi"] for step in raw["steps"])
    raw["steps"][0]["knowledge"]["facts_vi"] = ["x"] * 5
    assert "PACK_FACTS_INVALID:steps[1]" in check_pack(raw, parts, counts, SHARED)
    raw["steps"][0]["knowledge"]["facts_vi"] = ["y" * 171]
    assert "PACK_FACTS_INVALID:steps[1]" in check_pack(raw, parts, counts, SHARED)


def test_every_step_shows_its_close_up_with_no_credit_and_no_ring_and_the_whole_drawing_circled() -> None:
    from sketch2life.infrastructure.svg.guide_pack_library import build_learning, subject_ids_with_pack

    for subject in subject_ids_with_pack():
        block = build_learning(subject)
        assert block["photo"]["photo_id"] == f"ill_{subject}" and block["photo"]["origin"] == "illustration"
        for number, step in enumerate(block["steps"], start=1):
            closeup, whole = step["closeup"], step["photo"]
            assert closeup["photo_id"] == f"gem_{subject}_{number:02d}" and closeup["origin"] == "illustration"
            assert not closeup["author"] and not closeup["license"] and not closeup["source_url"]
            assert closeup["aspect"] == 1.0 and not closeup["focus"] and closeup["marks"] == []
            assert whole["photo_id"] == f"ill_{subject}" and whole["marks"]


def test_questions_stop_at_age_six() -> None:
    for path in PACKS:
        assert set(json.loads(path.read_text("utf-8"))["kb"]["questions"]) == {"age_3_4", "age_5_6"}


def test_clips_carry_credit_and_each_step_names_clips_that_exist() -> None:
    from sketch2life.infrastructure.svg.guide_pack_library import _videos, build_learning, subject_ids_with_pack

    subjects = set(subject_ids_with_pack())
    for video_id, entry in _videos().items():
        assert entry["subject"] in subjects, video_id
        assert entry["author"] and entry["license"] and entry["source_url"].startswith("https://commons.wikimedia.org/")
        assert entry["license"].startswith(("CC BY", "CC0", "Public domain")), video_id
        assert entry["seconds"] <= 15
    placed: set[str] = set()
    for subject in subjects:
        for step in build_learning(subject)["steps"]:
            for video in step["videos"]:
                assert _videos()[video["video_id"]]["subject"] == subject
                placed.add(video["video_id"])
    assert placed == set(_videos())
    mouth = build_learning("cat")["steps"][4]
    assert [video["video_id"] for video in mouth["videos"]] == ["cat_yawn", "cat_eat", "cat_drink"]


def test_rings_a_teacher_draws_on_a_close_up_are_told_one_by_one_in_their_order() -> None:
    from sketch2life.infrastructure.svg.guide_pack_library import all_clips, build_learning

    box = {"x": 0.1, "y": 0.1, "w": 0.3, "h": 0.3}
    custom = {"steps": [{"step_index": 2, "photo": {"photo_id": "gem_cat_02", "marks": [
        {"label": "Tai", "note": "Tai nhọn.", "color": "blue", **box},
        {"label": "Mũi", "note": "Mũi nhỏ.", **box}]}}], "uploads": {}}
    step = build_learning("cat", custom)["steps"][1]
    assert [stop["label"] for stop in step["tour"]] == ["Tai", "Mũi"]
    assert [mark["color"] for mark in step["photo"]["marks"]] == ["blue", None]
    assert all(stop["clip"]["clauses"] and len(stop["clip"]["clauses"]) <= 3 for stop in step["tour"])
    # the built-in guide needs no new clip for the pictures
    assert {c["clip_id"] for c in all_clips("cat")} <= {c["clip_id"] for c in all_clips("cat", custom)}
