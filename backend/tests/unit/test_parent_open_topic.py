"""FEAT-100 R1: a typed topic gets subject cards, and the model that reads subjects is guarded."""

from __future__ import annotations

from uuid import UUID

import pytest

from sketch2life.application.services.parent_custom_topic import ParentCustomTopicService
from sketch2life.application.services.parent_subject_resolution import (
    ParentSubjectResolutionService,
)
from sketch2life.contracts.schemas.parent_topic_suggestions import ParentCustomTopicCardsV1
from sketch2life.domain.subject_kind import SAFE_CHOICES
from sketch2life.infrastructure.ai.modal_function_client import (
    MODEL_ID,
    MODEL_REVISION,
    ModalJsonFunctionResult,
)
from sketch2life.infrastructure.ai.modal_open_subject import (
    ModalSubjectReader,
    ModalTopicSuggester,
)

ID = UUID("00000000-0000-4000-8000-000000000001")


def card(name: str) -> dict:
    return {
        "title_vi": name.capitalize(), "guide_subject": name,
        "relation_to_topic_vi": "Thuộc chủ đề này.",
    }


class Suggester:
    def __init__(self, *answers) -> None:
        self.answers = list(answers)
        self.asked: list[tuple[str, list[str]]] = []

    def suggest(self, *, topic: str, excluded: list[str]) -> list[dict]:
        self.asked.append((topic, excluded))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def cards(topic: str, suggester=None, excluded=()) -> dict:
    result = ParentCustomTopicService(suggester=suggester).cards(
        draft_id=ID, request_id=ID, topic=topic, excluded_subjects=list(excluded)
    )
    ParentCustomTopicCardsV1.model_validate(result)
    return result


def test_a_model_offers_three_cards_for_a_typed_topic() -> None:
    suggester = Suggester([card("khủng long cổ dài"), card("khủng long ba sừng"), card("trứng")])
    result = cards("  Khủng   long ", suggester)
    assert result["source"] == "QWEN_DRAFT"
    assert result["topic"] == "Khủng long"
    assert result["topic_id"].startswith("custom-")
    assert [c["guide_subject"] for c in result["cards"]][0] == "khủng long cổ dài"
    assert len({c["subject_id"] for c in result["cards"]}) == 3
    assert suggester.asked == [("Khủng long", [])]


def test_cards_that_break_a_rule_or_repeat_are_left_out() -> None:
    suggester = Suggester(
        [card("khẩu súng"), card("bà ngoại"), card("con thỏ"), card("con thỏ"), card("con voi")]
    )
    result = cards("thú cưng của lớp", suggester, excluded=["Con voi"])
    assert [c["guide_subject"] for c in result["cards"]] == ["con thỏ"]


@pytest.mark.parametrize(
    "suggester", [None, Suggester(RuntimeError("down")), Suggester([]), Suggester([{"x": 1}])]
)
def test_without_a_usable_answer_the_typed_topic_is_the_card(suggester) -> None:
    result = cards("khủng long", suggester)
    assert result["source"] == "TOPIC_FALLBACK"
    assert [c["guide_subject"] for c in result["cards"]] == ["khủng long"]


def test_asking_again_without_a_model_still_offers_something() -> None:
    result = cards("khủng long", excluded=["khủng long"])
    assert [c["guide_subject"] for c in result["cards"]] == list(SAFE_CHOICES)


def test_an_unsuitable_topic_gets_safe_choices_and_no_model_call() -> None:
    suggester = Suggester()
    result = cards("súng đạn", suggester)
    assert [c["guide_subject"] for c in result["cards"]] == list(SAFE_CHOICES)
    assert suggester.asked == []
    assert "chưa phù hợp" in result["message_vi"]


class Client:
    def __init__(self, result: dict, model: dict | None = None) -> None:
        self.result = result
        self.model = model or {"id": MODEL_ID, "revision": MODEL_REVISION}
        self.sent: list[tuple[str, dict]] = []

    def invoke(self, workload: str, request_data: dict) -> ModalJsonFunctionResult:
        self.sent.append((workload, request_data))
        return ModalJsonFunctionResult(
            output={"model": self.model, "result": self.result},
            call_id="fc-1", elapsed_seconds=1.0,
        )


READING = {
    "schema_version": "sketch2life.parent-subject.v1", "kind": "REAL", "canonical_vi": "cá",
    "topic_fit": "FITS", "suggestions": [],
}


def test_the_reader_sends_only_topic_and_subject() -> None:
    client = Client(READING)
    found = ModalSubjectReader(client=client, kept={}).read(topic=None, subject="cá sấu")
    assert client.sent == [("parent.subject.resolve", {
        "schema_version": "sketch2life.parent-subject-input.v1", "topic": "", "subject": "cá sấu",
    })]
    assert found["kind"] == "REAL"


@pytest.mark.parametrize(
    "client",
    [Client(READING, model={"id": "x", "revision": "y"}), Client({"schema_version": "other"})],
)
def test_the_reader_refuses_another_model_or_shape(client) -> None:
    with pytest.raises(ValueError, match="SUBJECT_READING_INVALID"):
        ModalSubjectReader(client=client, kept={}).read(topic=None, subject="cá sấu")


def test_the_same_reading_is_asked_once() -> None:
    client = Client(READING)
    reader = ModalSubjectReader(client=client, kept={})
    reader.read(topic="Động vật", subject="Cá  sấu")
    reader.read(topic="động vật", subject="cá sấu")
    assert len(client.sent) == 1


def test_a_shortened_name_from_the_model_is_not_looked_up() -> None:
    class Short:
        def read(self, **_asked) -> dict:
            return READING  # "cá" for "cá sấu": another animal

    found = ParentSubjectResolutionService(reader=Short()).resolve(
        topic_id=None, topic=None, subject="con cá sấu"
    )
    assert found["lookup_name"] == "cá sấu"


def test_the_suggester_returns_the_worker_cards() -> None:
    client = Client({"schema_version": "sketch2life.parent-topic-subjects.v1",
                     "subjects": [card("a b")]})
    found = ModalTopicSuggester(client=client).suggest(topic="khủng long", excluded=["trứng"])
    assert found == [card("a b")]
    assert client.sent == [("parent.topic-subjects.suggest", {
        "schema_version": "sketch2life.parent-topic-subject-input.v1",
        "topic": "khủng long", "excluded_subjects": ["trứng"],
    })]


def test_both_workloads_are_dispatchable_on_the_shared_worker() -> None:
    from sketch2life.infrastructure.ai import modal_function_client as client

    for workload in ("parent.subject.resolve", "parent.topic-subjects.suggest"):
        app, function, timeout = client._JSON_WORKERS[workload]
        assert (app, function) == (client.APP_NAME, client.FUNCTION_NAME)
        assert timeout >= 600
