import json
from pathlib import Path

import httpx
import pytest
from backend.tools import apply_lesson_packs as tool

from sketch2life.infrastructure.lesson_library.lesson_packs import LessonPack, load_pack

PACK = (
    Path(__file__).resolve().parents[2] / "src/sketch2life/resources/lesson_packs/vi.rv3.cat.json"
)


def test_apply(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    pack = load_pack(PACK)
    raw = pack.model_dump(mode="json")
    raw["review"].update(
        status="APPROVED", author="writer", reviewer="reader",
        reviewed_at="2026-12-13T00:00:00Z", approved_sha256=pack.content_hash,
    )
    approved = LessonPack.model_validate(raw)
    draft = pack.model_copy(update={"review": pack.review.model_copy(update={"status": "DRAFT"})})
    monkeypatch.setattr(tool, "load_packs", lambda _: {"draft": draft, "approved": approved})
    calls: list[str] = []
    author, reviewer = "synthetic-author", "synthetic-reviewer"
    monkeypatch.setenv("LESSON_AUTHOR_TOKEN", author)
    monkeypatch.setenv("LESSON_REVIEWER_TOKEN", reviewer)
    row = dict(lesson_id="l", version_id="v", content_hash=pack.content_hash, visibility="PUBLIC")

    def handle(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            assert request.url.path == tool.LESSONS
            if "cursor" not in request.url.params:
                return httpx.Response(200, json={"items": [], "next_cursor": "more"})
            item = dict(row, is_published_version="publish" in calls)
            return httpx.Response(200, json={"items": [item], "next_cursor": None})
        assert request.method == "POST"
        body = json.loads(request.content)
        action = body.get("action", "create")
        assert request.headers["Idempotency-Key"] == f"{action}-{pack.content_hash}"
        token = author if action in ("create", "submit") else reviewer
        assert request.headers["Authorization"] == f"Bearer {token}"
        if action == "create":
            assert request.url.path == tool.LESSONS
            assert body == {"content": pack.content.stored_dict()}
        else:
            assert request.url.path == tool.LESSONS + "/l/actions"
            assert request.headers["If-Match"] == f'"{len(calls)}"'
            assert body["version_id"] == "v" and body["content_hash"] == pack.content_hash
            if action == "publish":
                assert body["review_id"] == "review"
        calls.append(action)
        return httpx.Response(200, json=dict(
            row, revision=len(calls), review_id="review", is_published_version=action == "publish"
        ))

    tool.main([])
    assert "would create" in capsys.readouterr().out
    args = ["--apply", "--base-url", "https://example.invalid"]
    for _ in range(2):
        tool.main(args, transport=httpx.MockTransport(handle))
    assert calls == ["create", "submit", "approve", "publish"]
    output = capsys.readouterr()
    assert "already published" in output.out
    assert all(token not in output.out + output.err for token in (author, reviewer))
