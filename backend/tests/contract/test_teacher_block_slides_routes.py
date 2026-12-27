"""HTTP contract checks for FEAT-118: guide slides for the Teacher and view-only slides for the Parent."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.interfaces.http.be1_runtime import get_db, get_verified_adult
from sketch2life.interfaces.http.routers import lesson_library as library_router
from sketch2life.interfaces.http.routers.lesson_presentations import get_presentation_service, router

BASE = "/v1/lesson-occurrences/occ-1/presentation"
PRINCIPAL = VerifiedPrincipal(subject="t-1", issuer="issuer", roles=frozenset({"teacher"}))


class Service:
    def __init__(self) -> None:
        self.reads = 0
        self.operations: list[Any] = []

    def get_presentation(self, **_kwargs: Any) -> dict[str, Any]:
        self.reads += 1
        return {}

    def create_revision(self, **kwargs: Any) -> Any:
        self.operations = kwargs["operations"]
        raise RuntimeError("stop after validation")


def _client() -> tuple[TestClient, Service]:
    app = FastAPI()
    app.include_router(router)
    service = Service()
    app.dependency_overrides[get_verified_adult] = lambda: PRINCIPAL
    app.dependency_overrides[get_presentation_service] = lambda: service
    return TestClient(app, raise_server_exceptions=False), service


def test_the_subjects_are_listed_after_the_occurrence_is_authorized() -> None:
    client, service = _client()
    body = client.get(f"{BASE}/guide-slides").json()
    assert body["contract"] == "GuideSlideSubjectsV1" and len(body["subjects"]) == 15
    assert service.reads == 1


def test_a_subject_builds_slides_for_the_chosen_age() -> None:
    client, _ = _client()
    body = client.get(f"{BASE}/guide-slides", params={"subject_id": "cat", "age_group": "5_6"}).json()
    assert body["contract"] == "GuideSlideSetV1" and body["age_group"] == "5_6"
    assert body["slides"][0]["layout"] == "TITLE"


def test_an_unknown_subject_is_404_and_a_bad_age_is_refused() -> None:
    client, _ = _client()
    assert client.get(f"{BASE}/guide-slides", params={"subject_id": "unicorn"}).status_code == 404
    assert client.get(f"{BASE}/guide-slides", params={"subject_id": "cat", "age_group": "9"}).status_code == 422


def test_the_revision_route_accepts_content_operations_and_refuses_unknown_blocks() -> None:
    client, service = _client()
    good = {"operations": [{"op": "SET_SLIDE_CONTENT", "slide_id": "s1", "layout": "VOCAB",
                            "blocks": [{"type": "VOCAB", "items": [{"term": "thú", "plain": "nhóm có lông"}]}], "notes": "n"}]}
    headers = {"Idempotency-Key": "k-1", "If-Match": '"1"'}
    client.post(f"{BASE}/revisions", json=good, headers=headers)
    assert service.operations[0]["op"] == "SET_SLIDE_CONTENT" and service.operations[0]["layout"] == "VOCAB"
    bad = {"operations": [{"op": "SET_SLIDE_CONTENT", "slide_id": "s1", "layout": "TEXT", "blocks": [{"type": "HOLOGRAM"}], "notes": ""}]}
    service.operations = []
    assert client.post(f"{BASE}/revisions", json=bad, headers={"Idempotency-Key": "k-2", "If-Match": '"1"'}).status_code in {400, 422}
    assert service.operations == []


class LibraryService:
    def get_parent_lesson(self, *, parent_principal_ref: str, lesson_id: str) -> dict[str, Any]:
        return {
            "lesson_id": lesson_id, "title": "Bài vẽ mèo", "topic": "Động vật", "drawing_subject": "con mèo",
            "objectives": ["Biết các bộ phận"], "drawing_steps_text": "", "subject_learning_notes": "",
            "script_following_allowed": False, "script_direction": None, "activities": [],
        }


def test_the_parent_gets_view_only_slides_without_teacher_notes(monkeypatch: Any) -> None:
    monkeypatch.setattr(library_router, "_parent_actor", lambda db, principal: None)
    app = FastAPI()
    app.include_router(library_router.router)
    app.dependency_overrides[get_verified_adult] = lambda: PRINCIPAL
    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[library_router.get_lesson_library_service] = lambda: LibraryService()
    body = TestClient(app).get("/api/lesson-library/v1/me/lessons/les-9/slides").json()
    assert body["contract"] == "ParentLessonSlidesV1" and body["subject_id"] == "cat"
    assert body["slides"][0]["title"] == "Bài vẽ mèo"
    assert all("notes" not in slide for slide in body["slides"])
    assert "DRAW_STEPS" in {slide["layout"] for slide in body["slides"]}
