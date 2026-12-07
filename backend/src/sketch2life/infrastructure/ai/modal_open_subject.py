"""The shared Qwen worker as reader of typed subjects and suggester for typed topics (FEAT-100).

Only the generic topic and subject text leave the backend.
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from typing import Any, Final

from sketch2life.infrastructure.ai.modal_function_client import (
    MODEL_ID,
    MODEL_REVISION,
    ModalJsonFunctionClient,
)

_KEPT: Final[dict[tuple[str, str], dict[str, Any]]] = {}  # per process; readings are cheap
_MOST_KEPT: Final = 512
_PINNED: Final = {"id": MODEL_ID, "revision": MODEL_REVISION}


def _result(client: Any, workload: str, request: dict[str, Any], schema: str) -> dict[str, Any]:
    output = client.invoke(workload, request).output
    result = output.get("result")
    if (
        output.get("model") != _PINNED
        or not isinstance(result, Mapping)
        or result.get("schema_version") != schema
    ):
        raise ValueError("SUBJECT_READING_INVALID")
    return dict(result)


def _key(text: str) -> str:
    return " ".join(text.split()).casefold()


class ModalSubjectReader:
    def __init__(
        self,
        *,
        client: Any | None = None,
        wait_seconds: int | None = None,
        kept: MutableMapping[tuple[str, str], dict[str, Any]] | None = None,
    ) -> None:
        self._client = client or ModalJsonFunctionClient(timeout_seconds=wait_seconds)
        self._kept = _KEPT if kept is None else kept

    def read(self, *, topic: str | None, subject: str) -> dict[str, Any]:
        key = (_key(topic or ""), _key(subject))
        if key not in self._kept:
            found = _result(
                self._client,
                "parent.subject.resolve",
                {
                    "schema_version": "sketch2life.parent-subject-input.v1",
                    "topic": topic or "",
                    "subject": subject,
                },
                "sketch2life.parent-subject.v1",
            )
            while len(self._kept) >= _MOST_KEPT:
                self._kept.pop(next(iter(self._kept)))
            self._kept[key] = found
        return dict(self._kept[key])


class ModalTopicSuggester:
    def __init__(self, *, client: Any | None = None, wait_seconds: int | None = None) -> None:
        self._client = client or ModalJsonFunctionClient(timeout_seconds=wait_seconds)

    def suggest(self, *, topic: str, excluded: list[str]) -> list[Mapping[str, Any]]:
        found = _result(
            self._client,
            "parent.topic-subjects.suggest",
            {
                "schema_version": "sketch2life.parent-topic-subject-input.v1",
                "topic": topic,
                "excluded_subjects": excluded,
            },
            "sketch2life.parent-topic-subjects.v1",
        )
        return list(found["subjects"])


__all__ = ["ModalSubjectReader", "ModalTopicSuggester"]
