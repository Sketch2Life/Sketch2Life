"""The Parent sketch guide is read from the approved catalog (object storage), not from bundled files."""

from __future__ import annotations

from types import SimpleNamespace

from sketch2life.infrastructure.svg import parent_guide
from sketch2life.infrastructure.svg.recipe_guide import build_recipe_guide
from sketch2life.infrastructure.svg.recipe_samples import bundled_recipe_samples
from sketch2life.interfaces.http.routers import parent_ai


def _catalog_item(topic_key: str) -> dict:
    sample = next(s for s in bundled_recipe_samples() if s.asset_request["topic_key"] == topic_key)
    local = build_recipe_guide([sample.asset_request["title_vi"], topic_key.replace("-", " ")])
    document = local.generated.document.model_dump(mode="json")
    return {
        "catalog_entry_id": "catalog-entry-1",
        "topic_key": topic_key,
        "source_sha256": sample.source_sha256,
        "guide_sha256": "a" * 64,
        "document": document,
        "guide": sample.guide,
        "license_id": "PROJECT-OWNED",
        "license_uri": "https://github.com/CaoDat-2410/Sketch2Life",
    }


def test_topic_key_comes_from_the_named_subject():
    assert parent_guide.catalog_topic_key(topic="Con mèo", intended_subject=None) == "cat"
    assert parent_guide.catalog_topic_key(topic="Chủ đề lạ hoàn toàn xyz", intended_subject=None) is None


def test_guide_is_built_from_catalog_item():
    result = parent_guide.build_parent_svg_guide_from_catalog(
        topic="Con mèo", intended_subject=None, item=_catalog_item("cat"), request_id="req-1"
    )
    assert result["reference_source"]["asset_id"] == "catalog-entry-1"
    assert result["derivation"]["engine_id"] == "sketch2life-svg-catalog"
    assert "READ_FROM_OBJECT_STORAGE" in result["quality_gates_passed"]
    assert result["path_count"] == len(result["document"]["paths"])


def test_route_reads_catalog_first_and_falls_back_with_a_log(monkeypatch):
    payload = SimpleNamespace(topic="Con mèo", intended_subject=None)
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(lesson_library_storage=object())))
    calls = []

    class Repo:
        def __init__(self, db, storage):
            pass

        def list_parent_guides(self, *, topic_key, limit):
            calls.append(topic_key)
            return {"items": [_catalog_item("cat")]}

    monkeypatch.setattr(parent_ai, "SqlSvgCatalogRepository", Repo)
    served = parent_ai._catalog_guide(request, object(), payload, "req-2")
    assert calls == ["cat"] and served["reference_source"]["asset_id"] == "catalog-entry-1"

    Repo.list_parent_guides = lambda self, *, topic_key, limit: {"items": []}
    assert parent_ai._catalog_guide(request, object(), payload, "req-3") is None

    request.app.state.lesson_library_storage = None
    assert parent_ai._catalog_guide(request, object(), payload, "req-4") is None
