"""Owner rule: a person at work is told by the job and how one addresses them, never by a name."""

from __future__ import annotations

import pytest

from story_writer.kinds import job_title
from story_writer.pipeline import safety_fallback


@pytest.mark.parametrize(("subject", "expected"), [
    ("công an", ("chú", "Chú công an")),
    ("chú lính cứu hỏa", ("chú", "Chú lính cứu hỏa")),
    ("cô giáo", ("cô", "Cô giáo")),
    ("bác sĩ", ("bác", "Bác sĩ")),
    ("em bé", None),
    ("con voi", None),
])
def test_job_title(subject: str, expected: tuple[str, str] | None) -> None:
    assert job_title(subject) == expected


def test_template_story_of_a_job_has_no_given_name() -> None:
    story, _ = safety_fallback({"confirmed_subject": "công an", "visible_features": ["mũ", "chân", "tay"],
                                "child_age_months": 60})
    told = " ".join(scene["narration"] for scene in story["scenes"])

    assert told.startswith("Chú công an")
    assert not story.get("character_name") or story["character_name"] == "Chú"
    assert " Chú " not in told.replace(". Chú ", ". ")
    print(told)
