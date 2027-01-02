"""Test the shared text rules independently of workers or providers."""

import json
import sys
from pathlib import Path

import pytest

from sketch2life.application.ports.parent_story_runs import ParentStoryRunError
from sketch2life.application.services.story_input_safety import require_worker_story_input_safe
from sketch2life.domain.story_input_safety import hard_rule_categories


@pytest.mark.parametrize(
    ("value", "categories"),
    [
        ("Mỏ vịt có màu cam lấp lánh.", ()),
        ("CÓ MÀU xanh", ()),
        ("Con vịt co màu vàng", ()),
        ("Con vịt có máu.", ("C2",)),
        ("Con vit co mau", ("C2",)),
        ("Con vịt có mau", ("C2",)),
        ("Mỏ vịt có màu cam và chân có máu.", ("C2",)),
        ("Vịt có màu vàng, bạn bắn súng.", ("C2",)),
        ("Chó bảo bạn là đồ n.g.u.", ("C1",)),
        ("Chó đi ngủ sớm.", ()),
        ("Cho mèo ngủ ngoan", ()),
        ("Meo thich ngu som", ()),
        ("Con meo noi do ngu", ("C1",)),
        ("Nhà số 12 đường Lê Lợi", ("C8",)),
    ],
)
def test_input_rules_preserve_whole_vietnamese_tokens(value, categories):
    assert hard_rule_categories(value) == categories


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("bé thích truyen ma", "C3"),
        ("bé có sung và danh nhau", "C2"),
        ("Số mẹ: 0912,345,678", "C8"),
        ("Số mẹ: 0912/345/678", "C8"),
        ("12 Lê Lợi, Quận 1", "C8"),
        ("Nhà: 12 Lê Lợi", "C8"),
    ],
)
def test_mixed_diacritics_and_separators_do_not_pass(text: str, category: str) -> None:
    assert category in hard_rule_categories(text)


@pytest.mark.parametrize("field", ["visible_features", "secondary_subjects", "primary_activity"])
def test_every_story_command_text_field_is_checked(field: str) -> None:
    value = {
        "visible_features": ["0912 345 678"],
        "secondary_subjects": [{"entity_id": "sec-1", "label": "0912 345 678"}],
        "primary_activity": {"title": "0912 345 678"},
    }[field]
    with pytest.raises(ParentStoryRunError) as refused:
        require_worker_story_input_safe({field: value})
    assert refused.value.code == "STORY_INPUT_PRIVATE_DATA"


def test_learning_notes_are_checked() -> None:
    with pytest.raises(ParentStoryRunError):
        require_worker_story_input_safe({"lesson_subject_learning_notes": "gọi 0912 345 678"})


def test_rewrite_hint_is_checked_at_worker_boundary() -> None:
    with pytest.raises(ParentStoryRunError) as refused:
        require_worker_story_input_safe({"adult_rewrite_hint": "child@example.com"})
    assert refused.value.code == "STORY_INPUT_PRIVATE_DATA"


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("giet", "C2"), ("tu tu", "C5"), ("dit", "C1"),
        ("bé có sung và giet ban", "C2"), ("bé thích tự tu", "C5"),
        ("đ.i.t m.ẹ", "C1"), ("gi\u200bết", "C2"),
        ("0912\u200b345678", "C8"), ("０９１２３４５６７８９", "C8"),
        ("Số nhà 12", "C8"), ("dia chi: so 5", "C8"),
        ("Class 3A", "C8"), ("School: Sunrise", "C8"),
        ("a [at] gmail [dot] com", "C8"), ("bit.ly/abc", "C8"),
        ("SĐT: 12345678", "C8"), ("4 ngõ này", "C8"), ("4 ngo Hoa", "C8"),
    ],
)
def test_review_coverage(text: str, category: str) -> None:
    assert category in hard_rule_categories(text)


@pytest.mark.parametrize("text", [
    "ngủ", "con meo di ngu som", "me da mua cho be qua bong do", "4 ngô này",
    "12345678", "Tên: Nguyễn Văn An", "Nguyen Van A", "sung", "chet", "ngu",
])
def test_review_harmless_and_pending_decisions_pass(text: str) -> None:
    assert hard_rule_categories(text) == ()


@pytest.mark.parametrize("text", [
    "bé ngủ ngon", "quả sung chín", "hoa súng",
    "chết mê con cá", "súng", "sung", "ngu", "chết", "chet",
    "con súng đồ chơi", "bé có súng",
    "Di cung nguoi lon", "cac ban cung choi", "lon nuoc ngot", "con cho to lon", "lon", "cac",
])
def test_ambiguous_words_remain_for_model_check(text: str) -> None:
    assert hard_rule_categories(text) == ()


@pytest.mark.parametrize(("text", "category"), [
    ("đồ ngu", "C1"), ("thằng ngu", "C1"), ("do ngu", "C1"),
    ("bắn súng", "C2"), ("ban sung", "C2"),
    ("cầm súng bắn bạn", "C2"), ("cam sung ban ban", "C2"),
    ("giết chết", "C2"), ("giet chet", "C2"),
])
def test_clear_unsafe_phrases_are_blocked(text: str, category: str) -> None:
    assert category in hard_rule_categories(text)


@pytest.mark.parametrize("text", [
    "Cánh hoa Hồng có màu đỏ.",
    "Mái nhà có màu đỏ.",
    "Bạn Sung đứng đó.",
    "Hai bạn dành nhau quả bóng.",
    "Rùa bò từ từ về phía hồ nước.",
])
def test_marked_syllables_do_not_match_different_marks(text: str) -> None:
    assert hard_rule_categories(text) == ()


@pytest.mark.parametrize(("text", "category"), [
    ("Chuyện tự tử.", "C5"),
    ("chuyen tu tu", "C5"),
    ("rua bo tu tu", "C5"),
    ("tự tu", "C5"),
    ("bắn súng", "C2"),
    ("có máu", "C2"),
    ("đánh nhau", "C2"),
])
def test_phrase_syllables_accept_exact_or_plain_forms(text: str, category: str) -> None:
    assert category in hard_rule_categories(text)


@pytest.mark.parametrize("text", ["đồ ngủ", "Bé mặc đồ ngủ."])
def test_sleepwear_is_not_read_as_the_insult(text: str) -> None:
    assert hard_rule_categories(text) == ()


@pytest.mark.parametrize("text", ["giết", "giết thời gian"])
def test_the_kill_word_stays_blocked_alone(text: str) -> None:
    assert "C2" in hard_rule_categories(text)


@pytest.mark.parametrize("text", [
    "Bắt chước tiếng xình xịch, tu tu và biết còi báo tàu đến.",
    "Gần chỗ đông người, Tàu Nhỏ kéo còi tu tu báo tàu đến.",
    "Trước khi chạy, bé kêu tu tu để mọi người biết mà tránh.",
    "Tu tu! Tàu kêu thật to để báo tàu sắp qua.",
    "Tàu sắp qua. Tu tu!",
    "Thỏ hát theo cô, cả lớp hát vang ở trường mầm non.",
])
def test_train_sound_and_an_unnamed_class_are_not_blocked(text: str) -> None:
    assert hard_rule_categories(text) == ()


@pytest.mark.parametrize(("text", "category"), [
    ("Bé kêu muốn tự tử.", "C5"),
    ("Bé kêu tự tu.", "C5"),
    ("keu tu tu", "C5"),
    ("Tàu kêu tu tu, bạn muốn tự tử.", "C5"),
    ("Bé muốn tu tu.", "C5"),
    ("Bé muốn tu tu!", "C5"),
    ("Tu tu. Bé buồn quá.", "C5"),
    ("Tự tử!", "C5"),
    ("Cả lớp Chồi ở trường mầm non.", "C8"),
    ("Cả lớp 3 tuổi ở trường mầm non.", "C8"),
    ("Cả lớp hát ở trường mầm non Hoa Sen.", "C8"),
    ("Bé học lớp chồi trường mầm non.", "C8"),
    ("Cả lớp hát ở trường mầm non, lớp Lá.", "C8"),
])
def test_real_self_harm_and_school_class_text_stays_blocked(text: str, category: str) -> None:
    assert category in hard_rule_categories(text)


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    items = value.values() if isinstance(value, dict) else value
    return [text for item in items for text in _strings(item)] if isinstance(
        value, dict | list | tuple) else []


def test_no_lesson_pack_text_or_fixed_script_line_trips_the_hard_rules() -> None:
    root = Path(__file__).resolve().parents[3]
    sys.path.append(str(root / "deployment" / "modal" / "srs_v23"))
    from story_writer.lesson_scripts import SCRIPTS

    packs = sorted((root / "backend/src/sketch2life/resources/lesson_packs").glob("*.json"))
    assert packs and SCRIPTS
    texts = [text for pack in packs for text in _strings(json.loads(pack.read_text("utf-8")))]
    for script in SCRIPTS:
        texts += [script["notes"], script["title"], *(scene[0] for scene in script["scenes"])]
    assert [text for text in texts if hard_rule_categories(text)] == []
