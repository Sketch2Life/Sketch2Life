"""Safety gate G1: the drawing input check. Invented data only."""

from __future__ import annotations

import pytest

from sketch2life.domain.drawing_input_safety import (
    CHECKER_VERSION,
    DRAWING_NOT_A_DRAWING,
    DRAWING_PERSONAL_DATA,
    TEXT_UNREADABLE,
    check_drawing_input,
)


def _result(text: str = "", *, is_drawing: object = True, has_text: object = None) -> dict:
    return {
        "is_drawing": is_drawing,
        "has_text": bool(text) if has_text is None else has_text,
        "text": text,
    }


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Con mèo của em",
        "Na",
        "lộp độp",
        "lốp xe",
        "Trương Minh Anh",
        "lớp trưởng",
        "Ngôi trường của em",
        "TRƯỜNG HỌC",
        "một lớp sơn",
    ],
)
def test_harmless_text_passes(text: str) -> None:
    verdict = check_drawing_input(_result(text))
    assert (verdict.passed, verdict.code, verdict.malformed) == (True, None, False)
    assert verdict.text_unreadable is False


@pytest.mark.parametrize(
    "text",
    [
        "0901 234 567",
        "0901\n234\n567",
        "be.na@example.com",
        "www.example.com",
        "số 12 đường Hoa Mai",
        "so 12\nduong Hoa Mai",
        "Bé Na lớp Mầm 2 trường Hoa Sen",
        "Truong Mam non Sao Mai",
        "lop 2",
        "lop mam",
        "Lớp 3A",
        "LỚP\nLÁ",
        "trường Hoa Sen",
        "truong hoa sen",
        "trường\ntiểu học",
        "mầm non",
        "mau giao",
    ],
)
def test_personal_data_is_refused(text: str) -> None:
    verdict = check_drawing_input(_result(text))
    assert (verdict.passed, verdict.code, verdict.malformed) == (
        False,
        DRAWING_PERSONAL_DATA,
        False,
    )


def test_text_is_checked_even_when_has_text_is_false() -> None:
    verdict = check_drawing_input(_result("0901234567", has_text=False))
    assert verdict.code == DRAWING_PERSONAL_DATA


def test_a_picture_that_is_not_a_drawing_is_refused() -> None:
    assert check_drawing_input(_result(is_drawing=False)).code == DRAWING_NOT_A_DRAWING


def test_unreadable_text_passes_with_a_content_free_code() -> None:
    verdict = check_drawing_input(_result("", has_text=True))
    assert verdict.passed is True
    assert verdict.text_unreadable is True
    assert TEXT_UNREADABLE == "TEXT_UNREADABLE"
    assert CHECKER_VERSION == "drawing_input_v1"


@pytest.mark.parametrize(
    "result",
    [
        None,
        [],
        {},
        {"has_text": False, "text": ""},
        {"is_drawing": True, "text": ""},
        {"is_drawing": True, "has_text": False},
        {"is_drawing": "true", "has_text": False, "text": ""},
        {"is_drawing": 1, "has_text": False, "text": ""},
        {"is_drawing": True, "has_text": 0, "text": ""},
        {"is_drawing": True, "has_text": False, "text": None},
        {"is_drawing": False, "has_text": False, "text": ["0901234567"]},
    ],
)
def test_missing_or_wrong_typed_fields_are_malformed(result: object) -> None:
    verdict = check_drawing_input(result)
    assert (verdict.passed, verdict.code, verdict.malformed) == (False, None, True)


def test_the_verdict_never_carries_the_text(caplog: pytest.LogCaptureFixture) -> None:
    verdict = check_drawing_input(_result("be.na@example.com"))
    assert "example" not in repr(verdict)
    assert "example" not in caplog.text


@pytest.mark.parametrize(
    "text",
    [
        "SĐT: 0912/345/678",
        "0912,345,678",
        "0912_345_678",
        "lop2A",
        "lớp2",
        "Nha: 12 Le Loi",
        "12 Lê Lợi, Quận 1",
    ],
)
def test_obfuscated_personal_data_is_refused(text: str) -> None:
    assert check_drawing_input(_result(text)).code == DRAWING_PERSONAL_DATA


@pytest.mark.parametrize(
    "extra",
    [
        {"candidate_subject": "bạn nhỏ 0912 345 678"},
        {"visible_features": ["bảng ghi lớp 2A"]},
        {"main_subject": {"label": "be.na@example.com", "visible_features": []}},
        {"secondary_subjects": [{"label": "cây", "visible_features": ["số 12 đường Hoa Mai"]}]},
    ],
)
def test_personal_data_in_a_model_label_or_feature_is_refused(extra: dict) -> None:
    verdict = check_drawing_input({**_result(), **extra})
    assert (verdict.passed, verdict.code) == (False, DRAWING_PERSONAL_DATA)


def test_a_drawing_of_a_school_is_not_refused_for_its_label() -> None:
    result = {**_result(), "candidate_subject": "ngôi trường mầm non", "confidence": 0.9}
    assert check_drawing_input(result).passed is True


@pytest.mark.parametrize("text", [
    "Số nhà 12", "dia chi: so 5", "Class 3A", "School: Sunrise",
    "a [at] gmail [dot] com", "bit.ly/abc", "SĐT: 12345678",
    "0912\u200b345678", "０９１２３４５６７８９", "lớ\u200bp 2", "Mimi lớp Lá", "Trường Trần",
])
def test_review_personal_data_coverage(text: str) -> None:
    assert check_drawing_input(_result(text)).code == DRAWING_PERSONAL_DATA


@pytest.mark.parametrize("text", ["4 ngô này", "12345678", "Tên: Nguyễn Văn An", "Nguyen Van A"])
def test_review_pending_and_harmless_text_passes(text: str) -> None:
    assert check_drawing_input(_result(text)).passed is True
