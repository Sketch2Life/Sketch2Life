"""Drawing-step layer of a guide: rules and routes (FEAT-113, amendment 6)."""

from __future__ import annotations

import pytest

from sketch2life.domain.guide_drawing import check_drawing, drawing_review

pytest.importorskip("sqlalchemy")
pytest.importorskip("httpx")
pytest.importorskip("multipart")

from tests.unit.test_guide_custom_router import BASE, api  # noqa: E402,F401


def _step(n_strokes=1, text="Vẽ cái đầu."):
    return {"part": "đầu", "text": text, "strokes": [[[10, 10], [20, 20], [30, 15]] for _ in range(n_strokes)]}


def test_valid_and_missing_layer():
    assert check_drawing(None) == []
    assert check_drawing({"steps": [_step() for _ in range(10)]}) == []


@pytest.mark.parametrize("drawing,code", [
    ("x", "CUSTOM_DRAWING_INVALID"),
    ({"steps": [_step()] * 15}, "CUSTOM_DRAWING_TOO_MANY_STEPS"),
    ({"steps": [{"part": "a", "text": "b", "strokes": [[[1, 1]]]}]}, "CUSTOM_DRAWING_POINTS:drawing.steps[1]"),
    ({"steps": [{"part": "a", "text": "b", "strokes": [[[1, 1], [2, 101]]]}]}, "CUSTOM_DRAWING_POINTS:drawing.steps[1]"),
    ({"steps": [{"part": "a" * 41, "text": "", "strokes": []}]}, "CUSTOM_DRAWING_TEXT:drawing.steps[1].part"),
    ({"steps": [{"part": "", "text": "", "strokes": [[[1, 1], [2, 2]]] * 41}]}, "CUSTOM_DRAWING_STROKES:drawing.steps[1]"),
])
def test_broken_rules(drawing, code):
    assert code in check_drawing(drawing)


def test_review_needs_eight_steps_and_no_empty_step():
    codes = {c["code"] for c in drawing_review({"steps": [_step(), {"part": "", "text": "", "strokes": []}]})}
    assert codes == {"REVIEW_DRAWING_FEW_STEPS", "REVIEW_DRAWING_EMPTY_STEP"}
    assert drawing_review({"steps": [_step() for _ in range(8)]}) == []
    long = drawing_review({"steps": [_step(text="một hai ba bốn năm sáu bảy tám chín mười mười_một mười_hai mười_ba")] * 8})
    assert [c["code"] for c in long] == ["REVIEW_DRAWING_TEXT_LONG"] * 8


def test_draft_endpoint_serves_ten_steps_for_a_subject(api):
    body = api.get(f"{BASE}/subjects/cat/drawing-draft").json()
    steps = body["steps"] if "steps" in body else body["data"]["steps"]
    assert len(steps) == 10 and all(s["strokes"] for s in steps)
    assert all(len(p) <= 80 and all(0 <= c <= 100 for pt in p for c in pt) for s in steps for p in s["strokes"])


def test_system_draft_saves_and_publishes_drawing(api):
    api.as_("boss")
    steps = [_step() for _ in range(8)]
    doc = {"schema_version": "sketch2life.guide-customization.v1", "uploads": {}, "steps": [], "drawing": {"steps": steps}}
    saved = api.put(f"{BASE}/subjects/cat/system/draft", json=doc)
    assert saved.status_code == 200, saved.text
    assert api.post(f"{BASE}/subjects/cat/system/publish").status_code == 200
    bad = api.put(f"{BASE}/subjects/cat/system/draft", json={**doc, "drawing": {"steps": [{"strokes": [[[1, 1]]]}]}})
    assert bad.status_code == 422


def test_teacher_guide_keeps_drawing_and_few_steps_block_sending(api):
    made = api.post(f"{BASE}/guides", json={"subject_id": "cat", "name": "Mèo"}).json()
    guide = made.get("guide") or made["data"]["guide"]
    doc = {"schema_version": "sketch2life.guide-customization.v1", "uploads": {}, "steps": [], "drawing": {"steps": [_step()] * 3}}
    saved = api.put(f"{BASE}/guides/{guide['guide_id']}", json={"name": "Mèo", "document": doc})
    assert saved.status_code == 200 and (saved.json().get("guide") or saved.json()["data"]["guide"])["drawing"]["steps"]
    assert api.post(f"{BASE}/guides/{guide['guide_id']}/submit").status_code == 422
