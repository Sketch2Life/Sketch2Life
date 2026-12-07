"""Bundled drawing recipes are imported into the platform SVG catalog and can be browsed."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, BinaryIO

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.application.ports.object_storage import ObjectStorageFailure
from sketch2life.application.ports.svg_catalog import SvgSample
from sketch2life.domain.svg_engine import validate_guide_v3
from sketch2life.infrastructure.persistence.be1_models import AdultIdentityModel
from sketch2life.infrastructure.persistence.svg_catalog_tables import (
    SVG_CATALOG_ASSETS,
    SVG_CATALOG_GUIDE_REVISIONS,
    SVG_CATALOG_REVIEWS,
)
from sketch2life.infrastructure.svg.recipe_guide import RECIPE_DIRECTORY
from sketch2life.infrastructure.svg.recipe_samples import (
    bundled_recipe_samples,
    load_recipe_samples,
)
from sketch2life.infrastructure.svg.sanitizer import sanitize_svg_source
from sketch2life.interfaces.http.be1_runtime import get_db, get_verified_adult
from sketch2life.interfaces.http.routers.svg_catalog import get_svg_samples, router
from tests.unit.test_svg_catalog_review_routes import (
    ADMIN,
    ISSUER,
    TEACHER,
    _create_svg_sqlite_tables,
    _MemoryObjectStorage,
)

IMPORT_PATH = "/api/svg-catalog/v1/platform/sample-assets/import"
LIST_PATH = "/api/svg-catalog/v1/platform/assets"


class _SwitchableStorage(_MemoryObjectStorage):
    def __init__(self) -> None:
        super().__init__()
        self.failing = False
        self.reads = 0

    def put_object(
        self,
        key: str,
        body: BinaryIO,
        *,
        content_type: str,
        content_length: int,
        metadata: Mapping[str, str],
    ) -> None:
        if self.failing:
            raise ObjectStorageFailure("storage is down")
        super().put_object(
            key,
            body,
            content_type=content_type,
            content_length=content_length,
            metadata=metadata,
        )

    def get_object(self, key: str):
        self.reads += 1
        return super().get_object(key)


@pytest.fixture
def sample_api():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    _create_svg_sqlite_tables(engine)
    AdultIdentityModel.__table__.create(engine)
    with Session(engine) as db:
        db.add_all(
            [
                AdultIdentityModel(
                    subject=ADMIN,
                    account_id="admin-account",
                    issuer=ISSUER,
                    state="active",
                    account_role="platform_admin",
                ),
                AdultIdentityModel(
                    subject=TEACHER,
                    account_id="teacher-account",
                    issuer=ISSUER,
                    state="active",
                    account_role="teacher",
                ),
            ]
        )
        db.commit()
    principal = {"value": VerifiedPrincipal(ADMIN, ISSUER, frozenset())}
    app = FastAPI()
    storage = _SwitchableStorage()
    app.state.lesson_library_storage = storage
    app.include_router(router)

    def database():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = database
    app.dependency_overrides[get_verified_adult] = lambda: principal["value"]
    app.dependency_overrides[get_svg_samples] = lambda: bundled_recipe_samples()[:5]
    with TestClient(app) as client:
        yield client, engine, principal, storage, app
    engine.dispose()


def _count(engine: Any, table: Any) -> int:
    with Session(engine) as db:
        return int(db.scalar(select(func.count()).select_from(table)) or 0)


def test_every_bundled_recipe_converts_and_passes_sanitizer_and_guide_rules() -> None:
    samples = bundled_recipe_samples()
    assert len(samples) == len(list(RECIPE_DIRECTORY.glob("*.json"))) > 100
    assert [sample.file_name for sample in samples if sample.error_code] == []
    for sample in samples:
        assert sample.asset_request is not None and sample.guide is not None
        clean = sanitize_svg_source(sample.asset_request["source_svg"].encode("utf-8"))
        assert clean.source_sha256 == sample.source_sha256
        path_ids = [path["path_id"] for path in clean.document["paths"]]
        assert path_ids == [
            path_id for part in sample.guide["parts"] for path_id in part["path_ids"]
        ]
        validate_guide_v3(
            {
                **sample.guide,
                "source_asset_ref": "svg-source-test",
                "source_asset_version": 1,
                "source_sha256": clean.source_sha256,
            },
            source_path_ids=path_ids,
            expected_source_sha256=clean.source_sha256,
        )
    keys = {(s.asset_request["topic_key"], s.source_sha256) for s in samples if s.asset_request}
    assert len(keys) == len(samples)
    assert load_recipe_samples(RECIPE_DIRECTORY) == samples


def test_import_runs_in_batches_once_and_records_no_review(sample_api: Any) -> None:
    client, engine, _principal, _storage, _app = sample_api

    first = client.post(IMPORT_PATH, json={"limit": 3})
    assert first.status_code == 200, first.text
    assert first.json() == {
        "contract": "SvgSampleImportReceiptV1",
        "total_recipes": 5,
        "imported": 3,
        "already_present": 0,
        "remaining": 2,
        "failures": [],
    }
    second = client.post(IMPORT_PATH, json={"limit": 3}).json()
    assert (second["imported"], second["already_present"], second["remaining"]) == (2, 3, 0)
    third = client.post(IMPORT_PATH, json={}).json()
    assert (third["imported"], third["already_present"], third["remaining"]) == (0, 5, 0)

    assert _count(engine, SVG_CATALOG_ASSETS) == 5
    assert _count(engine, SVG_CATALOG_GUIDE_REVISIONS) == 5
    assert _count(engine, SVG_CATALOG_REVIEWS) == 0
    with Session(engine) as db:
        assert set(db.scalars(select(SVG_CATALOG_ASSETS.c.created_by))) == {
            "system:drawing-recipes"
        }
        assert set(db.scalars(select(SVG_CATALOG_GUIDE_REVISIONS.c.authored_by))) == {
            "system:drawing-recipes"
        }


def test_import_adds_only_the_guide_when_an_earlier_run_stopped_halfway(sample_api: Any) -> None:
    client, engine, _principal, _storage, _app = sample_api
    sample = bundled_recipe_samples()[0]
    created = client.post(
        LIST_PATH,
        json=sample.asset_request,
    )
    assert created.status_code == 201, created.text

    result = client.post(IMPORT_PATH, json={"limit": 25}).json()

    assert (result["imported"], result["already_present"], result["remaining"]) == (5, 0, 0)
    assert _count(engine, SVG_CATALOG_ASSETS) == 5
    assert _count(engine, SVG_CATALOG_GUIDE_REVISIONS) == 5


def test_a_bad_recipe_is_reported_and_does_not_use_up_the_batch(sample_api: Any) -> None:
    client, _engine, _principal, _storage, app = sample_api
    broken = SvgSample(file_name="broken.json", error_code="RECIPE_INVALID")
    app.dependency_overrides[get_svg_samples] = lambda: (broken, *bundled_recipe_samples()[:2])

    first = client.post(IMPORT_PATH, json={"limit": 1}).json()
    assert (first["imported"], first["remaining"]) == (1, 2)
    assert first["failures"] == [{"file_name": "broken.json", "code": "RECIPE_INVALID"}]
    client.post(IMPORT_PATH, json={"limit": 1})
    last = client.post(IMPORT_PATH, json={"limit": 1}).json()
    assert (last["imported"], last["already_present"], last["remaining"]) == (0, 2, 1)


def test_unavailable_storage_ends_the_batch_without_rows(sample_api: Any) -> None:
    client, engine, _principal, storage, _app = sample_api
    storage.failing = True

    result = client.post(IMPORT_PATH, json={"limit": 5}).json()

    assert (result["imported"], result["remaining"]) == (0, 5)
    assert [item["code"] for item in result["failures"]] == ["OBJECT_STORAGE_UNAVAILABLE"]
    assert _count(engine, SVG_CATALOG_ASSETS) == 0


def test_list_pages_and_searches_without_reading_storage_and_detail_has_document(
    sample_api: Any,
) -> None:
    client, _engine, _principal, storage, _app = sample_api
    client.post(IMPORT_PATH, json={"limit": 5})
    storage.reads = 0

    page = client.get(LIST_PATH, params={"limit": 2, "offset": 4})
    assert page.status_code == 200, page.text
    assert page.json()["total"] == 5
    assert len(page.json()["items"]) == 1
    item = page.json()["items"][0]
    assert item["document"] is None
    assert item["readiness"] == "REQUIRES_MANUAL_AUTHORING"
    assert item["review_state"] == "PENDING_REVIEW"

    by_topic = client.get(LIST_PATH, params={"q": item["topic_key"].upper()}).json()
    assert item["catalog_entry_id"] in [row["catalog_entry_id"] for row in by_topic["items"]]
    by_title = client.get(LIST_PATH, params={"q": item["title_vi"]}).json()
    assert item["catalog_entry_id"] in [row["catalog_entry_id"] for row in by_title["items"]]
    assert client.get(LIST_PATH, params={"q": "%"}).json()["total"] == 0
    assert storage.reads == 0

    detail = client.get(f"{LIST_PATH}/{item['catalog_entry_id']}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["document"]["paths"]
    assert client.get(f"{LIST_PATH}/not-an-entry").status_code == 404


@pytest.mark.parametrize(
    ("method", "path"),
    [("get", LIST_PATH), ("get", f"{LIST_PATH}/some-entry"), ("post", IMPORT_PATH)],
)
def test_other_roles_are_refused(sample_api: Any, method: str, path: str) -> None:
    client, engine, principal, _storage, _app = sample_api
    principal["value"] = VerifiedPrincipal(TEACHER, ISSUER, frozenset())

    response = client.request(method, path, json={} if method == "post" else None)

    assert response.status_code == 403, response.text
    assert _count(engine, SVG_CATALOG_ASSETS) == 0


@pytest.mark.parametrize("limit", [0, 26])
def test_import_limit_is_bounded(sample_api: Any, limit: int) -> None:
    client = sample_api[0]
    assert client.post(IMPORT_PATH, json={"limit": limit}).status_code == 422
