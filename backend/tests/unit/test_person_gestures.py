"""What a person's arm does where the words say so, and what the hand holds."""

from __future__ import annotations

from sketch2life.domain.layer_scene import Beat
from sketch2life.infrastructure.story_video.layers.families.person import held
from sketch2life.infrastructure.story_video.layers.scene.gestures import (
    gesture_spans,
    gestures_of,
    held_spans,
)


def test_a_cook_stirs_and_a_teacher_picks_and_greets() -> None:
    assert gestures_of("Mình cùng khuấy canh nhé.", person=True) == ("stir",)
    assert gestures_of("Cô cúi xuống hái một bông.", person=True) == ("pick",)
    assert gestures_of("Cô giáo vẫy tay chào các bạn.", person=True) == ("wave",)


def test_cô_is_the_subject_not_another_relative() -> None:
    assert gestures_of("Cô hái hoa.", person=True) == ("pick",)
    assert gestures_of("Cô hái hoa.") == ()


def test_a_thing_doing_it_is_not_the_person() -> None:
    assert gestures_of("Gió khuấy mặt nước.", person=True) == ()


def test_animal_words_are_no_gesture_of_a_person() -> None:
    assert gestures_of("Cô nằm ngủ.", person=True) == ()


def test_person_gesture_spans_follow_the_clause() -> None:
    spans = gesture_spans([Beat("Mình cùng khuấy canh nhé.", 1000, 3000)], 5000, person=True)
    assert spans and spans[0][2] == "stir" and spans[0][0] >= 1000


def test_book_flower_and_vase_are_held_from_the_words_to_the_scene_end() -> None:
    book = held_spans([Beat("Cô giáo cầm quyển sách để kể chuyện.", 0, 2000)], 6000)
    assert book == ((0, 6000, "has_book"),)
    flower = held_spans([Beat("Cô cúi xuống hái một bông.", 500, 2500)], 6000)
    assert flower and flower[0][2] == "has_flower" and flower[0][0] > 500
    vase = held_spans([Beat("Cô cắm hoa vào lọ.", 0, 2000)], 6000)
    assert vase[0][2] == "has_vase"
    assert held_spans([Beat("Hoa vàng đẹp quá!", 0, 2000)], 6000) == ()


def test_held_pictures_are_drawn_at_the_persons_size() -> None:
    for kind in held.KINDS:
        small, grip_small = held.picture(kind, 200)
        big, grip_big = held.picture(kind, 400)
        assert big.height > small.height > 0
        assert 0 <= grip_small[0] <= small.width and 0 <= grip_small[1] <= small.height
        assert big.getchannel("A").getbbox() is not None
