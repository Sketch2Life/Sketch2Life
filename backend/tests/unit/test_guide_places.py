"""Amendment 10: the rings sit on the whole drawing, the close-up of the part is a separate picture without rings."""

from __future__ import annotations

from sketch2life.infrastructure.svg import guide_pack_library as library
from sketch2life.infrastructure.svg.guide_illustration import illustration_id


def test_every_step_circles_its_part_on_the_whole_drawing_and_has_a_close_up_without_rings() -> None:
    for subject in library.subject_ids_with_pack():
        learning = library.build_learning(subject)
        assert learning is not None
        for step in learning["steps"]:
            where = (subject, step["step_index"])
            assert step["photo"]["photo_id"] == illustration_id(subject), where
            assert step["photo"]["marks"], where
            assert 1 <= len(step["photo"]["marks"]) <= 8, where
            assert step["closeup"] and step["closeup"]["photo_id"].startswith("gem_") and step["closeup"]["marks"] == [], where
            assert not step["photo"].get("focus"), where


def test_the_cat_ears_are_two_rings_with_one_name() -> None:
    learning = library.build_learning("cat")
    ears = next(step for step in learning["steps"] if step["term_vi"] == "tai")
    labels = [mark["label"] for mark in ears["photo"]["marks"]]
    assert labels == ["tai", "tai"]
    assert ears["tour"] == []  # one part: the step's own voice tells it


def test_a_head_tours_its_parts_and_every_stop_reuses_a_recorded_clip() -> None:
    learning = library.build_learning("cat")
    head = next(step for step in learning["steps"] if step["term_vi"] == "đầu")
    assert [stop["label"] for stop in head["tour"]][0] == "đầu" and len(head["tour"]) >= 3
    assert {mark["label"] for mark in head["photo"]["marks"]} == {stop["label"] for stop in head["tour"]}
    own = {clip["clip_id"] for clip in library.all_clips("cat")}
    assert all(stop["clip"]["clip_id"] in own for stop in head["tour"])


def test_a_teacher_can_ring_the_whole_drawing_and_keep_their_own_close_up() -> None:
    custom = {"steps": [{"step_index": 3, "photo": {"photo_id": "ill_cat", "marks": [{"label": "tai trái", "note": "", "x": 0.2, "y": 0.1, "w": 0.2, "h": 0.2}]},
                         "closeup": {"photo_id": "gem_cat_03"}}], "uploads": {}}
    learning = library.build_learning("cat", custom)
    step = learning["steps"][2]
    assert [mark["label"] for mark in step["photo"]["marks"]] == ["tai trái"]
    assert step["closeup"]["photo_id"] == "gem_cat_03"


def test_an_older_draft_with_rings_on_its_own_picture_keeps_that_single_picture() -> None:
    custom = {"steps": [{"step_index": 3, "photo": {"photo_id": "gem_cat_03", "marks": [{"label": "tai", "note": "", "x": 0.2, "y": 0.1, "w": 0.2, "h": 0.2}]}}], "uploads": {}}
    step = library.build_learning("cat", custom)["steps"][2]
    assert step["photo"]["photo_id"] == "gem_cat_03" and step["closeup"] is None
