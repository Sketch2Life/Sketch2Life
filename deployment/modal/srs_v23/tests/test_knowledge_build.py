"""FEAT-101 P1: sentences with quotes from given pages, then a second check of each."""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path
from typing import Any

import pytest

MODAL_DIR = Path(__file__).resolve().parents[1]
if str(MODAL_DIR) not in sys.path:
    sys.path.insert(0, str(MODAL_DIR))

import contracts  # noqa: E402
import knowledge_build  # noqa: E402

PAGES = [
    {"title": "Cá sấu", "text": "Cá sấu là loài bò sát sống ở nước. Cá sấu đẻ trứng."},
    {"title": "Bò sát", "text": "Nhiều loài bò sát có vảy."},
]


def asked(**changes: Any) -> dict[str, Any]:
    return {
        "schema_version": knowledge_build.INPUT_SCHEMA,
        "subject": "cá sấu",
        "wider": "",
        "pages": PAGES,
        **changes,
    }


def fact(text: str = "Cá sấu đẻ trứng.", page: str = "Cá sấu") -> dict[str, Any]:
    return {
        "band": "36-71", "kind": "USE", "part": "", "text": text, "key_terms": ["trứng"],
        "quote": "Cá sấu đẻ trứng.", "page_title": page,
    }


class Model:
    def __init__(self, *answers: Any) -> None:
        self.answers = [a if isinstance(a, str) else json.dumps(a) for a in answers]
        self.calls: list[tuple[str, str, dict, int]] = []

    def __call__(self, system: str, prompt: str, schema: dict, length: int) -> str:
        self.calls.append((system, prompt, schema, length))
        return self.answers.pop(0)


def drafted(*facts: dict, page: str = "Cá sấu", group: str = "bò sát") -> dict[str, Any]:
    return {"page_title": page, "group_vi": group, "facts": list(facts)}


def verdicts(*values: str) -> dict[str, Any]:
    return {"verdicts": [{"number": n, "verdict": v} for n, v in enumerate(values, start=1)]}


def test_each_sentence_carries_the_verdict_of_the_second_check() -> None:
    model = Model(
        drafted(fact(), fact("Cá sấu biết bay.")),
        verdicts("SUPPORTED", "NOT_SUPPORTED"),
    )

    result = knowledge_build.read(asked(), model)

    assert result["schema_version"] == knowledge_build.RESULT_SCHEMA
    assert (result["page_title"], result["group_vi"]) == ("Cá sấu", "bò sát")
    assert [item["verdict"] for item in result["facts"]] == ["SUPPORTED", "NOT_SUPPORTED"]
    assert result["facts"][0]["quote"] == "Cá sấu đẻ trứng."


def test_the_check_is_a_separate_request_that_sees_only_sentences_and_quotes() -> None:
    model = Model(drafted(fact()), verdicts("SUPPORTED"))

    knowledge_build.read(asked(), model)

    writer, checker = model.calls
    assert writer[0] != checker[0]
    assert "Cá sấu là loài bò sát sống ở nước" in writer[1]
    assert "Cá sấu là loài bò sát sống ở nước" not in checker[1]
    assert "Cá sấu đẻ trứng." in checker[1]


def test_the_answer_shape_only_allows_the_given_pages() -> None:
    model = Model(drafted(fact()), verdicts("SUPPORTED"))

    knowledge_build.read(asked(), model)

    schema = model.calls[0][2]
    assert schema["properties"]["page_title"]["enum"] == ["Cá sấu", "Bò sát", ""]
    item = schema["properties"]["facts"]["items"]
    assert item["properties"]["page_title"]["enum"] == ["Cá sấu", "Bò sát"]
    assert item["additionalProperties"] is False


def test_no_fitting_page_means_no_sentence_and_no_second_request() -> None:
    model = Model(drafted(fact(), page=""))

    result = knowledge_build.read(asked(), model)

    assert result["facts"] == [] and len(model.calls) == 1


def test_a_sentence_without_a_verdict_is_not_supported() -> None:
    model = Model(drafted(fact(), fact("Cá sấu bơi.")), verdicts("SUPPORTED"))

    result = knowledge_build.read(asked(), model)

    assert [item["verdict"] for item in result["facts"]] == ["SUPPORTED", "NOT_SUPPORTED"]


def test_a_wider_group_asks_for_sentences_that_say_how_many() -> None:
    model = Model(drafted(fact(page="Bò sát"), page="Bò sát"), verdicts("SUPPORTED"))

    knowledge_build.read(asked(wider="bò sát"), model)

    assert "Nhiều" in model.calls[0][1] and "bò sát" in model.calls[0][1]


@pytest.mark.parametrize(
    "changes",
    [
        {"subject": "a"},
        {"subject": "gọi 0912 345 678"},
        {"wider": 3},
        {"pages": []},
        {"pages": PAGES * 2},
        {"pages": [{"title": "x", "text": ""}]},
        {"pages": [{"title": "x", "text": "y" * 6001}]},
        {"pages": [{"title": "x", "text": "y", "url": "z"}]},
        {"pages": [PAGES[0], PAGES[0]]},
        {"schema_version": "other"},
        {"extra": 1},
    ],
)
def test_other_requests_are_refused(changes) -> None:
    with pytest.raises(ValueError, match="MODAL_INPUT_NOT_ALLOWED"):
        knowledge_build.read(asked(**changes), Model())


@pytest.mark.parametrize(
    "answers",
    [
        ("not json",),
        ({"page_title": "Khác", "group_vi": "", "facts": []},),
        (drafted({"text": "thiếu"}),),
        (drafted(fact()), {"verdicts": [{"number": "1", "verdict": "SUPPORTED"}]}),
        (drafted(fact()), "[]"),
    ],
)
def test_an_answer_of_another_shape_is_refused(answers) -> None:
    with pytest.raises(ValueError, match="KNOWLEDGE_ANSWER_INVALID"):
        knowledge_build.read(asked(), Model(*answers))


def test_the_shared_worker_answers_the_workload() -> None:
    source = (MODAL_DIR / "language_audio_app.py").read_text(encoding="utf-8")
    routes = next(
        node for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == "_shared_qwen_routes"
    )

    assert '"parent.knowledge.build": build_parent_knowledge' in ast.get_source_segment(
        source, routes
    )
    assert 'add_local_file(str(_knowledge_file), "/root/knowledge_build.py")' in source
    assert "parent.knowledge.build" in contracts.L4_WORKLOADS
    registry = json.loads((MODAL_DIR / "workloads.json").read_text(encoding="utf-8"))
    entry = next(w for w in registry["workloads"] if w["id"] == "parent.knowledge.build")
    assert entry["enabled"] is False
