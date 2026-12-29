"""HTTP and authorization contract for the Parent learning path."""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import sketch2life.interfaces.http.routers.parent_learning_path as path_router
from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.infrastructure.lesson_library.lesson_packs import LessonPack, load_pack
from sketch2life.infrastructure.svg.recipe_guide import recipe_file_sha256
from sketch2life.interfaces.http.be1_runtime import get_db, get_verified_adult
from sketch2life.interfaces.http.openapi_srs_v22 import project_srs_v22_openapi
from sketch2life.interfaces.http.routers.parent_learning_path import router
from sketch2life.resources.learning_path_vi_v1 import TOPICS

Client = tuple[TestClient, SimpleNamespace]


@pytest.fixture
def client() -> Client:
    app = FastAPI()
    app.include_router(router)
    identity = SimpleNamespace(
        state="active",
        account_role="parent",
        issuer="issuer",
        account_id="00000000-0000-0000-0000-000000000001",
    )
    app.dependency_overrides[get_db] = lambda: SimpleNamespace(get=lambda *_: identity)
    app.dependency_overrides[get_verified_adult] = lambda: VerifiedPrincipal(
        subject="adult", issuer="issuer", roles=frozenset()
    )
    return TestClient(app), identity


def test_parent_receives_ordered_unavailable_drafts(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(path_router, "find_published", lambda *_: None)
    http, _ = client
    response = http.get("/api/parent/v1/learning-path")
    assert response.status_code == 200
    data = response.json()
    assert [len(topic["lessons"]) for topic in data["topics"]] == [5, 5, 5]
    for topic in data["topics"]:
        assert [lesson["order"] for lesson in topic["lessons"]] == [1, 2, 3, 4, 5]
        assert all(
            not lesson["available"] and lesson["lesson_id"] is None for lesson in topic["lessons"]
        )


@pytest.mark.parametrize("match", ["current", "previous", "unknown"])
def test_approved_published_lesson_has_ids(
    client: Client, monkeypatch: pytest.MonkeyPatch, match: str
) -> None:
    http, _ = client
    pack = load_pack(path_router.PACKS / "vi.rv3.cat.json")
    raw = pack.model_dump(mode="json")
    raw["review"].update(
        status="APPROVED",
        author="author",
        reviewer="reviewer",
        reviewed_at="2026-12-13T00:00:00Z",
        approved_sha256=pack.content_hash,
        previous_approved_sha256=["a" * 64],
    )
    approved = LessonPack.model_validate(raw)
    monkeypatch.setattr(path_router, "load_packs", lambda _: {approved.pack_key: approved})
    published = {"current": pack.content_hash, "previous": "a" * 64, "unknown": "b" * 64}
    lookup = Mock(
        side_effect=lambda _db, h: ("lesson-1", "version-1") if h == published[match] else None
    )
    monkeypatch.setattr(path_router, "find_published", lookup)
    lesson = http.get("/api/parent/v1/learning-path").json()["topics"][0]["lessons"][0]
    assert [call.args[1] for call in lookup.call_args_list] == (
        [pack.content_hash] if match == "current" else [pack.content_hash, "a" * 64]
    )
    assert lesson["topic_vi"] == pack.content.topic
    assert lesson["drawing_subject"] == pack.content.drawing_subject
    if match == "unknown":
        assert not lesson["available"]
        assert lesson["lesson_id"] is None and lesson["version_id"] is None
        return
    assert (lesson["available"], lesson["lesson_id"], lesson["version_id"]) == (
        True,
        "lesson-1",
        "version-1",
    )


@pytest.mark.parametrize(
    "role,state,issuer",
    [
        ("teacher", "active", "issuer"),
        ("parent", "inactive", "issuer"),
        ("parent", "active", "other"),
    ],
)
def test_non_parent_or_inactive_identity_is_forbidden(
    client: Client, role: str, state: str, issuer: str
) -> None:
    http, identity = client
    identity.account_role, identity.state, identity.issuer = role, state, issuer
    response = http.get("/api/parent/v1/learning-path")
    assert http.get("/api/parent/v1/learning-path/rv3.cat/guide").status_code == 403
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "PARENT_ROLE_REQUIRED"


def test_openapi_has_strict_response_contract(client: Client) -> None:
    http, _ = client
    spec = http.get("/openapi.json").json()
    operation = spec["paths"]["/api/parent/v1/learning-path"]["get"]
    assert operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/ParentLearningPathV1"
    )
    for name in ("ParentLearningPathV1", "PathTopic", "PathLesson"):
        assert spec["components"]["schemas"][name]["additionalProperties"] is False
    actual = {
        "operation": operation,
        "schemas": {
            name: spec["components"]["schemas"][name]
            for name in ("ParentLearningPathV1", "PathTopic", "PathLesson")
        },
    }
    golden = Path(__file__).parent / "golden" / "parent_learning_path_openapi.json"
    assert actual == json.loads(golden.read_text(encoding="utf-8"))
    projected = project_srs_v22_openapi(spec)["paths"]
    assert "/api/parent/v1/learning-path" in projected
    guide = "/api/parent/v1/learning-path/{pack_key}/guide"
    assert guide in projected
    assert {
        "operation": spec["paths"][guide]["get"],
        "schemas": {
            k: v for k, v in spec["components"]["schemas"].items() if k not in actual["schemas"]
        },
    } == json.loads(golden.with_name("learning_path_guide_openapi.json").read_text("utf-8"))


@pytest.mark.parametrize("subject", [s for _, _, entries in TOPICS for s, _ in entries])
def test_learning_path_uses_the_current_local_drawing(
    client: Client, monkeypatch: pytest.MonkeyPatch, subject: str
) -> None:
    http, _ = client
    catalog = Mock(return_value={"topic": subject, "guide": "catalog"})
    monkeypatch.setattr("sketch2life.interfaces.http.routers.parent_ai._catalog_guide", catalog)
    monkeypatch.setattr(path_router, "load_packs", Mock(side_effect=AssertionError))
    response = http.get(f"/api/parent/v1/learning-path/rv3.{subject}/guide")
    assert response.status_code == 200
    body = response.json()
    guide_subject = "police" if subject == "police_officer" else subject
    assert body["reference_source"]["asset_id"] == f"gallery-drawing-{guide_subject}"
    assert body["derivation"]["engine_id"] == "sketch2life-session-drawing"
    assert body["stage_count"] == 8
    catalog.assert_not_called()


def test_unknown_guide_and_portable_digest(client: Client) -> None:
    http, _ = client
    assert http.get("/api/parent/v1/learning-path/rv3.ant/guide").status_code == 404
    assert recipe_file_sha256(b"a\r\nb\r") == hashlib.sha256(b"a\nb\r").hexdigest()
