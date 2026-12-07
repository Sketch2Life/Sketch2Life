"""Use cases for safe SVG sources, manual guide revisions, and exact-hash review."""

from __future__ import annotations

import hashlib
import json
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

from sketch2life.application.ports.svg_catalog import (
    SvgCatalogPort,
    SvgCatalogPortError,
    SvgSanitizerPort,
)
from sketch2life.domain.svg_engine import SvgRuleError, validate_guide_v3

MAX_BULK_APPROVALS = 25


class SvgCatalogError(RuntimeError):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(code)


class SvgCatalogApplicationService:
    def __init__(self, *, catalog: SvgCatalogPort, sanitizer: SvgSanitizerPort) -> None:
        self.catalog = catalog
        self.sanitizer = sanitizer

    def create_asset(
        self,
        *,
        scope_kind: str,
        organization_id: str | None,
        actor: str,
        request: dict[str, Any],
    ) -> dict[str, Any]:
        for field in ("source_uri", "license_uri"):
            parsed = urlsplit(str(request.get(field, "")))
            if parsed.scheme != "https" or not parsed.hostname:
                raise SvgCatalogError(
                    422, "SVG_PROVENANCE_URL_INVALID", "Source and license URLs must use HTTPS"
                )
        try:
            sanitized = self.sanitizer.sanitize(str(request["source_svg"]).encode("utf-8"))
        except (KeyError, UnicodeError, ValueError) as exc:
            code = getattr(exc, "code", "SVG_SOURCE_INVALID")
            raise SvgCatalogError(
                422, str(code), "SVG source was rejected by the safe parser"
            ) from None
        return self.catalog.create_asset(
            catalog_entry_id=str(uuid4()),
            scope_kind=scope_kind,
            organization_id=organization_id,
            actor=actor,
            metadata={key: value for key, value in request.items() if key != "source_svg"},
            sanitized=sanitized,
        )

    def list_parent_guides(self, *, topic_key: str | None, limit: int) -> dict[str, Any]:
        if not 1 <= limit <= 100:
            raise SvgCatalogError(422, "INVALID_REQUEST", "limit must be between 1 and 100")
        return self.catalog.list_parent_guides(topic_key=topic_key, limit=limit)

    def list_teacher_assets(
        self,
        *,
        organization_id: str,
        actor: str,
        limit: int,
        offset: int = 0,
        query: str | None = None,
        review_state: str | None = None,
        source: str | None = None,
    ) -> dict[str, Any]:
        if not 1 <= limit <= 100 or offset < 0:
            raise SvgCatalogError(422, "INVALID_REQUEST", "limit or offset is out of range")
        return self.catalog.list_teacher_assets(
            organization_id=organization_id,
            actor=actor,
            limit=limit,
            offset=offset,
            query=query,
            review_state=review_state,
            source=source,
        )

    def get_asset_for_teacher(
        self, *, organization_id: str, actor: str, catalog_entry_id: str
    ) -> dict[str, Any]:
        return self.catalog.get_asset_for_teacher(
            organization_id=organization_id,
            actor=actor,
            catalog_entry_id=catalog_entry_id,
        )

    def list_platform_assets(
        self,
        *,
        limit: int,
        offset: int,
        query: str | None,
        review_state: str | None = None,
        source: str | None = None,
    ) -> dict[str, Any]:
        if not 1 <= limit <= 100 or offset < 0:
            raise SvgCatalogError(422, "INVALID_REQUEST", "limit or offset is out of range")
        return self.catalog.list_platform_assets(
            limit=limit, offset=offset, query=query, review_state=review_state, source=source
        )

    def get_asset_for_platform(self, *, catalog_entry_id: str) -> dict[str, Any]:
        return self.catalog.get_asset_for_platform(catalog_entry_id=catalog_entry_id)

    def get_asset_for_admin(self, *, catalog_entry_id: str) -> dict[str, Any]:
        return self.catalog.get_asset_for_admin(catalog_entry_id=catalog_entry_id)

    def create_guide_revision(
        self,
        *,
        asset_response: dict[str, Any],
        asset_record: dict[str, Any],
        actor: str,
        organization_id: str | None,
        guide: dict[str, Any],
    ) -> dict[str, Any]:
        source_ref = str(asset_response["source_asset_ref"])
        source_version = int(asset_response["source_asset_version"])
        source_hash = str(asset_record["source_sha256"])
        document = asset_response["document"]
        path_ids = [path["path_id"] for path in document["paths"]]
        if (
            guide.get("source_asset_ref") != source_ref
            or guide.get("source_asset_version") != source_version
        ):
            raise SvgCatalogError(
                422,
                "SVG_GUIDE_SOURCE_MISMATCH",
                "Guide must reference the selected source revision",
            )
        try:
            normalized = validate_guide_v3(
                guide,
                source_path_ids=path_ids,
                expected_source_sha256=source_hash,
            )
        except SvgRuleError as exc:
            raise SvgCatalogError(
                422, exc.code, "Guide does not match the canonical source paths"
            ) from None
        guide_bytes = json.dumps(
            normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return self.catalog.create_guide_revision(
            asset=asset_record,
            actor=actor,
            organization_id=organization_id,
            guide=normalized,
            guide_sha256=hashlib.sha256(guide_bytes).hexdigest(),
        )

    def decide(
        self,
        *,
        catalog_entry_id: str,
        reviewer: str,
        source_sha256: str,
        guide_sha256: str | None,
        decision: str,
        reason: str | None,
    ) -> dict[str, Any]:
        self.catalog.record_decision(
            catalog_entry_id=catalog_entry_id,
            reviewer=reviewer,
            source_sha256=source_sha256,
            guide_sha256=guide_sha256,
            decision=decision,
            reason=(reason or "").strip() or None,
        )
        return self.catalog.get_asset_for_admin(catalog_entry_id=catalog_entry_id)

    def bulk_approve(self, *, reviewer: str, items: list[dict[str, Any]]) -> dict[str, Any]:
        """Approves each item on its own; every requested item gets a result."""
        if not 1 <= len(items) <= MAX_BULK_APPROVALS:
            raise SvgCatalogError(422, "INVALID_REQUEST", "select between 1 and 25 items")
        results: list[dict[str, Any]] = []
        for item in items:
            code = None
            try:
                self.catalog.record_decision(
                    catalog_entry_id=item["catalog_entry_id"],
                    reviewer=reviewer,
                    source_sha256=item["source_sha256"],
                    guide_sha256=item.get("guide_sha256"),
                    decision="APPROVE",
                    reason=None,
                    pending_only=True,
                )
            except SvgCatalogPortError as exc:
                code = exc.code
            results.append(
                {
                    "catalog_entry_id": item["catalog_entry_id"],
                    "outcome": "APPROVED" if code is None else "FAILED",
                    "code": code,
                }
            )
        approved = sum(result["outcome"] == "APPROVED" for result in results)
        return {
            "contract": "SvgBulkApprovalReceiptV1",
            "approved": approved,
            "failed": len(results) - approved,
            "results": results,
        }

    def submit_asset(
        self,
        *,
        organization_id: str,
        catalog_entry_id: str,
        actor: str,
        source_sha256: str,
        guide_sha256: str | None,
        audience: str = "ORGANIZATION",
    ) -> dict[str, Any]:
        return self.catalog.submit_asset(
            organization_id=organization_id,
            catalog_entry_id=catalog_entry_id,
            actor=actor,
            source_sha256=source_sha256,
            guide_sha256=guide_sha256,
            audience=audience,
        )

    def get_guide_revision(
        self, *, catalog_entry_id: str, guide_revision_id: str
    ) -> dict[str, Any]:
        return self.catalog.get_guide_revision(
            catalog_entry_id=catalog_entry_id,
            guide_revision_id=guide_revision_id,
        )

    def list_guide_revisions(
        self, *, organization_id: str, actor: str, catalog_entry_id: str, limit: int
    ) -> dict[str, Any]:
        if not 1 <= limit <= 100:
            raise SvgCatalogError(422, "INVALID_REQUEST", "limit must be between 1 and 100")
        return self.catalog.list_guide_revisions(
            organization_id=organization_id,
            actor=actor,
            catalog_entry_id=catalog_entry_id,
            limit=limit,
        )


__all__ = ["SvgCatalogApplicationService", "SvgCatalogError"]
