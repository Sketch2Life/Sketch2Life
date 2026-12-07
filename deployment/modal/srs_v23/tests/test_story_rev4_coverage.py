import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import learning_story as ls
from story_writer import fallback
from story_writer.checks import _count
from story_writer.plan import STORY_KEYS, _Plan, _plot_fact_words

FAMILIES = [("walker4", "ch\u00f3"), ("walker2", "b\u00e9 g\u00e1i"), ("flyer", "chim"),
            ("swimmer", "c\u00e1"), ("vehicle", "\u00f4 t\u00f4"), ("static", "c\u00e2y")]


def make_plan(subject, visible, fact_scene=None):
    data = {"confirmed_subject": subject, "visible_features": visible, "child_age_months": 84,
            "adult_confirmed_idea": "", "role": "PARENT", "learning": {
                "plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
                "fact_source": "OBSERVATION", "fact_count": 0, "facts": []}}
    plan = _Plan(data, [])
    plan.name = "B\u00f4ng B\u00f4ng"
    if fact_scene:
        part = "m\u00e0u xanh"
        fact = {"id": "fact-1", "kind": "PART", "part": part,
                "text": f"{subject.capitalize()} c\u00f3 {part}.", "key_terms": [part]}
        plan.assigned[fact_scene - 1] = [fact]
        data["visible_features"] = [*visible, part]
    return plan


@pytest.mark.parametrize("family,subject", FAMILIES)
@pytest.mark.parametrize("visible", [[], ["ch\u00e2n", "tay", "c\u00e1nh", "b\u00e1nh xe"]])
@pytest.mark.parametrize("fact_scene", [None, 2, 3, 4, 5])
def test_clean_rows_and_part_ownership(family, subject, visible, fact_scene):
    plan = make_plan(subject, visible, fact_scene)
    rows = fallback.approved_rows(plan)
    templates = fallback._template_rows(fallback._approved_sections()[family], family)
    call = fallback._approved_call(plan, family)
    values = fallback.approved_values(plan, family, call, fallback._character_intro(plan, call))
    for number, (marked, _, _, _, part, _) in enumerate(templates, 1):
        row = rows[number]
        sentences = [row[key] for key in STORY_KEYS if row[key]]
        assert all(not re.search(r"\[|\]|\b(?:keep|resolve|part)\b", line) for line in sentences)
        assert all(_count(line) <= 12 for line in sentences)
        assert sum(map(_count, sentences)) <= 23
        part_lines = [text.format(**values) for kind, text in marked if kind == "part"]
        assert (row["part"] is not None) == bool(part_lines and part_lines[0] in sentences)
        if row["part"] is not None:
            assert row["part"] == part
    if fact_scene:
        assert any("m\u00e0u xanh" in rows[fact_scene][key] for key in STORY_KEYS)
        assert all(not any("m\u00e0u xanh" in rows[n][key] for key in STORY_KEYS)
                   for n in rows if n != fact_scene)
        scenes = [{"title": "Scene", "narration": " ".join(row[k] for k in STORY_KEYS),
                   "action_en": "Still", "setting_en": "Garden", "key_term": subject}
                  for row in rows.values()]
        story, block = ls.assemble({"title": "Story", "scenes": scenes}, plan.assigned,
                                   [plan.assigned[fact_scene - 1][0]], source="OBSERVATION",
                                   seconds=7, features=plan.data["visible_features"])
        assert block["scenes"][fact_scene - 1]["part"] == "m\u00e0u xanh"
        assert "m\u00e0u xanh" in story["scenes"][fact_scene - 1]["narration"]
    assert 30 <= sum(ls.scene_seconds_for([" ".join(rows[n][k] for k in STORY_KEYS) for n in rows], 7, fit_voice=True)) <= 35


@pytest.mark.parametrize("subject,feature,number,move", [
    ("ch\u00f3", part, 2, "cross") for part in ("tai", "m\u0169i", "\u0111u\u00f4i", "ch\u00e2n")
] + [("c\u00e1", "v\u00e2y", 2, "cross"), ("\u00f4 t\u00f4", "b\u00e1nh xe", 2, "cross"),
     ("c\u00e2y", "m\u00e0u xanh", 2, "stay")]
  + [("c\u00e2y", "l\u00e1", n, "stay") for n in range(1, 6)])
def test_all_fact_wrappers_fit_maximum_fact(subject, feature, number, move):
    plan = make_plan(subject, [])
    limit = _plot_fact_words(plan.data)
    prefix = f"{subject.capitalize()} c\u00f3 {feature}"
    feature += "".join(" xanh" for _ in range(limit - _count(prefix)))
    fact = {"text": f"{subject.capitalize()} c\u00f3 {feature}.", "key_terms": [feature]}
    plan.assigned[number - 1] = [fact]
    plan.data["visible_features"] = [feature]
    assert _count(fact["text"]) == limit
    assert _count(fallback._approved_fact_line(plan, number, move)) <= 12


def test_plain_fact_fits():
    plan = make_plan("c\u00e2y", [])
    fact = " ".join(["xanh"] * _plot_fact_words(plan.data)) + "."
    plan.assigned[0] = [{"text": fact}]
    assert fallback._approved_fact_line(plan, 1, "stay") == fact


@pytest.mark.parametrize("change", ["missing", "unnamed", "action"])
def test_invalid_obstacle_fails_at_runtime(monkeypatch, change):
    sections = dict(fallback._approved_sections())
    text = sections["flyer"]
    if change == "missing":
        text = text.replace("| rise | cloud |", "| rise | \u2013 |", 1)
    elif change == "unnamed":
        text = text.replace("bay qua m\u00e2y", "bay qua tr\u1eddi", 1)
    else:
        text = text.replace("| cross | cloud |", "| stay | cloud |", 1)
    sections["flyer"] = text
    monkeypatch.setattr(fallback, "_approved_sections", lambda: sections)
    with pytest.raises(ValueError, match="Invalid obstacle resolution"):
        fallback.approved_rows(make_plan("chim", []))
