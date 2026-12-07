"""The shared Qwen worker as writer and checker of knowledge sentences (FEAT-101 P1).

Only the subject name and public page text leave the backend.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

from sketch2life.domain.open_knowledge import SourcePage
from sketch2life.infrastructure.ai.modal_function_client import (
    MODEL_ID,
    MODEL_REVISION,
    ModalJsonFunctionClient,
)

WORKLOAD: Final = "parent.knowledge.build"
MOST_PAGE_TEXT: Final = 5_000  # three pages stay inside the staged-input limit
_PINNED: Final = {"id": MODEL_ID, "revision": MODEL_REVISION}


class ModalKnowledgeExtractor:
    model: Final = f"{MODEL_ID}@{MODEL_REVISION}"

    def __init__(self, *, client: Any | None = None, wait_seconds: int | None = None) -> None:
        self._client = client or ModalJsonFunctionClient(timeout_seconds=wait_seconds)

    def extract(
        self, *, subject: str, wider: str | None, pages: Sequence[SourcePage]
    ) -> Mapping[str, Any]:
        output = self._client.invoke(
            WORKLOAD,
            {
                "schema_version": "sketch2life.parent-knowledge-input.v1",
                "subject": subject,
                "wider": wider or "",
                "pages": [
                    {"title": page.title, "text": page.text[:MOST_PAGE_TEXT]} for page in pages
                ],
            },
        ).output
        result = output.get("result")
        if (
            output.get("model") != _PINNED
            or not isinstance(result, Mapping)
            or result.get("schema_version") != "sketch2life.parent-knowledge.v1"
            or not isinstance(result.get("facts"), list)
        ):
            raise ValueError("KNOWLEDGE_ANSWER_INVALID")
        return {
            "page_title": str(result.get("page_title") or ""),
            "group_vi": str(result.get("group_vi") or ""),
            "facts": list(result["facts"]),
        }


__all__ = ["ModalKnowledgeExtractor"]
