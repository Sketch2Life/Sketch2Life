"""A scene whose words put the subject inside a room of the story is shown in that room."""

from __future__ import annotations

from sketch2life.application.video_pipeline.told_rooms import in_told_rooms, told_room


def _scene(place: str, narration: str) -> dict:
    return {
        "setting_en": f"The place {place}.", "narration": narration,
        "direction": {"background_en": place, "props": []},
    }


def _story() -> dict:
    return {"subject": "giáo viên", "scenes": [
        _scene("garden_path", "Đây là cô giáo hiền. Hôm nay, cô đi hái một bông hoa mang tới lớp."),
        _scene("garden_path", "Khi lên lớp, cô giáo cầm quyển sách để kể chuyện cho cả lớp."),
        _scene("yellow_flower", "A, hoa vàng đẹp quá! Cô nhẹ nhàng cúi xuống hái một bông."),
        _scene("classroom", "Sau đó, cô cắm hoa vào lọ thật đẹp."),
        _scene("classroom", "Cô giáo làm việc ở trường mầm non."),
    ]}


def test_a_scene_told_in_class_is_shown_in_the_classroom_on_arriving_there() -> None:
    story = _story()
    for number, scene in enumerate(story["scenes"], start=1):
        scene["scene_index"] = number

    shown = in_told_rooms(story)

    places = [scene["direction"]["background_en"] for scene in shown["scenes"]]
    assert places == ["garden_path", "yellow_flower", "classroom", "classroom", "classroom"]
    assert [scene["scene_index"] for scene in shown["scenes"]] == [1, 2, 3, 4, 5]
    assert shown["scenes"][2]["narration"] == story["scenes"][1]["narration"]
    assert shown["scenes"][2]["setting_en"] == "The place classroom."
    assert shown["scenes"][2]["direction"]["props"] == []
    assert story["scenes"][1]["direction"]["background_en"] == "garden_path"  # not changed in place


def test_a_room_the_story_never_shows_is_not_taken() -> None:
    story = _story()
    for scene in story["scenes"][3:]:
        scene["direction"]["background_en"] = "garden_path"

    assert in_told_rooms(story) is story


def test_a_flower_brought_to_class_does_not_move_the_scene() -> None:
    assert told_room("Hôm nay, cô đi hái một bông hoa mang tới lớp.") is None
    assert told_room("Khi lên lớp, cô giáo cầm quyển sách.") == "classroom"
    assert told_room("Bác đầu bếp nấu canh trong bếp.") == "kitchen"


def test_a_story_without_directions_is_left_as_it_is() -> None:
    story = {"scenes": [{"narration": "Khi lên lớp, cô kể chuyện."}]}

    assert in_told_rooms(story) is story
    assert in_told_rooms({}) == {}
