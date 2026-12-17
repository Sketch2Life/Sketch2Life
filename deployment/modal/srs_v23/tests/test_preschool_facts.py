"""Offline preschool drafting and five-scene plot contracts."""

import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest

WORKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKER))

import learning_story as ls
from story_writer import plan
from story_writer.kinds import _subject_kind

RESOURCES = WORKER.parents[2] / "backend/src/sketch2life/resources"
PACKS = sorted(p for p in (RESOURCES / "lesson_packs").iterdir() if p.suffix == ".json")
NOTES = "Đây là con mèo. Mèo có hai tai. Mèo kêu meo meo. Mèo sống trong nhà."


def request(plot: bool, age: int = 48) -> dict[str, Any]:
    return {
        "child_age_months": age, "visible_features": [], "confirmed_subject": "con mèo",
        "lesson_subject_learning_notes": NOTES,
        "learning": {"fact_source": "LESSON", "fact_count": 4, "plot": plot,
                     "max_words": 23, "scene_count": 5, "facts": []},
    }


def facts(notes: str = NOTES) -> list[dict[str, Any]]:
    lines = [line.strip() + "." for line in re.split(r"[.!?…\n]+", notes) if line.strip()]
    result = []
    for kind, text in zip(ls._KINDS, lines, strict=True):
        term = "tai" if "tai" in text else ls._words(text)[-1]
        result.append({"id": kind, "kind": kind, "text": text, "key_terms": [term],
                       "part": term if kind == "PART" else None})
    return result


@pytest.mark.parametrize("path", PACKS, ids=[p.stem for p in PACKS])
def test_pack_plot(path: Path) -> None:
    content = json.loads(path.read_text("utf-8"))["content"]
    notes = content["subject_learning_notes"]
    data = request(True)
    data.update(confirmed_subject=content["drawing_subject"], lesson_subject_learning_notes=notes)
    expected = facts(notes)
    assert plan._plot_facts(data, expected) == expected
    data["learning"].update(direction=True, scene_seconds=7, interest_tags=[], motion_hints=[], setting="")
    data.update(topic=content["topic"], lesson_direction=content["script_direction"])

    def model(system: str, prompt: str, schema: dict[str, Any], tokens: int) -> str:
        if "facts" in schema["properties"]:
            return json.dumps({"facts": expected})
        if "doubtful" in schema["properties"]:
            return '{"doubtful":[]}'
        return "{broken"  # Exercise the offline story fallback with all four assigned facts.

    _, block = ls.generate_learning_story(data, model)
    assert [(f["kind"], f["text"]) for f in block["facts"]] == [
        (f["kind"], f["text"]) for f in expected
    ]


@pytest.mark.parametrize("plot", [False, True])
@pytest.mark.parametrize("bad", ["chạy 60 km/h", "sống năm năm", "quang hợp", "missing", "repeat"])
def test_retry(plot: bool, bad: str) -> None:
    data = request(plot)
    prompts = []

    def generate(system: str, prompt: str, schema: dict[str, Any], tokens: int) -> str:
        if "doubtful" in schema["properties"]:
            return '{"doubtful":[]}'
        prompts.append(prompt)
        draft = facts()
        if len(prompts) == 1:
            if bad == "missing":
                draft = draft[:2]
            elif bad == "repeat":
                draft[-1]["kind"] = "USE"
            else:
                draft[-1].update(text=f"Mèo {bad}.", key_terms=["Mèo"])
        return json.dumps({"facts": draft})

    result = ls._draft_facts(data, data["learning"], generate)
    assert len(prompts) == 2
    assert all("exactly 4" in p and "PLACE" in p and NOTES in p for p in prompts)
    assert [f["kind"] for f in result] == ["WHAT_IT_IS", "PART", "USE", "PLACE"]
    assert result[1]["text"] == "Mèo có hai tai."


def test_preschool_vocabulary() -> None:
    rules = json.loads((RESOURCES / "preschool_content_vi.json").read_text("utf-8"))
    assert all(ls._preschool_text(t) for t in rules["pass"])
    assert not any(ls._preschool_text(t) for t in rules["block"] + rules["science"])
    assert _subject_kind("bác sĩ") == "person"
    assert not ls._person_subject("xe cứu hỏa")


@pytest.mark.parametrize("age,expected", [(48, 4), (72, 5)])
def test_free_drawing(age: int, expected: int) -> None:
    data = request(False, age)
    block = data["learning"]
    block.update(fact_source="AI_DRAFT", fact_count=5)
    draft = facts()[:3]
    for part in ("râu", "đuôi"):
        draft.append({"kind": "PART", "text": f"Mèo có {part}.", "part": part, "key_terms": [part]})

    def generate(system: str, prompt: str, schema: dict[str, Any], tokens: int) -> str:
        assert "PLACE" not in prompt
        return json.dumps({"facts": draft, "doubtful": []})

    assert len(ls._draft_facts(data, block, generate)) == expected


def test_older_and_mismatched_lessons() -> None:
    data = request(True, 72)
    assert "two or three" in ls._facts_prompt(data, data["learning"])
    assert len(plan._plot_facts(data, facts())) <= 3
    data = request(True)
    data["confirmed_subject"] = "con chó"
    assert plan._plot_input(data)["_lesson_mismatch"]
