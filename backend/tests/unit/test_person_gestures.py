"""What a person's arm does where the words say so, and what the hand holds."""

from __future__ import annotations

from sketch2life.domain.layer_scene import Beat
from sketch2life.infrastructure.story_video.layers.families.person import held
from sketch2life.infrastructure.story_video.layers.scene.gestures import (
    carried_on,
    gesture_spans,
    gestures_of,
    held_spans,
    reach_over,
    vase_kept,
    vase_scene,
)


def test_a_cook_stirs_and_a_teacher_picks_and_greets() -> None:
    assert gestures_of("Mình cùng khuấy canh nhé.", person=True) == ("stir",)
    assert gestures_of("Cô cúi xuống hái một bông.", person=True) == ("pick",)
    assert gestures_of("Cô giáo vẫy tay chào các bạn.", person=True) == ("wave",)


def test_cô_is_the_subject_not_another_relative() -> None:
    assert gestures_of("Cô hái hoa.", person=True) == ("pick",)
    assert gestures_of("Cô hái hoa.") == ()


def test_a_person_who_sets_out_to_pick_does_not_bend_for_it_yet() -> None:
    assert gestures_of("Hôm nay, cô đi hái một bông hoa mang tới lớp.", person=True) == ()
    assert gestures_of("Cô ra vườn để hái hoa.", person=True) == ()
    assert gestures_of("Cô nhẹ nhàng cúi xuống hái một bông.", person=True) == ("pick",)


def test_a_thing_doing_it_is_not_the_person() -> None:
    assert gestures_of("Gió khuấy mặt nước.", person=True) == ()


def test_animal_words_are_no_gesture_of_a_person() -> None:
    assert gestures_of("Cô nằm ngủ.", person=True) == ()


def test_person_gesture_spans_follow_the_clause() -> None:
    spans = gesture_spans([Beat("Mình cùng khuấy canh nhé.", 1000, 3000)], 5000, person=True)
    assert spans and spans[0][2] == "stir" and spans[0][0] >= 1000


def test_book_flower_and_vase_are_held_from_the_words_through_the_cut() -> None:
    book = held_spans([Beat("Cô giáo cầm quyển sách để kể chuyện.", 0, 2000)], 6000)
    assert [(start, name) for start, _end, name in book] == [(0, "has_book")]
    assert book[0][1] > 6000  # it does not fade out of the hand before the scene is cut
    flower = {name: (start, end) for start, end, name in held_spans(
        [Beat("Cô cúi xuống hái một bông.", 500, 2500)], 6000)}
    assert flower["has_flower"][0] > 500 and flower["has_flower"][1] > 6000
    vase = held_spans([Beat("Cô cắm hoa vào lọ.", 0, 2000)], 6000)
    assert vase[0][2] == "has_vase"
    assert held_spans([Beat("Hoa vàng đẹp quá!", 0, 2000)], 6000) == ()


def test_a_picked_flower_grows_in_the_ground_until_the_hand_takes_it() -> None:
    spans = {name: (start, end) for start, end, name in held_spans(
        [Beat("Cô cúi xuống hái một bông.", 500, 2500)], 6000)}
    grows, in_hand = spans["flower_grows"], spans["has_flower"]
    assert grows[0] < 0  # it stands there from the scene's first picture
    assert in_hand[0] < grows[1] <= in_hand[0] + 600  # and is gone as the hand has it


def test_one_reach_of_the_hand_is_short_however_long_the_words() -> None:
    spans = gesture_spans(
        [Beat("Cô nhẹ nhàng cúi xuống hái một bông hoa vàng thật đẹp.", 1000, 5200)], 6000,
        person=True)
    assert [name for _start, _end, name in spans] == ["pick"]
    assert spans[0][1] - spans[0][0] <= 1500


def test_a_flower_brought_in_goes_from_the_hand_into_a_vase_that_stands() -> None:
    own = (*gesture_spans([Beat("Sau đó, cô cắm hoa vào lọ thật đẹp.", 100, 2600)], 9000,
                          person=True),
           *held_spans([Beat("Sau đó, cô cắm hoa vào lọ thật đẹp.", 100, 2600)], 9000))
    spans = {name: (start, end) for start, end, name in carried_on(
        own, ["Cô nhẹ nhàng cúi xuống hái một bông."], 9000)}
    assert "has_vase" not in spans  # no vase is carried about
    assert spans["vase_stands"][0] < 0 and spans["vase_stands"][1] > 9000
    put = spans["put"]
    assert put[0] >= 1500  # it has walked in before its hand goes out
    assert spans["has_flower"][0] < 0 and put[0] < spans["has_flower"][1] <= put[1] + 500
    assert put[0] < spans["vase_full"][0] <= put[1]
    kept = {name for _s, _e, name in vase_kept((), 5000)}
    assert kept == {"vase_stands", "vase_full"}
    assert vase_scene(["Cô hái một bông.", "Cô cắm hoa vào lọ."]) == 1
    assert vase_scene(["Cô cắm hoa vào lọ."]) is None  # no flower was brought


def test_a_book_is_not_brought_to_the_picking_of_a_flower() -> None:
    own = held_spans([Beat("Cô cúi xuống hái một bông.", 3000, 5000)], 6000)
    spans = carried_on(own, ["Cô giáo cầm quyển sách để kể chuyện."], 6000)
    assert all(name != "has_book" for _start, _end, name in spans)


def test_a_person_is_up_from_a_bend_before_it_walks_on() -> None:
    spans = ((1000, 2500, "pick"), (1900, 9000, "has_flower"))
    assert reach_over(spans, 2000) == 2500.0  # the walk out waits for the bend to be over
    assert reach_over(spans, 2600) is None
    assert reach_over(((3000, 4500, "put"),), 4000) == 4500.0
    assert reach_over(((0, 3000, "wave"),), 1000) is None  # a wave goes along on the walk


def test_held_pictures_are_drawn_at_the_persons_size() -> None:
    for kind in held.KINDS:
        small, grip_small = held.picture(kind, 200)
        big, grip_big = held.picture(kind, 400)
        assert big.height > small.height > 0
        assert 0 <= grip_small[0] <= small.width and 0 <= grip_small[1] <= small.height
        assert big.getchannel("A").getbbox() is not None
