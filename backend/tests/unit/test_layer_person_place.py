"""A person's scene is set where its script says, and the words of a job place are heard only for a
person: no other subject's place may change."""

from __future__ import annotations

import pytest

from sketch2life.domain.layer_stage import Proposal, SceneWords, plan_stages


def _places(words: tuple[SceneWords, ...], family: str | None) -> list[str]:
    stages = plan_stages(words, base_place="meadow", family=family, subject="bạn nhỏ")
    return [stage.place for stage in stages]


_ROAD_THEN_ROOM = (
    SceneWords(1, "Đây là bác sĩ.", proposed=Proposal(place="road"), directed=True),
    SceneWords(2, "Bác sĩ bước tới bên vũng nước.", proposed=Proposal(place="road"), directed=True),
    SceneWords(3, "Tới nơi rồi! Bác sĩ khám bệnh.", proposed=Proposal(place="room"), directed=True),
)


def test_a_directed_person_goes_where_the_script_says_not_where_it_was() -> None:
    assert _places(_ROAD_THEN_ROOM, "person") == ["road", "road", "room"]


def test_other_subjects_keep_the_previous_place() -> None:
    assert _places(_ROAD_THEN_ROOM, "legs")[2] == "road"


@pytest.mark.parametrize(
    ("narration", "place"),
    [
        ("Bác sĩ làm ở bệnh viện.", "room"),
        ("Đầu bếp nấu ăn trong nhà bếp.", "room"),
        ("Cô giáo đi tới lớp học.", "room"),
        ("Chú làm ở đồn công an.", "road"),
    ],
)
def test_a_job_place_is_heard_for_a_person(narration: str, place: str) -> None:
    assert _places((SceneWords(1, narration),), "person") == [place]


def test_a_job_place_is_not_heard_for_an_animal() -> None:
    assert _places((SceneWords(1, "Chú chó chạy tới bệnh viện."),), "legs") == ["meadow"]


def test_a_person_is_never_put_in_the_sky_by_a_proposal() -> None:
    words = (SceneWords(1, "Chú vẫy tay.", proposed=Proposal(place="sky"), directed=True),)
    assert _places(words, "person") != ["sky"]
