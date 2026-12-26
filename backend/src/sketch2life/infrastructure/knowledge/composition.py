"""The facts of pipeline stories, composed from settings (FEAT-101).

An approved knowledge card comes first. Without a contact address nothing is looked up: other
stories then teach what the drawing shows, plus looked-up cards already stored.
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.orm import Session

from sketch2life.application.services.open_knowledge import OpenKnowledgeService
from sketch2life.application.services.story_knowledge import StoryKnowledge
from sketch2life.application.video_pipeline.story_timeline import has_banned_word
from sketch2life.infrastructure.ai.modal_open_knowledge import ModalKnowledgeExtractor
from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.knowledge.card_repository import KnowledgeCardRepository
from sketch2life.infrastructure.knowledge.checked_card_store import SqlCheckedCardStore
from sketch2life.infrastructure.knowledge.wikipedia_source import WikipediaSource

# One reading call may wait for a cold model; the service's budget only limits further steps.
_CALL_WAIT_SECONDS = 600


def compose_story_knowledge(
    settings: Settings, sessions: Callable[[], Session]
) -> StoryKnowledge:
    contact = settings.knowledge_contact.strip()
    service = OpenKnowledgeService(
        source=WikipediaSource(contact=contact) if contact else None,
        extractor=ModalKnowledgeExtractor(wait_seconds=_CALL_WAIT_SECONDS) if contact else None,
        store=SqlCheckedCardStore(sessions),
        banned=has_banned_word,
        budget_seconds=settings.knowledge_budget_seconds,
    )
    return StoryKnowledge(service, KnowledgeCardRepository())


__all__ = ["compose_story_knowledge"]
