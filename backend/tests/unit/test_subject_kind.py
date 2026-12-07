"""FEAT-100 R0: what a typed subject is, as far as rules can tell without a model."""

from __future__ import annotations

import pytest

from sketch2life.domain.subject_kind import SAFE_CHOICES, SubjectKind, by_rules


@pytest.mark.parametrize(
    "subject",
    [
        "khẩu súng", "súng nước", "con dao găm", "quả bom", "điếu thuốc lá", "chai rượu",
        "lon bia", "bia", "người chết", "đánh nhau", "ma quỷ", "sung",
    ],
)
def test_an_unsuitable_subject_is_named_before_any_model_runs(subject: str) -> None:
    assert by_rules(subject) is SubjectKind.UNSUITABLE


@pytest.mark.parametrize(
    "subject",
    ["hoa súng", "bông súng", "quả sung", "cây sung", "con tê giác", "bia đá", "sừng hươu",
     "con chim sẻ", "ông mặt trời", "chị ong", "chú chó", "bác sĩ", "cá heo"],
)
def test_ordinary_subjects_are_left_to_the_catalog_or_the_model(subject: str) -> None:
    assert by_rules(subject) is None


@pytest.mark.parametrize(
    "subject",
    ["bà ngoại", "mẹ", "bố của con", "bé và mẹ", "gia đình", "nhà của con", "em trai",
     "cô giáo của em", "bé Na", "anh Tí Nị"],
)
def test_a_person_or_home_is_never_looked_up(subject: str) -> None:
    assert by_rules(subject) is SubjectKind.PERSON


@pytest.mark.parametrize("subject", ["cái đó", "con này", "không biết", "gì đó", "123", "??"])
def test_words_that_name_nothing_are_unclear(subject: str) -> None:
    assert by_rules(subject) is SubjectKind.UNCLEAR


@pytest.mark.parametrize(
    "subject",
    ["con rồng", "kỳ lân", "nàng tiên", "siêu nhân", "con quái vật ba đầu", "đũa phép",
     "Doraemon", "người ngoài hành tinh"],
)
def test_made_up_subjects_are_known_as_such(subject: str) -> None:
    assert by_rules(subject) is SubjectKind.IMAGINARY


def test_the_safe_choices_are_themselves_allowed() -> None:
    assert len(SAFE_CHOICES) == 3
    assert all(by_rules(choice) is None for choice in SAFE_CHOICES)
