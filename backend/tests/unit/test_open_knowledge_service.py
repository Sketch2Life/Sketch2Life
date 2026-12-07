"""FEAT-100 R2: a card comes from the store, else from a source, else from a wider group."""

from __future__ import annotations

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker

from sketch2life.application.services.open_knowledge import OpenKnowledgeService
from sketch2life.domain.open_knowledge import RULES_VERSION, SourcePage
from sketch2life.infrastructure.knowledge.checked_card_store import SqlCheckedCardStore
from sketch2life.infrastructure.knowledge.tables import METADATA, SCHEMA

PAGE = SourcePage(
    "Cá sấu", "https://vi.wikipedia.org/wiki/x", "9",
    "Cá sấu là loài bò sát sống ở nước. Cá sấu bơi bằng cái đuôi khỏe. "
    "Cá sấu đẻ trứng trên bờ.",
)
GROUP_PAGE = SourcePage(
    "Bò sát", "https://vi.wikipedia.org/wiki/y", "4",
    "Nhiều loài bò sát có vảy trên da. Hầu hết bò sát đẻ trứng. "
    "Nhiều loài bò sát thích phơi nắng.",
)


def sentence(text: str, quote: str, kind: str, page: str, term: str, part: str = "") -> dict:
    return {
        "band": "36-71", "kind": kind, "part": part, "text": text, "key_terms": [term],
        "quote": quote, "page_title": page, "verdict": "SUPPORTED",
    }


GOOD = [
    sentence("Cá sấu sống ở nước.", "loài bò sát sống ở nước", "WHAT_IT_IS", "Cá sấu", "cá sấu"),
    sentence("Cá sấu bơi bằng đuôi.", "bơi bằng cái đuôi khỏe", "PART", "Cá sấu", "đuôi", "đuôi"),
    sentence("Cá sấu đẻ trứng.", "Cá sấu đẻ trứng trên bờ.", "USE", "Cá sấu", "trứng"),
]
GROUP = [
    sentence("Nhiều loài bò sát có vảy.", "Nhiều loài bò sát có vảy trên da.", "WHAT_IT_IS",
             "Bò sát", "vảy"),
    sentence("Hầu hết bò sát đẻ trứng.", "Hầu hết bò sát đẻ trứng.", "USE", "Bò sát", "trứng"),
    sentence("Nhiều loài bò sát thích nắng.", "Nhiều loài bò sát thích phơi nắng.", "USE",
             "Bò sát", "nắng"),
]


class Source:
    def __init__(self, pages: dict[str, list[SourcePage]], fail: bool = False) -> None:
        self.books, self.fail, self.asked = pages, fail, []

    def pages(self, query: str) -> list[SourcePage]:
        self.asked.append(query)
        if self.fail:
            raise RuntimeError("down")
        return self.books.get(query, [])


class Extractor:
    model = "model@1"

    def __init__(self, *answers) -> None:
        self.answers, self.asked = list(answers), []

    def extract(self, *, subject: str, wider: str | None, pages) -> dict:
        self.asked.append((subject, wider, [page.title for page in pages]))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def store() -> SqlCheckedCardStore:
    engine = sa.create_engine("sqlite://").execution_options(schema_translate_map={SCHEMA: None})
    METADATA.create_all(engine)
    return SqlCheckedCardStore(sessionmaker(engine))


def service(source, extractor, kept=None, **options) -> OpenKnowledgeService:
    return OpenKnowledgeService(
        source=source, extractor=extractor, store=kept or store(),
        banned=lambda _text: False, **options,
    )


def test_a_card_is_built_from_a_page_and_then_served_from_the_store() -> None:
    kept = store()
    source = Source({"cá sấu": [PAGE]})
    extractor = Extractor({"page_title": "Cá sấu", "group_vi": "bò sát", "facts": GOOD})
    first = service(source, extractor, kept).card_for("Cá Sấu", age_months=60)
    assert first is not None
    assert (first.level, first.status, first.model) == ("SUBJECT", "AI_VERIFIED", "model@1")
    assert [fact.source_revision for fact in first.facts] == ["9", "9", "9"]
    assert first.rules_version == RULES_VERSION
    again = service(Source({}, fail=True), Extractor(), kept).card_for("cá sấu", age_months=60)
    assert again == first
    assert source.asked == ["cá sấu"]


def test_too_little_on_the_subject_leads_to_the_wider_group() -> None:
    source = Source({"cá sấu": [PAGE], "bò sát": [GROUP_PAGE]})
    extractor = Extractor(
        {"page_title": "Cá sấu", "group_vi": "bò sát", "facts": GOOD[:2]},
        {"page_title": "Bò sát", "group_vi": "bò sát", "facts": GROUP},
    )
    card = service(source, extractor).card_for("cá sấu", age_months=60)
    assert (card.level, card.group_vi) == ("GROUP", "bò sát")
    assert source.asked == ["cá sấu", "bò sát"]
    assert extractor.asked[1] == ("cá sấu", "bò sát", ["Bò sát"])


@pytest.mark.parametrize(
    "answers",
    [
        ({"page_title": "", "group_vi": "", "facts": []},),
        (RuntimeError("model down"),),
        ({"nonsense": True},),
        (
            {"page_title": "Cá sấu", "group_vi": "bò sát", "facts": []},
            {"page_title": "", "group_vi": "", "facts": []},
        ),
    ],
)
def test_nothing_found_is_none_and_nothing_is_stored(answers) -> None:
    kept = store()
    source = Source({"cá sấu": [PAGE], "bò sát": [GROUP_PAGE]})
    assert service(source, Extractor(*answers), kept).card_for("cá sấu", age_months=60) is None
    assert kept.get("cá sấu") is None


def test_a_source_that_fails_or_is_missing_is_none() -> None:
    assert service(Source({}, fail=True), Extractor()).card_for("cá sấu", age_months=60) is None
    assert service(Source({}), Extractor()).card_for("cá sấu", age_months=60) is None
    assert service(None, None).card_for("cá sấu", age_months=60) is None


def test_after_the_time_allowed_the_group_is_not_tried() -> None:
    times = iter([0.0, 10.0, 70.0, 90.0])
    source = Source({"cá sấu": [PAGE], "bò sát": [GROUP_PAGE]})
    extractor = Extractor({"page_title": "Cá sấu", "group_vi": "bò sát", "facts": []})
    found = service(
        source, extractor, clock=lambda: next(times), budget_seconds=60
    ).card_for("cá sấu", age_months=60)
    assert found is None
    assert source.asked == ["cá sấu"]


def test_a_stored_card_without_enough_for_this_age_is_not_served() -> None:
    kept = store()
    older = [{**fact, "band": "108-120"} for fact in GOOD]
    service(
        Source({"cá sấu": [PAGE]}),
        Extractor({"page_title": "Cá sấu", "group_vi": "", "facts": older}),
        kept,
    ).card_for("cá sấu", age_months=110)
    assert service(None, None, kept).card_for("cá sấu", age_months=110) is not None
    assert service(None, None, kept).card_for("cá sấu", age_months=48) is None


def test_a_withdrawn_card_is_neither_served_nor_replaced() -> None:
    kept = store()
    source = Source({"cá sấu": [PAGE]})
    answer = {"page_title": "Cá sấu", "group_vi": "", "facts": GOOD}
    service(source, Extractor(answer), kept).card_for("cá sấu", age_months=60)
    kept.withdraw("cá sấu")
    assert kept.get("cá sấu") is None
    assert service(source, Extractor(), kept).card_for("cá sấu", age_months=60) is None


def test_a_store_that_fails_still_gives_the_new_card() -> None:
    class Broken:
        def get(self, key):
            raise RuntimeError("database down")

        def withdrawn(self, key):
            raise RuntimeError("database down")

        def save(self, card):
            raise RuntimeError("database down")

    answer = {"page_title": "Cá sấu", "group_vi": "", "facts": GOOD}
    card = service(
        Source({"cá sấu": [PAGE]}), Extractor(answer), Broken()
    ).card_for("cá sấu", age_months=60)
    assert card is not None


def test_two_askers_for_one_subject_build_its_card_once() -> None:
    import threading
    import time

    from sqlalchemy.pool import StaticPool

    engine = sa.create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    ).execution_options(schema_translate_map={SCHEMA: None})
    METADATA.create_all(engine)

    class Slow(Source):
        def pages(self, query: str):
            time.sleep(0.2)
            return super().pages(query)

    extractor = Extractor({"page_title": "Cá sấu", "group_vi": "bò sát", "facts": GOOD})
    shared = service(Slow({"cá sấu": [PAGE]}), extractor, SqlCheckedCardStore(sessionmaker(engine)))
    found: list = []
    askers = [
        threading.Thread(target=lambda: found.append(shared.card_for("cá sấu", age_months=60)))
        for _asker in range(2)
    ]
    for asker in askers:
        asker.start()
    for asker in askers:
        asker.join(timeout=10)

    assert len(extractor.asked) == 1
    assert len(found) == 2 and all(card is not None for card in found)
