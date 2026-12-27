"""A child brought somewhere to wait for its mother is met by her there, not in another street."""

from __future__ import annotations

from sketch2life.infrastructure.story_video.layers.families.walker.journey import told_places

_KNOWN = ("street", "crossing", "station", "park", "street_sunset")


def test_the_mother_comes_to_the_station_where_they_wait() -> None:
    said = {
        1: "Đây là chú công an thân thiện.",
        2: "Chú thấy một bé đi lạc trong công viên.",
        3: "Thế là chú dắt bé về đồn công an chờ mẹ.",
        4: "A, mẹ đến đón rồi! Chú vui vẻ vẫy tay chào bé nhé.",
    }
    where = {1: "The place crossing.", 2: "The place park.", 3: "The place station.",
             4: "The place street_sunset."}
    assert told_places(said, where, 4, known=_KNOWN)[2:] == ["station", "station"]


def test_without_waiting_the_written_place_of_the_meeting_holds() -> None:
    said = {
        1: "Chú dắt bé về đồn công an.",
        2: "A, mẹ đến đón rồi!",
    }
    where = {1: "The place station.", 2: "The place street_sunset."}
    assert told_places(said, where, 2, known=_KNOWN)[1] != "station"


def test_only_the_next_scene_stays_to_wait() -> None:
    said = {
        1: "Chú dắt bé về đồn công an chờ mẹ.",
        2: "Chú kể chuyện cho bé nghe.",
        3: "Mẹ đến đón bé ở công viên.",
    }
    where = {1: "The place station.", 2: "The place station.", 3: "The place park."}
    assert told_places(said, where, 3, known=_KNOWN)[2] == "park"
