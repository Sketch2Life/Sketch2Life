"""FEAT-101 P1: the shared Qwen worker reads pages for the knowledge service."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from sketch2life.domain.open_knowledge import SourcePage
from sketch2life.infrastructure.ai import modal_function_client
from sketch2life.infrastructure.ai.modal_open_knowledge import ModalKnowledgeExtractor

PINNED = {"id": modal_function_client.MODEL_ID, "revision": modal_function_client.MODEL_REVISION}


class Client:
    def __init__(self, **output: Any) -> None:
        self.output = {
            "model": PINNED,
            "result": {
                "schema_version": "sketch2life.parent-knowledge.v1", "page_title": "Cá sấu",
                "group_vi": "bò sát", "facts": [{"text": "x"}],
            },
            **output,
        }
        self.sent: list[tuple[str, dict]] = []

    def invoke(self, workload: str, request: dict):
        self.sent.append((workload, request))
        return SimpleNamespace(output=self.output)


def page(title: str, text: str) -> SourcePage:
    return SourcePage(title, "https://vi.wikipedia.org/wiki/x", "9", text)


def test_only_the_subject_and_trimmed_page_text_are_sent() -> None:
    client = Client()

    answer = ModalKnowledgeExtractor(client=client).extract(
        subject="cá sấu", wider=None, pages=[page("Cá sấu", "a" * 9_000), page("Bò sát", "b")]
    )

    assert answer == {"page_title": "Cá sấu", "group_vi": "bò sát", "facts": [{"text": "x"}]}
    workload, request = client.sent[0]
    assert workload == "parent.knowledge.build"
    assert request == {
        "schema_version": "sketch2life.parent-knowledge-input.v1", "subject": "cá sấu",
        "wider": "",
        "pages": [
            {"title": "Cá sấu", "text": "a" * 5_000}, {"title": "Bò sát", "text": "b"},
        ],
    }


@pytest.mark.parametrize(
    "output",
    [{"model": {"id": "other"}}, {"result": []}, {"result": {"schema_version": "v0"}}],
)
def test_an_answer_of_another_model_or_shape_is_refused(output) -> None:
    with pytest.raises(ValueError, match="KNOWLEDGE_ANSWER_INVALID"):
        ModalKnowledgeExtractor(client=Client(**output)).extract(
            subject="cá sấu", wider="bò sát", pages=[page("Cá sấu", "a")]
        )


def test_the_workload_is_one_the_client_may_call() -> None:
    assert "parent.knowledge.build" in modal_function_client._JSON_WORKERS
    assert ModalKnowledgeExtractor(client=Client()).model.startswith(
        modal_function_client.MODEL_ID
    )
