from pathlib import Path

import pytest
from pydantic import ValidationError

from sketch2life.application.services.parent_learning_path import build_path
from sketch2life.infrastructure.lesson_library.lesson_packs import LessonPack, load_pack

PACK = (
    Path(__file__).resolve().parents[2] / "src/sketch2life/resources/lesson_packs/vi.rv3.cat.json"
)


def test_draft_is_never_available() -> None:
    pack = load_pack(PACK)
    result = build_path({pack.pack_key: pack}, lambda _: ("lesson", "version"))
    assert [len(t["lessons"]) for t in result["topics"]] == [5, 5, 5]
    assert not any(lesson["available"] for topic in result["topics"] for lesson in topic["lessons"])


def test_approval_hash_and_previous_hash() -> None:
    pack = load_pack(PACK)
    raw = pack.model_dump(mode="json")
    raw["review"].update(
        status="APPROVED",
        author="author",
        reviewer="reviewer",
        reviewed_at="2026-12-13T00:00:00Z",
        approved_sha256=pack.content_hash,
        previous_approved_sha256=["a" * 64],
    )
    approved = LessonPack.model_validate(raw)
    result = build_path(
        {approved.pack_key: approved}, lambda h: ("l", "v") if h == "a" * 64 else None
    )
    assert result["topics"][0]["lessons"][0]["lesson_id"] == "l"
    raw["content"]["title"] = "Changed"
    with pytest.raises(ValidationError):
        LessonPack.model_validate(raw)
