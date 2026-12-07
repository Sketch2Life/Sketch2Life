"""The optional sentences of walker2, flyer, swimmer, vehicle and static, approved 2026-12-03."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from story_writer import fallback
from story_writer.checks import _count
from story_writer.plan import STORY_KEYS
from test_story_pacing import fact_plan, lines

BEATS = ("wish", "obstacle", "try", "retry", "success")
SENTENCES = {
    "walker2": ("bé gái", (
        "{name} vui vẻ nhìn quanh khu vườn.",
        "{name} nhìn đám lá rụng đầy lối đi.",
        "Đám lá rụng không cản được {name}.",
        "{name} đi về phía bông hoa.",
        "Bông hoa khẽ đung đưa bên cạnh.",
    )),
    "flyer": ("chim", (
        "{name} mong cầu vồng sẽ hiện ra.",
        "{name} nhìn đám mây to trôi chậm.",
        "Phía trên vẫn còn một đám mây xám to.",
        "{name} bay ngang qua bầu trời rộng.",
        "Cầu vồng cong thật đẹp.",
    )),
    "swimmer": ("cá", (
        "Nước hồ trong xanh quanh {name}.",
        "Ngọn rong xanh mọc cao sát nhau.",
        "{name} nhìn đám rong xanh bên cạnh.",
        "{name} bơi chậm lại gần viên sỏi.",
        "Viên sỏi thật tròn.",
    )),
    "vehicle": ("ô tô", (
        "Con đường phía trước dài và rộng.",
        "Cành khô vừa to vừa nặng.",
        "Cành khô không cản được {name}.",
        "Sạp hàng có mái che sọc đỏ trắng.",
        "Trên sạp có nhiều trái cây.",
    )),
    "static": ("cây", (
        "Khu vườn hôm nay thật rộng và thoáng.",
        "{name} chờ trời tạnh mưa.",
        "{name} vẫn ở yên giữa khu vườn.",
        "Đám mây xám trôi dần về một bên trời.",
        "Cầu vồng cong cong trên bầu trời.",
    )),
}
PARTS = {"walker2": "tay", "flyer": "cánh", "swimmer": "vây", "vehicle": "bánh xe", "static": "lá"}


@pytest.mark.parametrize("family", SENTENCES)
def test_each_approved_sentence_is_the_last_optional_sentence_of_its_scene(family):
    templates = fallback._template_rows(fallback._approved_sections()[family], family)
    assert tuple(marked[-1] for marked, *_ in templates) == tuple(
        ("optional", sentence) for sentence in SENTENCES[family][1]
    )


def test_walker4_has_none_of_the_new_sentences():
    section = fallback._approved_sections()["walker4"]
    assert not any(sentence in section for _, sentences in SENTENCES.values() for sentence in sentences)


@pytest.mark.parametrize("family", SENTENCES)
def test_each_approved_sentence_is_spoken_when_no_fact_needs_its_place(family):
    subject, sentences = SENTENCES[family]
    plan = fact_plan(subject, "Na", "", False, None)
    plan.data["visible_features"] = [PARTS[family]]
    rows = fallback.approved_rows(plan)
    said = lines(rows)
    for sentence, row, line in zip(sentences, rows.values(), said, strict=True):
        spoken = sentence.format(name="Na")
        assert spoken in [row[key] for key in STORY_KEYS], line
        assert _count(spoken) <= 12 and _count(line) <= 23
