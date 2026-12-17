"""Exercise each installed pack through the production downstream adapters."""

from pathlib import Path

import pytest

from sketch2life.application.services.parent_activity_suggestions import _bounded_worker_activity
from sketch2life.contracts.schemas.lesson_library import LessonContentInputV1
from sketch2life.domain.lesson_library.model import canonical_content_hash, validate_content
from sketch2life.domain.preschool_content import check_fact_text, check_lesson_notes
from sketch2life.infrastructure.knowledge.learning_request import build_learning_request
from sketch2life.infrastructure.lesson_library.lesson_packs import load_pack
from sketch2life.infrastructure.story_teacher.story_activity import teacher_lesson_direction_text
from sketch2life.infrastructure.svg.recipe_guide import find_recipe
from sketch2life.resources.learning_path_vi_v1 import TOPICS

DIRECTORY = Path(__file__).resolve().parents[2] / "src/sketch2life/resources/lesson_packs"
FILES = sorted(p for p in DIRECTORY.iterdir() if p.suffix == ".json")
SLOTS = {
    f"rv3.{subject}": (topic, order, subject)
    for topic, _, entries in TOPICS
    for order, (subject, _) in enumerate(entries, 1)
}


def test_unique_path_slots() -> None:
    assert len(TOPICS) == len({key for key, _, _ in TOPICS}) == 3
    assert all(len(entries) == 5 for _, _, entries in TOPICS)
    assert len(SLOTS) == 15
    keys = [load_pack(path).pack_key for path in FILES]
    assert len(keys) == len(set(keys))
    assert set(keys) <= SLOTS.keys()


@pytest.mark.parametrize("path", FILES, ids=[p.stem for p in FILES])
def test_pack_inputs(path: Path) -> None:
    pack = load_pack(path)
    assert path.name == f"vi.{pack.pack_key}.json"
    assert SLOTS[pack.pack_key] == (pack.topic_key, pack.order, pack.subject_id)
    content = pack.content
    assert isinstance(content, LessonContentInputV1)
    validate_content(content.stored_dict())
    if pack.review.status == "APPROVED":
        stored = content.model_copy(update={"illustration": None}).stored_dict()
        assert pack.review.approved_sha256 == canonical_content_hash(stored)
    assert check_lesson_notes(content.subject_learning_notes) == []
    assert content.script_direction
    for line in [*content.objectives, content.script_direction]:
        assert check_fact_text(line) == []
    recipe = find_recipe([content.drawing_subject])
    assert recipe and recipe.subject_id == pack.subject_id
    for activity in content.activities:
        fields = activity.model_dump()
        bounded, clipped = _bounded_worker_activity(fields)
        assert clipped == 0
        assert bounded == {k: " ".join(v.split()) for k, v in fields.items()}
        assert len(bounded["instructions_text"]) <= 700
        context = {
            "teacher_direction": content.script_direction,
            "objectives": content.objectives,
            "activity_title": activity.title,
        }
        assert teacher_lesson_direction_text(context) == (
            f"Định hướng: {content.script_direction}\n"
            f"Mục tiêu: {'; '.join(content.objectives)}\n"
            f"Hoạt động: {activity.title}"
        )
    for pipeline in (False, True):
        request = build_learning_request(
            context={"age_months": 48},
            subject=content.drawing_subject,
            visible_features=[],
            lesson_notes=content.subject_learning_notes,
            enabled=True,
            pipeline=pipeline,
        )
        assert request and request["fact_count"] == 4 and request["fact_source"] == "LESSON"
