import json
from importlib.resources import files

import pytest

from sketch2life.domain.learning_script import (
    _is_person,
    count_limit,
)
from sketch2life.domain.preschool_content import check_fact_text, check_lesson_notes

CASES = json.loads(
    files("sketch2life.resources").joinpath("preschool_content_vi.json").read_text(encoding="utf-8")
)
NOTES = "Đây là mèo. Mèo có hai tai. Mèo kêu meo meo. Mèo sống trong nhà."


@pytest.mark.parametrize("text", CASES["pass"])
def test_allowed(text: str) -> None:
    assert not check_fact_text(text)


@pytest.mark.parametrize("text", CASES["block"])
def test_blocked(text: str) -> None:
    assert check_fact_text(text)


def test_pack_slots_and_youngest_count_limit() -> None:
    assert check_lesson_notes(NOTES) == []
    assert check_lesson_notes(NOTES.rsplit(". ", 1)[0]) == ["IDEA_COUNT"]
    assert check_lesson_notes(NOTES + " Mèo thích ngủ.") == ["IDEA_COUNT"]
    assert check_lesson_notes(NOTES.replace("hai", "sáu")) == ["COUNT_ABOVE_FIVE"]
    assert count_limit(48) == 5 and count_limit(71) == 10
    assert check_lesson_notes(NOTES.replace("hai", "2")) == ["DIGIT"]
    assert check_lesson_notes(NOTES.replace("hai", "km/h")) == ["UNIT_ABBREVIATION"]
    assert check_lesson_notes(NOTES.replace("hai", "tế bào")) == ["SCIENCE_TERM"]
    assert check_lesson_notes(NOTES.replace("hai", "hai " * 8)) == ["IDEA_TOO_LONG"]


def test_occupation_phrases_do_not_turn_vehicles_into_people() -> None:
    for name in (
        "bác sĩ", "cô giáo", "thầy giáo", "công an", "cảnh sát", "lính cứu hỏa", "đầu bếp",
    ):
        assert _is_person(name)
    assert not _is_person("xe cứu hỏa")
    assert not _is_person("xe cảnh sát")
