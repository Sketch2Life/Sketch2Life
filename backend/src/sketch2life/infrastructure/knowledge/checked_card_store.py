"""Checked cards in the database. A withdrawn card is kept and never replaced."""

from __future__ import annotations

from collections.abc import Callable

import sqlalchemy as sa
from sqlalchemy.orm import Session

from sketch2life.domain.open_knowledge import RULES_VERSION, CheckedCard
from sketch2life.infrastructure.knowledge.tables import CHECKED_CARD as CARDS

_WITHDRAWN = "WITHDRAWN"


def _row(key: str) -> sa.ColumnElement[bool]:
    return sa.and_(CARDS.c.subject_key == key, CARDS.c.rules_version == RULES_VERSION)


class SqlCheckedCardStore:
    def __init__(self, sessions: Callable[[], Session]) -> None:
        self._sessions = sessions

    def _found(self, key: str):
        with self._sessions() as session:
            return session.execute(
                sa.select(CARDS.c.status, CARDS.c.card).where(_row(key))
            ).first()

    def get(self, key: str) -> CheckedCard | None:
        found = self._found(key)
        if found is None or found.status == _WITHDRAWN:
            return None
        return CheckedCard.from_record({**found.card, "status": found.status})

    def withdrawn(self, key: str) -> bool:
        found = self._found(key)
        return found is not None and found.status == _WITHDRAWN

    def save(self, card: CheckedCard) -> None:
        values = {"status": card.status, "card": card.record()}
        with self._sessions() as session, session.begin():
            status = session.execute(
                sa.select(CARDS.c.status).where(_row(card.subject_key))
            ).scalar_one_or_none()
            if status is None:
                session.execute(
                    sa.insert(CARDS).values(
                        subject_key=card.subject_key, rules_version=card.rules_version, **values
                    )
                )
            elif status != _WITHDRAWN:
                session.execute(sa.update(CARDS).where(_row(card.subject_key)).values(**values))

    def withdraw(self, key: str) -> None:
        with self._sessions() as session, session.begin():
            session.execute(sa.update(CARDS).where(_row(key)).values(status=_WITHDRAWN))


__all__ = ["SqlCheckedCardStore"]
