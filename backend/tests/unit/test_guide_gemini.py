"""Close-up pictures of the guide steps (FEAT-113, amendment 7)."""

from __future__ import annotations

import pytest

from sketch2life.domain.guide_customization import check_customization
from sketch2life.infrastructure.svg import guide_gemini
from sketch2life.infrastructure.svg.guide_pack_library import (
    build_learning, builtin_photo_ids, step_count, subject_ids_with_pack,
)
from sketch2life.infrastructure.svg.guide_illustration import is_illustration_id


def test_every_step_of_every_subject_has_its_close_up():
    for subject in subject_ids_with_pack():
        learning = build_learning(subject)
        ids = [step["closeup"]["photo_id"] for step in learning["steps"]]
        assert ids == [f"gem_{subject}_{n:02d}" for n in range(1, step_count(subject) + 1)], subject
        assert all(guide_gemini.photo_path(i) is not None for i in ids)
        assert all(step["closeup"]["marks"] == [] for step in learning["steps"])


def test_ids_are_closed_to_the_shipped_files():
    assert guide_gemini.photo_path("gem_cat_01") is not None
    for bad in ("gem_cat_99", "gem_../cat_01", "cat_01", "gem_cat_1", "gem_ghost_01"):
        assert guide_gemini.photo_path(bad) is None
    assert not is_illustration_id("gem_cat_01")


def test_a_teacher_may_circle_a_close_up_and_pick_a_colour():
    doc = {"schema_version": "sketch2life.guide-customization.v1", "status": "DRAFT", "subject_id": "cat", "uploads": {},
           "steps": [{"step_index": 3, "photo": {"photo_id": "gem_cat_03", "marks": [
               {"label": "Tai", "note": "Tai nhọn.", "x": 0.1, "y": 0.1, "w": 0.3, "h": 0.3, "color": "blue"}]}}]}
    assert check_customization(doc, 8, builtin_photo_ids()) == []
    doc["steps"][0]["photo"]["marks"][0]["color"] = "black"
    assert check_customization(doc, 8, builtin_photo_ids()) == ["CUSTOM_MARK_COLOR:steps[3].marks[1]"]
    learning = build_learning("cat", {**doc, "steps": [{"step_index": 3, "photo": {"photo_id": "gem_cat_03", "marks": [
        {"label": "Tai", "note": "Tai nhọn.", "x": 0.1, "y": 0.1, "w": 0.3, "h": 0.3, "color": "blue"}]}}]})
    assert learning["steps"][2]["photo"]["marks"][0]["color"] == "blue"
