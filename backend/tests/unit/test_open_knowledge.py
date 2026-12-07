"""FEAT-100 R2: a looked-up sentence is kept only when code and a second check accept it."""

from __future__ import annotations

import pytest

from sketch2life.domain.open_knowledge import (
    MIN_FACTS,
    SourcePage,
    check_facts,
    facts_for_age,
)

PAGE = SourcePage(
    title="Cá sấu",
    url="https://vi.wikipedia.org/wiki/C%C3%A1_s%E1%BA%A5u",
    revision="123",
    text=(
        "Cá sấu là loài bò sát lớn sống ở nước.\nCá sấu có cái đuôi dài và khỏe để bơi. "
        "Một số loài cá sấu dài hơn 5 mét. Cá sấu đẻ trứng trên bờ. "
        "Cá sấu có bốn chân ngắn."
    ),
)


def fact(text: str, quote: str, **changes) -> dict:
    return {
        "band": "36-71", "kind": "PART", "part": "đuôi", "text": text,
        "key_terms": ["cá sấu"], "quote": quote, "page_title": "Cá sấu",
        "verdict": "SUPPORTED", **changes,
    }


def kept(*candidates: dict, group: bool = False) -> tuple[list[str], list[str]]:
    facts, refused = check_facts(candidates, [PAGE], group=group, banned=lambda t: "giết" in t)
    return [item.text for item in facts], refused


def test_a_quoted_and_supported_sentence_is_kept_with_its_source() -> None:
    facts, refused = check_facts(
        [fact("Cá sấu dùng đuôi để bơi.", "cái đuôi dài và khỏe để bơi")],
        [PAGE], group=False, banned=lambda _text: False,
    )
    assert refused == []
    assert (facts[0].source_url, facts[0].source_revision) == (PAGE.url, "123")
    assert facts[0].quote == "cái đuôi dài và khỏe để bơi"
    assert facts[0].id == "f1"


def test_a_quote_may_differ_only_in_case_and_spacing() -> None:
    texts, _ = kept(fact("Cá sấu sống ở nước.", "CÁ SẤU là loài bò sát   lớn sống ở nước."))
    assert texts == ["Cá sấu sống ở nước."]


@pytest.mark.parametrize(
    ("candidate", "reason"),
    [
        (fact("Cá sấu dùng đuôi để bơi.", "đuôi của cá sấu rất khỏe"), "QUOTE_NOT_ON_PAGE"),
        (fact("Cá sấu dùng đuôi để bơi.", "để bơi"), "QUOTE_TOO_SHORT"),
        (fact("Cá sấu dùng đuôi để bơi.", "đuôi dài và khỏe để bơi", page_title="Cá voi"),
         "PAGE_UNKNOWN"),
        (fact("Cá sấu có sáu chân.", "Cá sấu có bốn chân ngắn."), "NUMBER_NOT_IN_QUOTE"),
        (fact("Cá sấu có 6 chân.", "Cá sấu có bốn chân ngắn."), "NUMBER_NOT_IN_QUOTE"),
        (fact("Cá sấu dài hơn 5 mét.", "Một số loài cá sấu dài hơn 5 mét."), "SCOPE_LOST"),
        (fact("Tất cả cá sấu đẻ trứng.", "Cá sấu đẻ trứng trên bờ."), "SCOPE_ADDED"),
        (fact("Cá sấu đẻ trứng trên bờ.", "Cá sấu đẻ trứng trên bờ.", verdict="PARTLY"),
         "NOT_SUPPORTED"),
        (fact("Cá sấu đẻ trứng trên bờ.", "Cá sấu đẻ trứng trên bờ.", verdict=None),
         "NOT_SUPPORTED"),
        (fact("Cá sấu không đẻ trứng.", "Cá sấu đẻ trứng trên bờ."), "NEGATION_CHANGED"),
        (fact("Cá sấu biết giết mồi.", "Cá sấu đẻ trứng trên bờ."), "WORD_NOT_ALLOWED"),
        (fact("Cá sấu đẻ trứng trên bờ?", "Cá sấu đẻ trứng trên bờ."), "NOT_A_SENTENCE"),
        (fact("Cá sấu đẻ trứng. Trứng nằm trên bờ.", "Cá sấu đẻ trứng trên bờ."),
         "NOT_A_SENTENCE"),
        (fact("Cá sấu " + "rất " * 15 + "to.", "Cá sấu đẻ trứng trên bờ."), "TOO_LONG"),
        (fact("Cá sấu 鳄鱼 đẻ trứng.", "Cá sấu đẻ trứng trên bờ."), "NOT_VIETNAMESE"),
        (fact("Cá sấu đẻ trứng trên bờ.", "Cá sấu đẻ trứng trên bờ.", key_terms=["voi"]),
         "KEY_TERM_MISSING"),
        (fact("Cá sấu đẻ trứng trên bờ.", "Cá sấu đẻ trứng trên bờ.", band="0-9"),
         "SHAPE_INVALID"),
        ({"text": "Cá sấu đẻ trứng."}, "SHAPE_INVALID"),
    ],
)
def test_a_sentence_that_breaks_a_rule_is_refused(candidate: dict, reason: str) -> None:
    texts, refused = kept(candidate)
    assert (texts, refused) == ([], [reason])


def test_scope_words_carried_over_are_accepted() -> None:
    texts, _ = kept(
        fact("Một số loài cá sấu dài hơn 5 mét.", "Một số loài cá sấu dài hơn 5 mét.",
             band="108-120")
    )
    assert len(texts) == 1


def test_a_group_sentence_must_speak_of_many_not_all() -> None:
    assert kept(fact("Cá sấu đẻ trứng.", "Cá sấu đẻ trứng trên bờ."), group=True)[1] == [
        "GROUP_WITHOUT_SCOPE"
    ]
    assert kept(
        fact("Nhiều loài bò sát đẻ trứng.", "Cá sấu đẻ trứng trên bờ.",
             key_terms=["bò sát"]),
        group=True,
    )[0] == ["Nhiều loài bò sát đẻ trứng."]


def test_the_same_sentence_is_kept_once_and_ids_are_in_order() -> None:
    one = fact("Cá sấu đẻ trứng trên bờ.", "Cá sấu đẻ trứng trên bờ.")
    two = fact("Cá sấu sống ở nước.", "loài bò sát lớn sống ở nước", kind="WHAT_IT_IS", part="")
    facts, refused = check_facts([one, one, two], [PAGE], group=False, banned=lambda _t: False)
    assert [item.id for item in facts] == ["f1", "f2"]
    assert refused == ["REPEATED"]
    assert facts[1].part is None


def stored(band: str, kind: str, number: int, part: str = "") -> dict:
    texts = {
        "WHAT_IT_IS": "Cá sấu sống ở nước.", "PART": "Cá sấu dùng đuôi để bơi.",
        "USE": "Cá sấu đẻ trứng trên bờ.",
    }
    quotes = {
        "WHAT_IT_IS": "loài bò sát lớn sống ở nước", "PART": "đuôi dài và khỏe để bơi",
        "USE": "Cá sấu đẻ trứng trên bờ.",
    }
    return fact(
        texts[kind].replace(".", f" {'nhé ' * number}.").replace(" .", "."), quotes[kind],
        band=band, kind=kind, part=part or ("đuôi" if kind == "PART" else ""),
    )


def card_facts(*candidates: dict) -> list:
    return check_facts(candidates, [PAGE], group=False, banned=lambda _t: False)[0]


def test_a_child_gets_sentences_of_their_band_or_younger() -> None:
    facts = card_facts(
        stored("36-71", "WHAT_IT_IS", 0), stored("36-71", "PART", 1),
        stored("36-71", "USE", 2), stored("108-120", "PART", 3, "chân"),
    )
    young = facts_for_age(facts, age_months=48, count=5, features=[])
    assert [item.kind for item in young] == ["WHAT_IT_IS", "PART", "USE"]
    old = facts_for_age(facts, age_months=110, count=5, features=[])
    assert [item.part for item in old if item.kind == "PART"][0] == "chân"
    assert len(old) == 4


def test_what_the_drawing_shows_is_told_first() -> None:
    facts = card_facts(
        stored("36-71", "WHAT_IT_IS", 0), stored("36-71", "PART", 1, "đuôi"),
        stored("36-71", "PART", 2, "chân"), stored("36-71", "USE", 3),
    )
    chosen = facts_for_age(facts, age_months=48, count=3, features=["bốn cái chân"])
    assert [item.part for item in chosen] == [None, "chân", None]


def test_fewer_than_the_least_is_nothing() -> None:
    facts = card_facts(stored("36-71", "WHAT_IT_IS", 0), stored("36-71", "USE", 1))
    assert MIN_FACTS == 3
    assert facts_for_age(facts, age_months=48, count=5, features=[]) == []
