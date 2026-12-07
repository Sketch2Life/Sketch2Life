"""Parent topic and subject cards: the repository picks the batch, the service renders it.

Cards for a typed topic outside the catalog are drafted elsewhere (``test_parent_open_topic``).
"""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from sketch2life.application.services.parent_topic_suggestions import (
    CATALOG_REVISION,
    TOPICS,
    ParentTopicSuggestionService,
)
from sketch2life.infrastructure.persistence.parent_models import (
    ParentTopicRotationReceiptModel,
    ParentTopicRotationStateModel,
)
from sketch2life.infrastructure.persistence.parent_topic_rotation_repository import (
    SqlParentTopicRotationRepository,
)

DRAFT_ID = UUID("82ea8c04-8f1d-4b7d-b707-6cb1cf395f78")


class _RotationSession:
    """One account's rotation rows in memory: enough of a session for ``allocate``."""

    def __init__(self) -> None:
        self.states: dict[tuple[str, str], ParentTopicRotationStateModel] = {}
        self.receipts: dict[UUID, ParentTopicRotationReceiptModel] = {}

    def execute(self, *_args: object) -> None:
        return None

    def scalar(self, statement):
        entity = statement.column_descriptions[0]["entity"]
        values = set(statement.compile().params.values())
        if entity is ParentTopicRotationReceiptModel:
            return next((row for key, row in self.receipts.items() if key in values), None)
        return next((row for key, row in self.states.items() if set(key) <= values), None)

    def add(self, row) -> None:
        if isinstance(row, ParentTopicRotationReceiptModel):
            self.receipts[row.request_id] = row
        else:
            self.states[(row.rotation_kind, row.scope_id)] = row

    def flush(self) -> None:
        return None


def _allocate(session, candidates, *, kind="SUBJECT", scope="animals", request_id=None,
              fingerprint="00" * 32, excluded=frozenset()):
    return SqlParentTopicRotationRepository(session).allocate(
        account_id="account-1",
        request_id=request_id or uuid4(),
        draft_id=DRAFT_ID,
        rotation_kind=kind,
        scope_id=scope,
        catalog_revision=CATALOG_REVISION,
        candidate_ids=candidates,
        request_fingerprint=fingerprint,
        excluded_ids=excluded,
    )


def test_topic_cards_render_exactly_the_allocated_batch_and_replay_unchanged() -> None:
    service = ParentTopicSuggestionService()
    session = _RotationSession()
    candidates = tuple(row["topic_id"] for row in TOPICS)
    request_id = uuid4()
    first = _allocate(session, candidates, kind="TOPIC", scope="all-topics", request_id=request_id)
    replay = _allocate(session, candidates, kind="TOPIC", scope="all-topics", request_id=request_id)
    following = _allocate(session, candidates, kind="TOPIC", scope="all-topics")

    def render(allocation):
        return service.topic_set(
            draft_id=DRAFT_ID,
            request_id=allocation.request_id,
            selected_topic_ids=allocation.selected_ids,
            set_id=allocation.set_id,
        )

    assert replay.replayed is True
    assert render(first) == render(replay)
    assert [card["topic_id"] for card in render(first)["cards"]] == list(first.selected_ids)
    assert len(set(first.selected_ids)) == 3
    assert following.set_id != first.set_id
    assert not set(following.selected_ids) & set(first.selected_ids)


def test_catalog_subject_cards_are_exactly_three_and_topic_scoped() -> None:
    service = ParentTopicSuggestionService()
    subject_ids = service.catalog_subject_ids("animals")

    result = service.drawing_subject_set(
        draft_id=DRAFT_ID,
        request_id=uuid4(),
        topic_id="animals",
        topic="Động vật",
        selected_subject_ids=subject_ids[:3],
        set_id="pds_" + "a" * 24,
    )

    assert result["generation_source"] == "CURATED_CATALOG"
    assert result["review_required"] is True
    assert result["topic_id"] == "animals"
    assert [card["subject_id"] for card in result["cards"]] == list(subject_ids[:3])


def test_catalog_subject_refresh_shows_every_subject_once_before_a_new_cycle() -> None:
    session = _RotationSession()
    subject_ids = ParentTopicSuggestionService().catalog_subject_ids("animals")

    batches = [_allocate(session, subject_ids) for _ in range(len(subject_ids) // 3)]
    shown = [subject for batch in batches for subject in batch.selected_ids]
    next_cycle = _allocate(session, subject_ids)

    assert sorted(shown) == sorted(subject_ids)
    assert {batch.cycle_number for batch in batches} == {1}
    assert next_cycle.cycle_number == 2
    assert len(set(next_cycle.selected_ids)) == 3


def test_excluded_subjects_are_named_by_card_title_or_guide_subject() -> None:
    service = ParentTopicSuggestionService()
    result = service.drawing_subject_set(
        draft_id=DRAFT_ID,
        request_id=uuid4(),
        topic_id="animals",
        topic="Động vật",
        selected_subject_ids=service.catalog_subject_ids("animals")[:3],
        set_id="pds_" + "a" * 24,
    )
    first, second = result["cards"][:2]

    assert service.excluded_subject_ids(
        "animals", (first["title_vi"], f" {second['guide_subject'].upper()} ", "không có")
    ) == {first["subject_id"], second["subject_id"]}


def test_a_refresh_shows_no_excluded_subject_while_three_others_exist() -> None:
    session = _RotationSession()
    subject_ids = ParentTopicSuggestionService().catalog_subject_ids("animals")
    excluded = frozenset(subject_ids[:6])

    batches = [_allocate(session, subject_ids, excluded=excluded) for _ in range(4)]

    assert all(set(batch.selected_ids) == set(subject_ids[6:]) for batch in batches)


def test_a_refresh_passes_over_excluded_subjects_without_losing_the_others() -> None:
    session = _RotationSession()
    subject_ids = ParentTopicSuggestionService().catalog_subject_ids("animals")
    first = _allocate(session, subject_ids)
    second = _allocate(session, subject_ids, excluded=frozenset(first.selected_ids))
    seen = frozenset(first.selected_ids) | frozenset(second.selected_ids)
    third = _allocate(session, subject_ids, excluded=seen)

    assert seen | set(third.selected_ids) == set(subject_ids)


def test_when_fewer_than_three_subjects_remain_they_come_first_in_a_full_batch() -> None:
    session = _RotationSession()
    subject_ids = ParentTopicSuggestionService().catalog_subject_ids("animals")

    batch = _allocate(session, subject_ids, excluded=frozenset(subject_ids[1:]))

    assert batch.selected_ids[0] == subject_ids[0]
    assert len(set(batch.selected_ids)) == 3


def test_a_reused_rotation_request_with_another_input_is_refused() -> None:
    session = _RotationSession()
    subject_ids = ParentTopicSuggestionService().catalog_subject_ids("animals")
    request_id = uuid4()
    _allocate(session, subject_ids, request_id=request_id)

    with pytest.raises(ValueError, match="PARENT_TOPIC_ROTATION_IDEMPOTENCY_CONFLICT"):
        _allocate(session, subject_ids, request_id=request_id, fingerprint="11" * 32)


def test_unknown_custom_topic_gets_no_catalog_cards() -> None:
    result = ParentTopicSuggestionService().drawing_subject_set(
        draft_id=DRAFT_ID,
        request_id=uuid4(),
        topic_id="custom",
        topic="  Khủng long  ",
    )

    assert result["generation_source"] == "CUSTOM_INPUT_REQUIRED"
    assert result["review_required"] is True
    assert result["topic"] == "Khủng long"
    assert result["topic_id"].startswith("custom-")
    assert result["cards"] == []


@pytest.mark.parametrize(
    ("pick", "set_id", "code"),
    [
        (lambda ids: ids[:2], "pds_" + "a" * 24, "PARENT_TOPIC_ROTATION_SELECTION_INVALID"),
        (
            lambda ids: (ids[0], ids[0], ids[1]),
            "pds_" + "a" * 24,
            "PARENT_TOPIC_ROTATION_SELECTION_INVALID",
        ),
        (
            lambda ids: (*ids[:2], "not-in-catalog"),
            "pds_" + "a" * 24,
            "PARENT_TOPIC_ROTATION_CATALOG_MISMATCH",
        ),
        (lambda ids: ids[:3], None, "PARENT_TOPIC_ROTATION_SET_ID_REQUIRED"),
    ],
)
def test_a_catalog_batch_that_the_repository_could_not_have_made_is_refused(
    pick, set_id: str | None, code: str
) -> None:
    service = ParentTopicSuggestionService()

    with pytest.raises(ValueError, match=code):
        service.drawing_subject_set(
            draft_id=DRAFT_ID,
            request_id=uuid4(),
            topic_id="animals",
            topic="Động vật",
            selected_subject_ids=pick(service.catalog_subject_ids("animals")),
            set_id=set_id,
        )
