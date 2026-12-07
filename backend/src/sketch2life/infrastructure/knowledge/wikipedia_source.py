"""Pages of the Vietnamese Wikipedia for one subject name (FEAT-100 R2).

One site, plain GET requests, no cookies, and a User-Agent naming the project as Wikimedia
asks. Without a contact address nothing is requested. Page text is data for the extractor.
"""

from __future__ import annotations

import json
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Final

import httpx

from sketch2life.domain.open_knowledge import SourcePage

_LOG: Final = logging.getLogger(__name__)
_API: Final = "https://vi.wikipedia.org/w/api.php"
_MOST_PAGES: Final = 3
_MOST_BYTES: Final = 2_000_000
_MOST_TEXT: Final = 6_000
_TIMEOUT: Final = 8.0


class KnowledgeSourceError(RuntimeError):
    """The source could not be asked; the code names why."""


class WikipediaSource:
    def __init__(self, *, contact: str, client: httpx.Client | None = None) -> None:
        self._contact = contact.strip()
        self._client = client

    def pages(self, query: str) -> list[SourcePage]:
        if not self._contact:
            raise KnowledgeSourceError("KNOWLEDGE_CONTACT_MISSING")
        client = self._client or httpx.Client(timeout=_TIMEOUT)
        try:
            found = self._get(
                client, {"list": "search", "srsearch": query, "srlimit": str(_MOST_PAGES)}
            )
            try:
                titles = [str(item["title"]) for item in found["query"]["search"]]
            except (KeyError, TypeError):
                raise KnowledgeSourceError("KNOWLEDGE_SOURCE_ANSWER_INVALID") from None
            titles = titles[:_MOST_PAGES]
            if not titles:
                return []
            # FEAT-101: one wait instead of one per page.
            with ThreadPoolExecutor(max_workers=len(titles)) as together:
                found = together.map(lambda title: self._page_or_none(client, title), titles)
                return [page for page in found if page is not None]
        finally:
            if self._client is None:
                client.close()

    def _page_or_none(self, client: httpx.Client, title: str) -> SourcePage | None:
        try:
            return self._page(client, title)
        except KnowledgeSourceError as error:
            _LOG.warning("knowledge_page_skipped code=%s", error)
            return None

    def _page(self, client: httpx.Client, title: str) -> SourcePage:
        answer = self._get(
            client,
            {
                "prop": "extracts|revisions|info", "titles": title, "explaintext": "1",
                "rvprop": "ids", "inprop": "url", "redirects": "1",
            },
        )
        try:
            page = answer["query"]["pages"][0]
            text = str(page["extract"]).strip()[:_MOST_TEXT]
            found = SourcePage(
                title=str(page["title"]),
                url=str(page["fullurl"]),
                revision=str(page["revisions"][0]["revid"]),
                text=text,
            )
        except (KeyError, IndexError, TypeError):
            raise KnowledgeSourceError("KNOWLEDGE_SOURCE_ANSWER_INVALID") from None
        if not text:
            raise KnowledgeSourceError("KNOWLEDGE_SOURCE_ANSWER_INVALID")
        return found

    def _get(self, client: httpx.Client, params: dict[str, str]) -> dict[str, Any]:
        client.cookies.clear()
        try:
            with client.stream(
                "GET",
                _API,
                params={"action": "query", "format": "json", "formatversion": "2", **params},
                headers={"User-Agent": f"Sketch2Life-Knowledge/1.0 ({self._contact})"},
                follow_redirects=False,
            ) as response:
                if response.status_code != 200:
                    raise KnowledgeSourceError("KNOWLEDGE_SOURCE_REFUSED")
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > _MOST_BYTES:
                        raise KnowledgeSourceError("KNOWLEDGE_SOURCE_ANSWER_TOO_LARGE")
            value = json.loads(bytes(body))
        except (httpx.HTTPError, ValueError):
            raise KnowledgeSourceError("KNOWLEDGE_SOURCE_UNAVAILABLE") from None
        if not isinstance(value, dict):
            raise KnowledgeSourceError("KNOWLEDGE_SOURCE_ANSWER_INVALID")
        return value


__all__ = ["KnowledgeSourceError", "WikipediaSource"]
