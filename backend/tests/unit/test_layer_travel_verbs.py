import pytest

from sketch2life.domain.layer_scene import Beat
from sketch2life.infrastructure.story_video.layers.scene.verbs import (
    ENGINE_VERBS,
    PACES,
    pace_of,
    travel_spans,
)


@pytest.mark.parametrize(("text", "pace"), [
    ("Chú Na đi bộ nhẹ nhàng.", "stroll"),
    ("Chú Na đi dạo quanh vườn.", "stroll"),
    ("Chú Na đi bộ tiếp tục.", "walk"),
    ("Chú chó Na đi bộ đến gần hoa.", "walk"),
    ("Chú Na đi bộ nhanh hơn.", "run"),
    ("Chú chó chạy về phía trước.", "run"),
    ("The dog walks to the flowers.", "walk"),
    ("The dog runs fast.", "run"),
    ("Cá bơi chậm quanh hồ.", "stroll"),
    ("Na đi ra đường bên vườn.", "walk"),
    ("Chó đi tới bãi cỏ.", "walk"),
    ("Na đi thật cẩn thận.", "stroll"),
    ("Na đi thật nhanh.", "run"),
    ("Na đi chậm qua cầu.", "stroll"),
    ("Na bước ra sân.", "walk"),
    ("Na đi theo con đường nhỏ.", "walk"),
    ("Na đi lên đồi.", "walk"),
])
def test_a_travel_verb_is_heard_with_its_pace(text, pace):
    assert pace_of(text) == pace


@pytest.mark.parametrize("text", [
    "Chú Na đứng yên nhìn quanh.",
    "Chú Na dừng lại thở nhẹ.",
    "Chú Na vẫy đuôi chào tạm biệt.",
    "Chú chó Na muốn đi dạo trong vườn.",
    "Chú Na đã đi dạo vui vẻ.",
    "Chim bay lên cao.",
    "Con bò có bốn chân.",
    "Bé thấy máy bay trên trời.",
    "Na đã đến bên bông hoa vàng.",
    "Ăn đi nào.",
])
def test_words_without_travel_are_not_a_travel_verb(text):
    assert pace_of(text) is None


def test_the_subject_travels_only_while_a_travel_verb_is_spoken():
    beats = (
        Beat("Chú Na đi bộ nhẹ nhàng.", 200, 2400),
        Beat("Chú Na đứng yên nhìn quanh.", 2600, 5000),
        Beat("Chú Na đi bộ nhanh hơn.", 5200, 7000),
    )
    assert travel_spans(beats) == ((200, 2400, "stroll"), (5200, 7000, "run"))


def test_a_clause_that_teaches_a_part_is_no_travel():
    beats = (Beat("Chó chạy bằng bốn chân.", 0, 3000, "PART", "chân"),)
    assert travel_spans(beats) == ()


def test_a_fact_that_points_at_no_part_does_not_stop_the_travel_it_tells():
    beats = (Beat("Chó đi tới bãi cỏ.", 200, 2200, "USE", None),)
    assert travel_spans(beats) == ((200, 2200, "walk"),)


def test_a_travel_clause_beside_a_pointed_part_keeps_the_time_the_part_leaves_it():
    beats = (
        Beat("Na đi ra đường bên vườn.", 200, 2300),
        Beat("Na hướng chiếc mũi đen về trước.", 2500, 4300, "PART", "mũi"),
    )
    assert travel_spans(beats) == ((200, 2100, "walk"),)  # it stands 400 ms before the part


def test_the_engine_names_its_verbs_in_one_list_for_the_writer():
    assert set(ENGINE_VERBS) == {"travel", "in_place", "not_shown"}
    assert "đi bộ" in ENGINE_VERBS["travel"] and "chạy" in ENGINE_VERBS["travel"]
    assert "bay lên" not in ENGINE_VERBS["travel"]
    assert "vẫy đuôi" in ENGINE_VERBS["in_place"]
    assert not set(ENGINE_VERBS["travel"]) & set(ENGINE_VERBS["not_shown"])
    assert list(PACES) == ["stroll", "walk", "run"]
    assert PACES["stroll"][0] < PACES["walk"][0] < PACES["run"][0]
