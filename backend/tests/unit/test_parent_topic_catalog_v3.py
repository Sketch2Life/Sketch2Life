"""FEAT-113: the Parent app offers exactly three topics and twenty-one subjects."""

from __future__ import annotations

from uuid import UUID

import pytest

from sketch2life.application.services.parent_topic_suggestions import (
    ParentTopicSuggestionService,
)
from sketch2life.resources.parent_topic_catalog_vi_v3 import CATALOG_REVISION, TOPICS

DRAFT = UUID("3492fab9-6973-420b-88f1-c7f14c1d4e4e")
REQUEST = UUID("70878657-899c-4758-bae2-9e4f856f4aab")


def test_exactly_three_topics_with_five_subjects_each() -> None:
    assert [t["topic_id"] for t in TOPICS] == ["animals", "transport", "professions"]
    assert all(len(t["subjects"]) == 7 for t in TOPICS)
    ids = [s[0] for t in TOPICS for s in t["subjects"]]
    assert len(ids) == len(set(ids)) == 21
    assert CATALOG_REVISION.endswith("v3")


def test_the_topic_card_set_is_the_fixed_three() -> None:
    result = ParentTopicSuggestionService().topic_set(
        draft_id=DRAFT,
        request_id=REQUEST,
        selected_topic_ids=("animals", "transport", "professions"),
        set_id="pts_" + "a" * 24,
    )
    assert [c["topic_id"] for c in result["cards"]] == ["animals", "transport", "professions"]


@pytest.mark.parametrize("topic", TOPICS, ids=lambda t: t["topic_id"])
def test_a_topic_lists_all_its_five_subjects(topic) -> None:
    service = ParentTopicSuggestionService()
    ids = service.catalog_subject_ids(topic["topic_id"])
    result = service.drawing_subject_set(
        draft_id=DRAFT,
        request_id=REQUEST,
        topic_id=topic["topic_id"],
        topic=topic["title_vi"],
        selected_subject_ids=ids,
        set_id="pds_" + "b" * 24,
    )
    assert result["generation_source"] == "CURATED_CATALOG"
    assert [c["subject_id"] for c in result["cards"]] == list(ids)


def test_an_old_topic_is_no_longer_offered() -> None:
    service = ParentTopicSuggestionService()
    assert not service.is_catalog_topic_id("nature")
    assert not service.is_catalog_topic_id("ocean")
    assert service.is_catalog_topic_id("professions")
