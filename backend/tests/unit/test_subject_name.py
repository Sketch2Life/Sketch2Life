"""FEAT-100 R0: a typed subject is a catalog subject only when it is that whole name."""

from __future__ import annotations

import pytest

from sketch2life.domain.subject_name import names_it


@pytest.mark.parametrize(
    ("typed", "name"),
    [
        ("cá", "cá"),
        ("con cá", "cá"),
        ("Chiếc ô tô", "ô tô"),
        ("chiếc ô tô màu đỏ", "ô tô"),
        ("chú chó nhỏ", "chó"),
        ("cái cây", "cây"),
        ("quả cam", "cam"),
        ("cá", "con cá"),
        ("ngôi sao", "ngôi sao"),
        ("con meo", "mèo"),
        ("  Con   Mèo! ", "con mèo"),
    ],
)
def test_the_whole_name_is_the_subject(typed: str, name: str) -> None:
    assert names_it(typed, (name,))


@pytest.mark.parametrize(
    ("typed", "name"),
    [
        ("cá sấu", "cá"),
        ("con cá voi", "con cá"),
        ("con bọ ngựa", "ngựa"),
        ("con ngựa vằn", "con ngựa"),
        ("con chó sói", "chó"),
        ("con mèo máy Doraemon", "mèo"),
        ("quả cà tím", "cá"),
        ("cái ca uống nước", "cá"),
        ("con cà", "cá"),
        ("con xanh", "cây xanh"),
        ("con", "cá"),
        ("", "cá"),
    ],
)
def test_a_name_inside_other_words_is_another_subject(typed: str, name: str) -> None:
    assert not names_it(typed, (name,))
