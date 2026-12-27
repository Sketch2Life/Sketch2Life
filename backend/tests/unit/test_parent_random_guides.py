"""The Parent topic and subject cards are drawn from the system's guides (FEAT-113, amendment 17)."""

from __future__ import annotations

import uuid

import pytest

from sketch2life.application.services.parent_topic_suggestions import ParentTopicSuggestionService, pick_three
from sketch2life.infrastructure.svg import guide_customization_store as store
from sketch2life.infrastructure.svg import guide_subject_store as subjects


@pytest.fixture(autouse=True)
def _guide_sources():
    """The HTTP layer hands the guide library and store to the application service; register
    them as the app does."""

    pytest.importorskip("fastapi")
    import sketch2life.interfaces.http.routers.parent_topic_suggestions  # noqa: F401


@pytest.fixture()
def guides(tmp_path, monkeypatch):
    monkeypatch.setenv(store.CUSTOM_DIRECTORY_ENV, str(tmp_path))
    return tmp_path


def _approved(name, *, topic_id=None, topic_name=None, scope="PLATFORM"):
    made = subjects.new_subject(owner="t1", name=name, topic_id=topic_id, topic_name=topic_name, scope=scope,
                                organization_id="s1" if scope == "SCHOOL" else None, picture_id=None,
                                steps=[[[[0, 0], [50, 50]]]])
    subjects.save_subject({**made, "status": "IN_REVIEW"})
    return subjects.approve_subject({**made, "status": "IN_REVIEW"}, "boss")


def test_without_guides_added_by_admins_the_pool_is_the_three_curated_topics(guides) -> None:
    assert set(ParentTopicSuggestionService().topic_ids()) == {"animals", "transport", "professions"}


def test_an_approved_topic_and_subject_join_the_pool_with_parent_safe_ids(guides) -> None:
    done = _approved("Con rùa", topic_name="Bò sát")
    service = ParentTopicSuggestionService()
    topic = done["topic_id"].replace("_", "-")
    assert topic in service.topic_ids()
    assert service.catalog_subject_ids(topic) == (done["subject_id"].replace("_", "-"),)


def test_a_subject_approved_into_a_curated_topic_is_offered_with_its_cards(guides) -> None:
    done = _approved("Con rùa", topic_id="animals")
    service = ParentTopicSuggestionService()
    assert done["subject_id"].replace("_", "-") in service.catalog_subject_ids("animals")
    ids = service.catalog_subject_ids("animals")
    result = service.drawing_subject_set(draft_id=uuid.uuid4(), request_id=uuid.uuid4(), topic_id="animals", topic="Động vật",
                                         selected_subject_ids=(ids[0], ids[1], done["subject_id"].replace("_", "-")),
                                         set_id="pds_" + "b" * 24)
    turtle = next(c for c in result["cards"] if c["title_vi"] == "Con rùa")
    assert turtle["guide_subject"] == "Con rùa" and turtle["relation_to_topic_vi"] is None


def test_a_school_subject_and_an_unapproved_one_stay_out(guides) -> None:
    _approved("Cây đàn", topic_id="animals", scope="SCHOOL")
    draft = subjects.new_subject(owner="t1", name="Con gấu", topic_id="animals", topic_name=None, scope="PLATFORM",
                                 organization_id=None, picture_id=None, steps=[[[[0, 0], [50, 50]]]])
    assert len(ParentTopicSuggestionService().catalog_subject_ids("animals")) == 5 and draft["status"] == "DRAFT"


def test_three_are_picked_the_same_for_one_request_and_new_for_another() -> None:
    pool = tuple(f"s{i}" for i in range(9))
    assert pick_three(pool, "a") == pick_three(pool, "a") and len(set(pick_three(pool, "a"))) == 3
    assert len({pick_three(pool, str(i)) for i in range(20)}) > 3


def test_subjects_already_seen_are_left_out_while_enough_remain() -> None:
    pool = tuple(f"s{i}" for i in range(7))
    for seed in range(30):
        assert not set(pick_three(pool, str(seed), frozenset({"s0", "s1", "s2", "s3"}))) & {"s0", "s1", "s2", "s3"}
    assert len(pick_three(pool, "x", frozenset(pool))) == 3


def test_a_curated_subject_without_a_voiced_guide_is_never_offered(guides) -> None:
    """Six subjects are parked (amendment 5): offering one gives the plain old guide with no photos, clips or voice."""

    from sketch2life.infrastructure.svg.guide_pack_library import subject_ids_with_pack

    voiced = set(subject_ids_with_pack())
    service = ParentTopicSuggestionService()
    offered = {s.replace("-", "_") for topic in service.topic_ids() for s in service.catalog_subject_ids(topic)}
    assert offered, "the pool must not be empty"
    assert offered <= voiced, sorted(offered - voiced)
    assert len(service.catalog_subject_ids("animals")) >= 3
