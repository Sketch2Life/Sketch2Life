"""FEAT-100 R2: lookups go to one site, name the project and send nothing but the subject."""

from __future__ import annotations

import threading

import httpx
import pytest

from sketch2life.infrastructure.knowledge.wikipedia_source import (
    KnowledgeSourceError,
    WikipediaSource,
)

CONTACT = "https://example.org/sketch2life"


def site(requests: list[httpx.Request], **answers) -> httpx.Client:
    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        params = request.url.params
        if params.get("list") == "search":
            return answers.get("search") or httpx.Response(200, json={
                "query": {"search": [{"title": "Cá sấu"}, {"title": "Cá sấu hoa cà"}]}
            })
        title = params["titles"]
        return answers.get("page") or httpx.Response(200, json={"query": {"pages": [{
            "title": title, "extract": f"{title} là loài bò sát. " * 600,
            "fullurl": "https://vi.wikipedia.org/wiki/x",
            "revisions": [{"revid": 77}],
        }]}})

    return httpx.Client(transport=httpx.MockTransport(handle))


def test_pages_come_with_title_link_revision_and_a_bounded_text() -> None:
    requests: list[httpx.Request] = []
    pages = WikipediaSource(contact=CONTACT, client=site(requests)).pages("cá sấu")
    assert [page.title for page in pages] == ["Cá sấu", "Cá sấu hoa cà"]
    assert pages[0].revision == "77"
    assert len(pages[0].text) <= 6_000
    assert {request.url.host for request in requests} == {"vi.wikipedia.org"}
    assert all(request.url.scheme == "https" for request in requests)


def test_only_the_subject_is_sent_and_the_project_is_named() -> None:
    requests: list[httpx.Request] = []
    WikipediaSource(contact=CONTACT, client=site(requests)).pages("cá sấu")
    assert requests[0].url.params["srsearch"] == "cá sấu"
    for request in requests:
        assert request.headers["user-agent"] == f"Sketch2Life-Knowledge/1.0 ({CONTACT})"
        assert request.method == "GET" and not request.content
        assert "cookie" not in request.headers and "authorization" not in request.headers


def test_without_a_contact_nothing_is_requested() -> None:
    requests: list[httpx.Request] = []
    with pytest.raises(KnowledgeSourceError, match="KNOWLEDGE_CONTACT_MISSING"):
        WikipediaSource(contact="  ", client=site(requests)).pages("cá sấu")
    assert requests == []


@pytest.mark.parametrize(
    "answers",
    [
        {"search": httpx.Response(429)},
        {"search": httpx.Response(302, headers={"location": "https://evil.example/"})},
        {"search": httpx.Response(200, text="no json")},
        {"search": httpx.Response(200, json={"query": {}})},
        {"page": httpx.Response(500)},
        {"page": httpx.Response(200, content=b"x" * 3_000_000)},
    ],
)
def test_a_refusal_or_odd_answer_gives_no_page(answers: dict) -> None:
    requests: list[httpx.Request] = []
    source = WikipediaSource(contact=CONTACT, client=site(requests, **answers))
    try:
        assert source.pages("cá sấu") == []
    except KnowledgeSourceError:
        pass
    assert {request.url.host for request in requests} <= {"vi.wikipedia.org"}


def test_the_pages_are_fetched_at_the_same_time_and_kept_in_search_order() -> None:
    both = threading.Barrier(2, timeout=3)

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("list") == "search":
            return httpx.Response(200, json={
                "query": {"search": [{"title": "Một"}, {"title": "Hai"}]}
            })
        both.wait()  # breaks when the second page is only asked for after the first answer
        title = request.url.params["titles"]
        return httpx.Response(200, json={"query": {"pages": [{
            "title": title, "extract": "Chữ.", "fullurl": "https://vi.wikipedia.org/wiki/x",
            "revisions": [{"revid": 1}],
        }]}})

    client = httpx.Client(transport=httpx.MockTransport(handle))

    pages = WikipediaSource(contact=CONTACT, client=client).pages("số")

    assert [page.title for page in pages] == ["Một", "Hai"]
