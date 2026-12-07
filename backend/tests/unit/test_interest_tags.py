"""FEAT-099 S2: an adult's interest note becomes allow-listed tags without accent or punctuation
mistakes.
"""

from __future__ import annotations

import pytest

from sketch2life.application.services.parent_activity_suggestions import interest_tags


@pytest.mark.parametrize(
    "note, tags",
    [
        ("Bé mê ô tô, xe cẩu và máy xúc.", ["vehicles"]),
        ("Con thích khủng long.", ["dinosaurs"]),
        ("Bé thích tìm hiểu vũ trụ và phi hành gia.", ["space"]),
        ("Thích đồ chơi xếp hình.", ["building"]),
        ("Bé thích đá bóng.", ["sports"]),
        ("Bé hay đi mua sắm cùng mẹ.", []),
        ("Bé thích công chúa và lâu đài.", ["stories"]),
        ("Con sợ bóng tối, không thích tiếng to.", []),
        ("Bé thích vẽ, thích hát.", ["art", "music"]),
        ("Bé thích vẽ và nhạc", ["art", "music"]),
        ("Bé thích ăn cay.", []),
        ("Bé khó tập trung lâu.", []),
    ],
)
def test_the_sample_notes_give_the_expected_tags(note: str, tags: list[str]) -> None:
    assert interest_tags(note) == tags


@pytest.mark.parametrize(
    "note, tags",
    [
        ("Thích NẤU ĂN và làm bánh!", ["cooking"]),
        ("Bé mê robot (người máy)", ["machines"]),
        ("hay ngắm mây, ngắm trăng và các ngôi sao", ["sky_and_weather"]),
        ("Bé hay hỏi vì sao trời tối.", []),
        ("Bé thích màu trắng", ["colors"]),
        ("Bé thích mưa và biển", ["water"]),
        ("Bé thích mèo nhưng sợ chó.", ["animals"]),
        ("Bé sợ chó", []),
        ("Bé không thích vẽ, chỉ thích xếp hình", ["building"]),
        ("Bé ghét côn trùng.", []),
    ],
)
def test_meaning_follows_the_accents_and_dislikes_are_not_interests(
    note: str, tags: list[str]
) -> None:
    assert interest_tags(note) == tags


@pytest.mark.parametrize(
    "note, tags",
    [
        ("be thich khung long va o to", ["vehicles", "dinosaurs"]),
        ("thich xep hinh, to mau", ["colors", "art", "building"]),
        # Without accents these short words could be several things, so they count for nothing.
        ("be di cho voi me", []),
        ("be khong thich khung long", []),
    ],
)
def test_a_note_typed_without_accents_counts_only_unambiguous_words(
    note: str, tags: list[str]
) -> None:
    assert interest_tags(note) == tags


def test_contact_details_and_a_stated_name_never_make_a_tag() -> None:
    assert interest_tags("Con tên là Hoa, email hoa@example.test") == []
