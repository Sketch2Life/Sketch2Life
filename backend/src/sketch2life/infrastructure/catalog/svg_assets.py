"""PostgreSQL/S3 adapter for immutable SVG catalog assets and review decisions."""

from __future__ import annotations

import contextlib
import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from typing import Any, NoReturn
from uuid import uuid4

from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from sketch2life.application.ports.object_storage import ObjectStorageFailure, ObjectStoragePort
from sketch2life.application.ports.svg_catalog import (
    SvgCatalogPortError,
    SvgPlatformSourceEntry,
    SvgSanitizationReceipt,
)
from sketch2life.domain.svg_engine import (
    SvgSubmissionAudience,
    classify_svg_source,
    source_review_kinds,
)
from sketch2life.infrastructure.persistence.be1_models import OrganizationModel
from sketch2life.infrastructure.persistence.core_models import CoreAssetMetadataModel
from sketch2life.infrastructure.persistence.svg_catalog_tables import (
    CORE_ASSET_LINEAGE,
    SVG_CATALOG_ASSETS,
    SVG_CATALOG_GUIDE_REVISIONS,
    SVG_CATALOG_REVIEWS,
    SVG_CATALOG_SUBMISSIONS,
)
from sketch2life.infrastructure.svg.sanitizer import (
    SANITIZER_CODE_SHA256,
    SvgInputRejected,
    canonical_json_bytes,
    sanitize_svg_source,
)


class SvgCatalogPersistenceError(SvgCatalogPortError):
    pass


PLATFORM_SOURCE_LABEL = "Sketch2Life"
# Stands in for adult identifiers when a school reads another school's public drawing.
OTHER_SCHOOL_AUTHOR_REF = "other-school-author"


@dataclass(frozen=True, slots=True)
class _ReviewStatus:
    """The effective review facts of one catalog asset, bound to its exact hashes."""

    review_state: str
    source_approved: bool
    grouping_allowed: bool
    guide: Any
    guide_review_state: str
    approved_guide: Any
    submission: Any
    ever_submitted: bool
    review_reason: str | None

    @property
    def audience(self) -> str | None:
        """Requested by the submission of the current revision; granted once approved."""
        return None if self.submission is None else str(self.submission["audience"])

    def visible_to_teacher(self, asset: Any, *, organization_id: str, actor: str) -> bool:
        if asset["catalog_state"] == "ARCHIVED":
            return False
        school_item = asset["visibility_scope"] == "ORGANIZATION"
        own_school = school_item and asset["organization_id"] == organization_id
        if own_school and asset["created_by"] == actor:
            return True
        if self.review_state != "APPROVED":
            return False
        return not school_item or own_school or self.audience == SvgSubmissionAudience.PUBLIC

    def visible_to_admin(self, asset: Any) -> bool:
        if asset["catalog_state"] == "ARCHIVED":
            return False
        if asset["visibility_scope"] == "PLATFORM":
            return True
        return self.ever_submitted and self.review_state != "NOT_SUBMITTED"


def _guide_state(review: Any) -> str:
    if review is None:
        return "PENDING"
    return "APPROVED" if review["decision"] == "APPROVE" else "REJECTED"


def _resolve_status(
    asset: Any, reviews: list[Any], guides: list[Any], submissions: list[Any]
) -> _ReviewStatus:
    """`reviews` newest first, `guides` highest revision first, `submissions` newest first."""
    scope = asset["visibility_scope"]
    source_hash = asset["source_sha256"]
    source_reviews = [
        row
        for row in reviews
        if row["review_subject_kind"] == "SOURCE_ASSET"
        and row["review_kind"] in source_review_kinds(scope)
        and row["source_sha256"] == source_hash
        and row["guide_revision_id"] is None
    ]
    source = source_reviews[0] if source_reviews else None
    curator = next((row for row in source_reviews if row["review_kind"] == "CURATOR"), None)
    own_guides = [
        row
        for row in guides
        if row["visibility_scope"] == scope
        and row["organization_id"] == asset["organization_id"]
        and row["source_sha256"] == source_hash
    ]

    def guide_review(guide: Any) -> Any:
        return next(
            (
                row
                for row in reviews
                if row["review_subject_kind"] == "GUIDE"
                and row["guide_revision_id"] == guide["guide_revision_id"]
                and row["guide_sha256"] == guide["guide_sha256"]
                and row["source_sha256"] == guide["source_sha256"]
            ),
            None,
        )

    guide = own_guides[0] if own_guides else None
    latest_guide_review = guide_review(guide) if guide is not None else None
    approved_guide = next(
        (row for row in own_guides if _guide_state(guide_review(row)) == "APPROVED"), None
    )
    own_submissions = [row for row in submissions if row["source_sha256"] == source_hash]
    guide_id = guide["guide_revision_id"] if guide is not None else None
    guide_hash = guide["guide_sha256"] if guide is not None else None
    submission = next(
        (
            row
            for row in own_submissions
            if row["guide_revision_id"] == guide_id and row["guide_sha256"] == guide_hash
        ),
        None,
    )
    source_approved = source is not None and source["decision"] == "APPROVE"
    rejection = next(
        (
            row
            for row in (source, latest_guide_review)
            if row is not None and row["decision"] == "REJECT"
        ),
        None,
    )
    if asset["catalog_state"] == "ARCHIVED":
        state = "ARCHIVED"
    elif asset["catalog_state"] == "REJECTED" or rejection is not None:
        state = "REJECTED"
    elif source_approved and (guide is None or _guide_state(latest_guide_review) == "APPROVED"):
        state = "APPROVED"
    elif scope == "ORGANIZATION" and submission is None:
        state = "NOT_SUBMITTED"
    else:
        state = "PENDING_REVIEW"
    return _ReviewStatus(
        review_state=state,
        source_approved=source_approved,
        grouping_allowed=bool(
            curator is not None
            and curator["decision"] == "APPROVE"
            and curator["grouping_allowed"] is True
        ),
        guide=guide,
        guide_review_state=_guide_state(latest_guide_review),
        approved_guide=approved_guide,
        submission=submission,
        ever_submitted=bool(own_submissions),
        review_reason=rejection["reason"] if state == "REJECTED" and rejection else None,
    )


def _guide_receipt(row: Any, review_state: str) -> dict[str, Any]:
    return {
        "contract": "SvgGuideRevisionReceiptV1",
        "guide_revision_id": row["guide_revision_id"],
        "guide_ref": row["guide_ref"],
        "guide_revision": row["guide_revision"],
        "source_sha256": row["source_sha256"],
        "guide_sha256": row["guide_sha256"],
        "guide": row["guide_json"],
        "authored_by": row["authored_by"],
        "visibility_scope": row["visibility_scope"],
        "organization_id": row["organization_id"],
        "review_state": review_state,
    }


def _asset_key(asset: Any) -> tuple[str, int]:
    return asset["asset_ref"], asset["asset_version"]


def _load_statuses(db: Session, assets: Any) -> dict[tuple[str, int], _ReviewStatus]:
    """Review facts for many assets with a fixed number of queries and no storage reads."""
    if not assets:
        return {}
    refs = sorted({row["asset_ref"] for row in assets})

    def grouped(table: Any, *order: Any) -> dict[tuple[str, int], list[Any]]:
        found: dict[tuple[str, int], list[Any]] = {}
        for row in db.execute(
            select(table).where(table.c.asset_ref.in_(refs)).order_by(*order)
        ).mappings():
            found.setdefault(_asset_key(row), []).append(row)
        return found

    reviews = grouped(
        SVG_CATALOG_REVIEWS,
        SVG_CATALOG_REVIEWS.c.created_at.desc(),
        SVG_CATALOG_REVIEWS.c.review_id.desc(),
    )
    guides = grouped(
        SVG_CATALOG_GUIDE_REVISIONS, SVG_CATALOG_GUIDE_REVISIONS.c.guide_revision.desc()
    )
    submissions = (
        grouped(SVG_CATALOG_SUBMISSIONS, SVG_CATALOG_SUBMISSIONS.c.created_at.desc())
        if any(row["visibility_scope"] == "ORGANIZATION" for row in assets)
        else {}
    )
    result = {}
    for asset in assets:
        key = _asset_key(asset)
        result[key] = _resolve_status(
            asset, reviews.get(key, []), guides.get(key, []), submissions.get(key, [])
        )
    return result


def school_drawing_is_public(db: Session, asset: Any) -> bool:
    """Whether schools other than the owner may use this school drawing."""
    reviews = SVG_CATALOG_REVIEWS.c
    approval = db.execute(
        select(reviews.review_id)
        .where(
            reviews.asset_ref == asset["asset_ref"],
            reviews.asset_version == asset["asset_version"],
            reviews.review_subject_kind == "SOURCE_ASSET",
            reviews.decision == "APPROVE",
        )
        .limit(1)
    ).first()
    if approval is None:
        return False
    status = _load_statuses(db, [asset])[_asset_key(asset)]
    return status.review_state == "APPROVED" and status.audience == SvgSubmissionAudience.PUBLIC


class SqlSvgSanitizer:
    def sanitize(self, source: bytes) -> SvgSanitizationReceipt:
        try:
            clean = sanitize_svg_source(source)
        except SvgInputRejected:
            raise
        return SvgSanitizationReceipt(
            source_bytes=source,
            document=clean.document,
            source_sha256=clean.source_sha256,
            canonical_sha256=clean.canonical_sha256,
            readiness=clean.readiness,
            canonical_bytes=canonical_json_bytes(clean.document),
            sanitizer_version=clean.sanitizer_version,
        )


class SqlSvgCatalogRepository:
    def __init__(self, db: Session, storage: ObjectStoragePort) -> None:
        self.db = db
        self.storage = storage

    def create_asset(
        self,
        *,
        catalog_entry_id: str,
        scope_kind: str,
        organization_id: str | None,
        actor: str,
        metadata: dict[str, Any],
        sanitized: SvgSanitizationReceipt,
    ) -> dict[str, Any]:
        source_bytes = sanitized.source_bytes
        if not source_bytes:
            raise SvgCatalogPersistenceError(
                500, "SVG_SOURCE_BYTES_UNAVAILABLE", "Source bytes were not preserved"
            )
        source_ref = f"svg-source-{uuid4().hex}"
        canonical_ref = f"svg-canonical-{uuid4().hex}"
        source_version = canonical_version = 1
        source_key = self._object_key(source_ref, source_version, "source.svg")
        canonical_key = self._object_key(canonical_ref, canonical_version, "canonical.json")
        canonical_bytes = sanitized.canonical_bytes
        source_written = False
        canonical_written = False
        try:
            self.storage.put_object(
                source_key,
                BytesIO(source_bytes),
                content_type="image/svg+xml",
                content_length=len(source_bytes),
                metadata={"sha256": sanitized.source_sha256, "asset-ref": source_ref},
            )
            source_written = True
            self.storage.put_object(
                canonical_key,
                BytesIO(canonical_bytes),
                content_type="application/vnd.sketch2life.svg-document+json",
                content_length=len(canonical_bytes),
                metadata={"sha256": sanitized.canonical_sha256, "asset-ref": canonical_ref},
            )
            canonical_written = True
            owner_ref = organization_id if scope_kind == "ORGANIZATION" else "PLATFORM"
            for (
                asset_ref,
                version,
                owner_kind,
                content_sha256,
                media_type,
                source_refs,
                derived_from,
            ) in (
                (
                    source_ref,
                    source_version,
                    scope_kind,
                    sanitized.source_sha256,
                    "image/svg+xml",
                    [metadata["source_uri"]],
                    None,
                ),
                (
                    canonical_ref,
                    canonical_version,
                    scope_kind,
                    sanitized.canonical_sha256,
                    "application/vnd.sketch2life.svg-document+json",
                    [metadata["source_uri"]],
                    source_ref,
                ),
            ):
                self.db.add(
                    CoreAssetMetadataModel(
                        asset_ref=asset_ref,
                        asset_version=version,
                        organization_id=organization_id if scope_kind == "ORGANIZATION" else None,
                        owner_scope_kind=owner_kind,
                        owner_scope_ref=owner_ref,
                        content_sha256=content_sha256,
                        media_type=media_type,
                        source_refs=source_refs,
                        derived_from_ref=derived_from,
                    )
                )
            self.db.flush()
            self.db.execute(
                insert(SVG_CATALOG_ASSETS).values(
                    asset_ref=source_ref,
                    asset_version=source_version,
                    catalog_entry_id=catalog_entry_id,
                    visibility_scope=scope_kind,
                    organization_id=organization_id,
                    canonical_asset_ref=canonical_ref,
                    canonical_asset_version=canonical_version,
                    topic_key=metadata["topic_key"],
                    title_vi=metadata["title_vi"],
                    alt_text_vi=metadata["alt_text_vi"],
                    source_uri=metadata["source_uri"],
                    license_id=metadata["license_id"],
                    license_uri=metadata["license_uri"],
                    source_sha256=sanitized.source_sha256,
                    canonical_sha256=sanitized.canonical_sha256,
                    sanitizer_version=sanitized.sanitizer_version,
                    readiness_class=sanitized.readiness["classification"],
                    structural_facts=sanitized.readiness["facts"],
                    catalog_state="ACTIVE",
                    created_by=actor,
                    created_at=datetime.now(UTC),
                )
            )
            self.db.execute(
                insert(CORE_ASSET_LINEAGE).values(
                    lineage_id=str(uuid4()),
                    source_asset_ref=source_ref,
                    source_asset_version=source_version,
                    derived_asset_ref=canonical_ref,
                    derived_asset_version=canonical_version,
                    source_sha256=sanitized.source_sha256,
                    derived_sha256=sanitized.canonical_sha256,
                    source_size_bytes=len(source_bytes),
                    derived_size_bytes=len(canonical_bytes),
                    transform_kind="SVG_SANITIZE",
                    transform_version=sanitized.sanitizer_version,
                    scanner_name="SVG_SANITIZER",
                    scanner_version=sanitized.sanitizer_version,
                    scanner_sha256=SANITIZER_CODE_SHA256,
                )
            )
            self.db.commit()
        except (SQLAlchemyError, ObjectStorageFailure, KeyError, ValueError) as exc:
            self.db.rollback()
            self._delete_if_written(source_key, source_written)
            self._delete_if_written(canonical_key, canonical_written)
            if isinstance(exc, ObjectStorageFailure):
                raise SvgCatalogPersistenceError(
                    503, "OBJECT_STORAGE_UNAVAILABLE", "SVG object storage is unavailable"
                ) from None
            if isinstance(exc, KeyError):
                raise SvgCatalogPersistenceError(
                    422, "SVG_METADATA_INVALID", "Required provenance fields are missing"
                ) from None
            raise SvgCatalogPersistenceError(
                409, "SVG_ASSET_PERSISTENCE_FAILED", "SVG catalog item could not be saved"
            ) from None
        created = self._asset_response(self._load_asset(catalog_entry_id), include_document=True)
        return {**created, "owned_by_viewer": scope_kind == "ORGANIZATION"}

    def list_parent_guides(self, *, topic_key: str | None, limit: int) -> dict[str, Any]:
        stmt = select(SVG_CATALOG_ASSETS).where(
            SVG_CATALOG_ASSETS.c.visibility_scope == "PLATFORM",
            SVG_CATALOG_ASSETS.c.catalog_state == "ACTIVE",
            SVG_CATALOG_ASSETS.c.readiness_class != "STATIC_ONLY",
        )
        if topic_key:
            stmt = stmt.where(SVG_CATALOG_ASSETS.c.topic_key == topic_key)
        rows = (
            self.db.execute(
                stmt.order_by(SVG_CATALOG_ASSETS.c.topic_key, SVG_CATALOG_ASSETS.c.title_vi)
            )
            .mappings()
            .all()
        )
        statuses = self._statuses(rows)
        items: list[dict[str, Any]] = []
        for asset in rows:
            status = statuses[self._asset_key(asset)]
            guide = status.approved_guide
            if not status.source_approved or guide is None:
                continue
            items.append(
                {
                    "contract": "SvgGuideCatalogItemV1",
                    "catalog_entry_id": asset["catalog_entry_id"],
                    "guide_revision_id": guide["guide_revision_id"],
                    "topic_key": asset["topic_key"],
                    "title_vi": asset["title_vi"],
                    "alt_text_vi": asset["alt_text_vi"],
                    "source_sha256": asset["source_sha256"],
                    "guide_sha256": guide["guide_sha256"],
                    "document": self._read_canonical(asset),
                    "guide": guide["guide_json"],
                    "source_uri": asset["source_uri"],
                    "license_id": asset["license_id"],
                    "license_uri": asset["license_uri"],
                }
            )
            if len(items) >= limit:
                break
        return {"contract": "SvgGuideCatalogPageV1", "items": items}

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
        assets = SVG_CATALOG_ASSETS.c
        public_request = (
            select(SVG_CATALOG_SUBMISSIONS.c.submission_id)
            .where(
                SVG_CATALOG_SUBMISSIONS.c.asset_ref == assets.asset_ref,
                SVG_CATALOG_SUBMISSIONS.c.asset_version == assets.asset_version,
                SVG_CATALOG_SUBMISSIONS.c.audience == SvgSubmissionAudience.PUBLIC.value,
            )
            .exists()
        )
        conditions = [
            assets.catalog_state != "ARCHIVED",
            (assets.visibility_scope == "PLATFORM")
            | (assets.organization_id == organization_id)
            | public_request,
        ]
        if source:
            conditions.append(assets.visibility_scope == source)
        if query:
            conditions.append(
                assets.title_vi.icontains(query, autoescape=True)
                | assets.topic_key.icontains(query, autoescape=True)
            )
        rows = (
            self.db.execute(
                select(SVG_CATALOG_ASSETS)
                .where(*conditions)
                # School drawings come before the shared platform ones.
                .order_by(
                    assets.visibility_scope,
                    assets.created_at.desc(),
                    assets.catalog_entry_id,
                )
            )
            .mappings()
            .all()
        )
        # Visibility depends on the derived review state, so it is applied before paging.
        statuses = self._statuses(rows)
        matching = [
            row
            for row in rows
            if statuses[self._asset_key(row)].visible_to_teacher(
                row, organization_id=organization_id, actor=actor
            )
            and review_state in (None, statuses[self._asset_key(row)].review_state)
        ]
        items = self._asset_responses(matching[offset : offset + limit], statuses)
        return {
            "contract": "SvgCatalogPageV1",
            "items": [self._for_viewer(item, organization_id, actor) for item in items],
            "total": len(matching),
        }

    def get_asset_for_teacher(
        self, *, organization_id: str, actor: str, catalog_entry_id: str
    ) -> dict[str, Any]:
        row, status = self._load_asset_for_teacher(
            organization_id=organization_id, actor=actor, catalog_entry_id=catalog_entry_id
        )
        return self._teacher_response(
            row, status, organization_id=organization_id, actor=actor
        )

    def get_asset_record_for_teacher(
        self, *, organization_id: str, actor: str, catalog_entry_id: str
    ) -> dict[str, Any]:
        row, _ = self._load_asset_for_teacher(
            organization_id=organization_id, actor=actor, catalog_entry_id=catalog_entry_id
        )
        return dict(row)

    def _load_asset_for_teacher(
        self, *, organization_id: str, actor: str, catalog_entry_id: str
    ) -> tuple[Any, _ReviewStatus]:
        row = self._load_asset(catalog_entry_id)
        status = self._status(row)
        if not status.visible_to_teacher(row, organization_id=organization_id, actor=actor):
            self._not_found()
        return row, status

    def _teacher_response(
        self, row: Any, status: _ReviewStatus, *, organization_id: str, actor: str
    ) -> dict[str, Any]:
        response = self._asset_response(row, include_document=True, status=status)
        guide = response["latest_guide"]
        if guide and guide["review_state"] != "APPROVED" and guide["authored_by"] != actor:
            response["latest_guide"] = None
        return self._for_viewer(response, organization_id, actor)

    @staticmethod
    def _for_viewer(response: dict[str, Any], organization_id: str, actor: str) -> dict[str, Any]:
        """Mark the caller's own school drawing and mask authors from other schools."""
        owned = response["organization_id"] == organization_id and response["created_by"] == actor
        response = {**response, "owned_by_viewer": owned}
        if response["organization_id"] in (None, organization_id):
            return response
        guide = response["latest_guide"]
        return {
            **response,
            "created_by": OTHER_SCHOOL_AUTHOR_REF,
            "latest_guide": {**guide, "authored_by": OTHER_SCHOOL_AUTHOR_REF} if guide else None,
        }

    def get_asset_for_platform(self, *, catalog_entry_id: str) -> dict[str, Any]:
        row = self._load_asset_for_platform(catalog_entry_id=catalog_entry_id)
        return self._asset_response(row, include_document=True)

    def get_asset_for_admin(self, *, catalog_entry_id: str) -> dict[str, Any]:
        """Platform drawings, plus organization drawings a teacher submitted for review."""
        row = self._load_asset(catalog_entry_id)
        status = self._status(row)
        if not status.visible_to_admin(row):
            self._not_found()
        return self._asset_response(row, include_document=True, status=status)

    def list_platform_assets(
        self,
        *,
        limit: int,
        offset: int,
        query: str | None,
        review_state: str | None = None,
        source: str | None = None,
    ) -> dict[str, Any]:
        conditions = [SVG_CATALOG_ASSETS.c.catalog_state != "ARCHIVED"]
        if source:
            conditions.append(SVG_CATALOG_ASSETS.c.visibility_scope == source)
        if query:
            conditions.append(
                SVG_CATALOG_ASSETS.c.title_vi.icontains(query, autoescape=True)
                | SVG_CATALOG_ASSETS.c.topic_key.icontains(query, autoescape=True)
            )
        rows = (
            self.db.execute(
                select(SVG_CATALOG_ASSETS)
                .where(*conditions)
                .order_by(
                    SVG_CATALOG_ASSETS.c.topic_key,
                    SVG_CATALOG_ASSETS.c.created_at.desc(),
                    SVG_CATALOG_ASSETS.c.catalog_entry_id,
                )
            )
            .mappings()
            .all()
        )
        # The review state is derived from the append-only rows, so it is filtered here.
        statuses = self._statuses(rows)
        matching = [
            row
            for row in rows
            if statuses[self._asset_key(row)].visible_to_admin(row)
            and review_state in (None, statuses[self._asset_key(row)].review_state)
        ]
        return {
            "contract": "SvgPlatformCatalogPageV1",
            "items": self._asset_responses(matching[offset : offset + limit], statuses),
            "total": len(matching),
        }

    def platform_source_index(self) -> dict[tuple[str, str], SvgPlatformSourceEntry]:
        guided = {
            (row.asset_ref, row.asset_version)
            for row in self.db.execute(
                select(
                    SVG_CATALOG_GUIDE_REVISIONS.c.asset_ref,
                    SVG_CATALOG_GUIDE_REVISIONS.c.asset_version,
                ).where(SVG_CATALOG_GUIDE_REVISIONS.c.visibility_scope == "PLATFORM")
            )
        }
        index: dict[tuple[str, str], SvgPlatformSourceEntry] = {}
        for row in self.db.execute(
            select(SVG_CATALOG_ASSETS)
            .where(SVG_CATALOG_ASSETS.c.visibility_scope == "PLATFORM")
            .order_by(SVG_CATALOG_ASSETS.c.created_at, SVG_CATALOG_ASSETS.c.catalog_entry_id)
        ).mappings():
            key = (row["topic_key"], row["source_sha256"])
            entry = SvgPlatformSourceEntry(
                catalog_entry_id=row["catalog_entry_id"],
                catalog_state=row["catalog_state"],
                has_guide=(row["asset_ref"], row["asset_version"]) in guided,
            )
            if key not in index or (entry.has_guide and not index[key].has_guide):
                index[key] = entry
        return index

    def get_asset_record_for_platform(self, *, catalog_entry_id: str) -> dict[str, Any]:
        return dict(self._load_asset_for_platform(catalog_entry_id=catalog_entry_id))

    def _load_asset_for_platform(self, *, catalog_entry_id: str) -> Any:
        row = self._load_asset(catalog_entry_id)
        if row["visibility_scope"] != "PLATFORM" or row["catalog_state"] == "ARCHIVED":
            self._not_found()
        return row

    def get_asset_by_source_ref(self, *, asset_ref: str, asset_version: int) -> dict[str, Any]:
        row = (
            self.db.execute(
                select(SVG_CATALOG_ASSETS).where(
                    SVG_CATALOG_ASSETS.c.asset_ref == asset_ref,
                    SVG_CATALOG_ASSETS.c.asset_version == asset_version,
                    SVG_CATALOG_ASSETS.c.catalog_state == "ACTIVE",
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            self._not_found()
        return self._asset_response(row, include_document=True)

    def create_guide_revision(
        self,
        *,
        asset: dict[str, Any],
        actor: str,
        organization_id: str | None,
        guide: dict[str, Any],
        guide_sha256: str,
    ) -> dict[str, Any]:
        if organization_id is None:
            scope_kind = "PLATFORM"
            scope_ref = "platform"
        else:
            scope_kind = "ORGANIZATION"
            scope_ref = organization_id
        if asset["visibility_scope"] == "ORGANIZATION":
            self._require_school_author(asset, organization_id=organization_id, actor=actor)
        if asset["catalog_state"] != "ACTIVE":
            raise SvgCatalogPersistenceError(
                409, "SVG_ASSET_UNAVAILABLE", "This SVG source is not available for authoring"
            )
        guide_identity = f"{asset['asset_ref']}:{scope_ref}"
        guide_ref = f"guide-{hashlib.sha256(guide_identity.encode('utf-8')).hexdigest()[:32]}"
        existing = (
            self.db.execute(
                select(SVG_CATALOG_GUIDE_REVISIONS)
                .where(
                    SVG_CATALOG_GUIDE_REVISIONS.c.guide_ref == guide_ref,
                    SVG_CATALOG_GUIDE_REVISIONS.c.asset_ref == asset["asset_ref"],
                    SVG_CATALOG_GUIDE_REVISIONS.c.asset_version == asset["asset_version"],
                    SVG_CATALOG_GUIDE_REVISIONS.c.source_sha256 == asset["source_sha256"],
                    SVG_CATALOG_GUIDE_REVISIONS.c.guide_sha256 == guide_sha256,
                    SVG_CATALOG_GUIDE_REVISIONS.c.authored_by == actor,
                )
                .order_by(SVG_CATALOG_GUIDE_REVISIONS.c.guide_revision.desc())
                .limit(1)
            )
            .mappings()
            .one_or_none()
        )
        review = self._latest_guide_review(asset, existing) if existing is not None else None
        if existing is not None and (review is None or review["decision"] != "REJECT"):
            return _guide_receipt(existing, _guide_state(review))
        current = self.db.scalar(
            select(func.max(SVG_CATALOG_GUIDE_REVISIONS.c.guide_revision)).where(
                SVG_CATALOG_GUIDE_REVISIONS.c.guide_ref == guide_ref
            )
        )
        revision = int(current or 0) + 1
        guide_revision_id = str(uuid4())
        try:
            self.db.execute(
                insert(SVG_CATALOG_GUIDE_REVISIONS).values(
                    guide_revision_id=guide_revision_id,
                    guide_ref=guide_ref,
                    guide_revision=revision,
                    asset_ref=asset["asset_ref"],
                    asset_version=asset["asset_version"],
                    visibility_scope=scope_kind,
                    organization_id=organization_id,
                    source_sha256=asset["source_sha256"],
                    guide_sha256=guide_sha256,
                    schema_version=guide["schema_version"],
                    guide_json=guide,
                    authored_by=actor,
                    created_at=datetime.now(UTC),
                )
            )
            self.db.commit()
        except SQLAlchemyError:
            self.db.rollback()
            raise SvgCatalogPersistenceError(
                409, "SVG_GUIDE_REVISION_CONFLICT", "A guide revision could not be saved"
            ) from None
        return {
            "guide_revision_id": guide_revision_id,
            "guide_ref": guide_ref,
            "guide_revision": revision,
            "source_sha256": asset["source_sha256"],
            "guide_sha256": guide_sha256,
            "guide": guide,
            "authored_by": actor,
            "visibility_scope": scope_kind,
            "organization_id": organization_id,
            "review_state": "PENDING",
        }

    def get_guide_revision(
        self, *, catalog_entry_id: str, guide_revision_id: str
    ) -> dict[str, Any]:
        asset = self._load_asset(catalog_entry_id)
        row = (
            self.db.execute(
                select(SVG_CATALOG_GUIDE_REVISIONS).where(
                    SVG_CATALOG_GUIDE_REVISIONS.c.guide_revision_id == guide_revision_id,
                    SVG_CATALOG_GUIDE_REVISIONS.c.asset_ref == asset["asset_ref"],
                    SVG_CATALOG_GUIDE_REVISIONS.c.asset_version == asset["asset_version"],
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            self._not_found()
        return dict(row)

    def list_guide_revisions(
        self, *, organization_id: str, actor: str, catalog_entry_id: str, limit: int
    ) -> dict[str, Any]:
        asset, _ = self._load_asset_for_teacher(
            organization_id=organization_id, actor=actor, catalog_entry_id=catalog_entry_id
        )
        guides = SVG_CATALOG_GUIDE_REVISIONS.c
        schools = [organization_id]
        if asset["organization_id"]:
            schools.append(asset["organization_id"])
        rows = (
            self.db.execute(
                select(SVG_CATALOG_GUIDE_REVISIONS)
                .where(
                    guides.asset_ref == asset["asset_ref"],
                    guides.asset_version == asset["asset_version"],
                    (guides.visibility_scope == "PLATFORM")
                    | (
                        (guides.visibility_scope == "ORGANIZATION")
                        & guides.organization_id.in_(schools)
                    ),
                )
                .order_by(guides.created_at.desc(), guides.guide_revision.desc())
            )
            .mappings()
            .all()
        )
        items: list[dict[str, Any]] = []
        for row in rows:
            state = _guide_state(self._latest_guide_review(asset, row))
            if state != "APPROVED" and row["authored_by"] != actor:
                continue
            receipt = _guide_receipt(row, state)
            if row["organization_id"] not in (None, organization_id):
                receipt["authored_by"] = OTHER_SCHOOL_AUTHOR_REF
            items.append(receipt)
            if len(items) >= limit:
                break
        return {"contract": "SvgGuideRevisionPageV1", "items": items}

    def record_decision(
        self,
        *,
        catalog_entry_id: str,
        reviewer: str,
        source_sha256: str,
        guide_sha256: str | None,
        decision: str,
        reason: str | None,
        pending_only: bool = False,
    ) -> None:
        """One content-admin decision over the source drawing and its latest guide."""
        try:
            asset = self._load_asset(catalog_entry_id)
            status = self._status(asset)
            organization_item = asset["visibility_scope"] == "ORGANIZATION"
            if not status.visible_to_admin(asset) or (
                organization_item and status.submission is None
            ):
                self._not_found()
            if source_sha256 != asset["source_sha256"]:
                raise SvgCatalogPersistenceError(
                    409, "SVG_REVIEW_SOURCE_STALE", "Review targets a different source revision"
                )
            guide = status.guide
            if guide_sha256 != (guide["guide_sha256"] if guide is not None else None):
                raise SvgCatalogPersistenceError(
                    409, "SVG_REVIEW_GUIDE_STALE", "Review targets a different guide revision"
                )
            authors = {asset["created_by"]}
            if guide is not None:
                authors.add(guide["authored_by"])
            if status.submission is not None:
                authors.add(status.submission["submitted_by"])
            if reviewer in authors:
                raise SvgCatalogPersistenceError(
                    403, "INDEPENDENT_REVIEW_REQUIRED", "The author cannot approve their own item"
                )
            if pending_only and status.review_state != "PENDING_REVIEW":
                code = (
                    "SVG_ALREADY_APPROVED"
                    if status.review_state == "APPROVED"
                    else "SVG_NOT_PENDING_REVIEW"
                )
                raise SvgCatalogPersistenceError(409, code, "This item is not waiting for review")
            now = datetime.now(UTC)
            subjects: list[tuple[str, Any]] = [("SOURCE_ASSET", None)]
            if guide is not None:
                subjects.append(("GUIDE", guide))
            for subject, subject_guide in subjects:
                self.db.execute(
                    insert(SVG_CATALOG_REVIEWS).values(
                        review_id=str(uuid4()),
                        asset_ref=asset["asset_ref"],
                        asset_version=asset["asset_version"],
                        guide_revision_id=subject_guide["guide_revision_id"]
                        if subject_guide is not None
                        else None,
                        review_subject_kind=subject,
                        review_kind="CURATOR",
                        source_sha256=source_sha256,
                        guide_sha256=subject_guide["guide_sha256"]
                        if subject_guide is not None
                        else None,
                        reviewer_ref=reviewer,
                        decision=decision,
                        grouping_allowed=decision == "APPROVE" and subject == "SOURCE_ASSET",
                        reason=reason,
                        created_at=now,
                    )
                )
            self.db.execute(
                update(SVG_CATALOG_ASSETS)
                .where(
                    SVG_CATALOG_ASSETS.c.asset_ref == asset["asset_ref"],
                    SVG_CATALOG_ASSETS.c.asset_version == asset["asset_version"],
                )
                .values(catalog_state="ACTIVE" if decision == "APPROVE" else "REJECTED")
            )
            self.db.commit()
        except SQLAlchemyError:
            self.db.rollback()
            raise SvgCatalogPersistenceError(
                409, "SVG_REVIEW_CONFLICT", "Review decision could not be saved"
            ) from None
        except SvgCatalogPersistenceError:
            self.db.rollback()
            raise

    def submit_asset(
        self,
        *,
        organization_id: str,
        catalog_entry_id: str,
        actor: str,
        source_sha256: str,
        guide_sha256: str | None,
        audience: str = SvgSubmissionAudience.ORGANIZATION.value,
    ) -> dict[str, Any]:
        asset, status = self._load_asset_for_teacher(
            organization_id=organization_id, actor=actor, catalog_entry_id=catalog_entry_id
        )
        if asset["visibility_scope"] != "ORGANIZATION":
            raise SvgCatalogPersistenceError(
                409, "SVG_SUBMISSION_NOT_ALLOWED", "Only the school's own drawings can be submitted"
            )
        self._require_school_author(asset, organization_id=organization_id, actor=actor)
        guide = status.guide
        if source_sha256 != asset["source_sha256"]:
            raise SvgCatalogPersistenceError(
                409, "SVG_REVIEW_SOURCE_STALE", "Submission targets a different source revision"
            )
        if guide_sha256 != (guide["guide_sha256"] if guide is not None else None):
            raise SvgCatalogPersistenceError(
                409, "SVG_REVIEW_GUIDE_STALE", "Submission targets a different guide revision"
            )
        if status.review_state == "APPROVED":
            raise SvgCatalogPersistenceError(
                409, "SVG_ALREADY_APPROVED", "This drawing is already approved"
            )
        if status.review_state == "REJECTED":
            raise SvgCatalogPersistenceError(
                409, "SVG_REVIEW_REJECTED", "Save a new guide revision before submitting again"
            )
        if status.audience not in (None, audience):
            raise SvgCatalogPersistenceError(
                409,
                "SVG_SUBMISSION_AUDIENCE_LOCKED",
                "This revision was already submitted for a different audience",
            )
        if status.review_state == "NOT_SUBMITTED":
            try:
                self.db.execute(
                    insert(SVG_CATALOG_SUBMISSIONS).values(
                        submission_id=str(uuid4()),
                        asset_ref=asset["asset_ref"],
                        asset_version=asset["asset_version"],
                        organization_id=organization_id,
                        source_sha256=source_sha256,
                        guide_revision_id=guide["guide_revision_id"] if guide is not None else None,
                        guide_sha256=guide_sha256,
                        submitted_by=actor,
                        audience=audience,
                        created_at=datetime.now(UTC),
                    )
                )
                self.db.commit()
            except SQLAlchemyError:
                self.db.rollback()
                raise SvgCatalogPersistenceError(
                    409, "SVG_SUBMISSION_CONFLICT", "The submission could not be saved"
                ) from None
        return self._teacher_response(
            asset, self._status(asset), organization_id=organization_id, actor=actor
        )

    def _require_school_author(
        self, asset: Any, *, organization_id: str | None, actor: str
    ) -> None:
        if asset["organization_id"] != organization_id or asset["created_by"] != actor:
            raise SvgCatalogPersistenceError(
                403, "SVG_ASSET_READ_ONLY", "Only the author of this drawing can change it"
            )

    _asset_key = staticmethod(_asset_key)

    def _statuses(self, assets: Any) -> dict[tuple[str, int], _ReviewStatus]:
        return _load_statuses(self.db, assets)

    def _status(self, asset: Any) -> _ReviewStatus:
        return self._statuses([asset])[self._asset_key(asset)]

    def _source_labels(self, assets: Any) -> dict[str | None, str]:
        ids = sorted({row["organization_id"] for row in assets if row["organization_id"]})
        names: dict[str | None, str] = {None: PLATFORM_SOURCE_LABEL}
        if ids:
            names.update({value: value for value in ids})
            for row in self.db.execute(
                select(OrganizationModel.organization_id, OrganizationModel.display_name).where(
                    OrganizationModel.organization_id.in_(ids)
                )
            ):
                names[row.organization_id] = row.display_name
        return names

    def _asset_responses(
        self, rows: Any, statuses: dict[tuple[str, int], _ReviewStatus] | None = None
    ) -> list[dict[str, Any]]:
        resolved = statuses if statuses is not None else self._statuses(rows)
        labels = self._source_labels(rows)
        return [
            self._asset_response(
                row, include_document=False, status=resolved[self._asset_key(row)], labels=labels
            )
            for row in rows
        ]

    def _asset_response(
        self,
        row: Any,
        *,
        include_document: bool,
        status: _ReviewStatus | None = None,
        labels: dict[str | None, str] | None = None,
    ) -> dict[str, Any]:
        status = status if status is not None else self._status(row)
        labels = labels if labels is not None else self._source_labels([row])
        document = self._read_canonical(row) if include_document else None
        # Without the stored document the recorded path count is enough to classify.
        path_ids = (
            [path["path_id"] for path in document.get("paths", [])]
            if document is not None
            else [
                f"path-{number}"
                for number in range(int(row["structural_facts"].get("drawable_stroke_count", 0)))
            ]
        )
        readiness = classify_svg_source(
            drawable_path_ids=path_ids,
            filled_shape_count=int(row["structural_facts"].get("filled_shape_count", 0)),
            educator_approved=status.source_approved,
            curator_grouping_allowed=status.grouping_allowed,
        )
        guide = status.guide
        return {
            "contract": "SvgCatalogAssetResponseV1",
            "catalog_entry_id": row["catalog_entry_id"],
            "source_asset_ref": row["asset_ref"],
            "source_asset_version": row["asset_version"],
            "canonical_asset_ref": row["canonical_asset_ref"],
            "canonical_asset_version": row["canonical_asset_version"],
            "source_sha256": row["source_sha256"],
            "canonical_sha256": row["canonical_sha256"],
            "topic_key": row["topic_key"],
            "title_vi": row["title_vi"],
            "alt_text_vi": row["alt_text_vi"],
            "source_uri": row["source_uri"],
            "license_id": row["license_id"],
            "license_uri": row["license_uri"],
            "visibility_scope": row["visibility_scope"],
            "organization_id": row["organization_id"],
            "source_label": labels[row["organization_id"]],
            "created_by": row["created_by"],
            "readiness": readiness["classification"],
            "readiness_reasons": readiness["reason_codes"],
            "structural_facts": dict(row["structural_facts"]),
            "review_state": status.review_state,
            "review_reason": status.review_reason,
            "audience": status.audience if row["visibility_scope"] == "ORGANIZATION" else None,
            "latest_guide_revision_id": guide["guide_revision_id"] if guide is not None else None,
            "latest_guide_sha256": guide["guide_sha256"] if guide is not None else None,
            # The guide body is only sent with a single item, never in a list.
            "latest_guide": _guide_receipt(guide, status.guide_review_state)
            if include_document and guide is not None
            else None,
            "document": document,
        }

    def _read_canonical(self, asset: Any) -> dict[str, Any]:
        key = self._object_key(
            asset["canonical_asset_ref"], asset["canonical_asset_version"], "canonical.json"
        )
        try:
            stored = self.storage.get_object(key)
        except ObjectStorageFailure:
            raise SvgCatalogPersistenceError(
                503, "OBJECT_STORAGE_UNAVAILABLE", "SVG object storage is unavailable"
            ) from None
        if stored is None:
            raise SvgCatalogPersistenceError(
                503, "SVG_CANONICAL_OBJECT_MISSING", "Canonical SVG asset is unavailable"
            )
        try:
            content = stored.body.read(6_000_000)
        finally:
            stored.body.close()
        if hashlib.sha256(content).hexdigest() != asset["canonical_sha256"]:
            raise SvgCatalogPersistenceError(
                503,
                "SVG_CANONICAL_HASH_MISMATCH",
                "Canonical SVG asset failed integrity validation",
            )
        try:
            value = json.loads(content)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise SvgCatalogPersistenceError(
                503, "SVG_CANONICAL_JSON_INVALID", "Canonical SVG asset is invalid"
            ) from None
        if not isinstance(value, dict) or value.get("schema_version") != "SvgDocumentV1":
            raise SvgCatalogPersistenceError(
                503, "SVG_CANONICAL_SCHEMA_INVALID", "Canonical SVG asset is invalid"
            )
        return value

    def _load_asset(self, catalog_entry_id: str) -> Any:
        row = (
            self.db.execute(
                select(SVG_CATALOG_ASSETS).where(
                    SVG_CATALOG_ASSETS.c.catalog_entry_id == catalog_entry_id
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            self._not_found()
        return row

    def _latest_guide_review(self, asset: Any, guide: Any) -> Any:
        return (
            self.db.execute(
                select(SVG_CATALOG_REVIEWS)
                .where(
                    SVG_CATALOG_REVIEWS.c.asset_ref == asset["asset_ref"],
                    SVG_CATALOG_REVIEWS.c.asset_version == asset["asset_version"],
                    SVG_CATALOG_REVIEWS.c.guide_revision_id == guide["guide_revision_id"],
                    SVG_CATALOG_REVIEWS.c.review_subject_kind == "GUIDE",
                    SVG_CATALOG_REVIEWS.c.source_sha256 == guide["source_sha256"],
                    SVG_CATALOG_REVIEWS.c.guide_sha256 == guide["guide_sha256"],
                )
                .order_by(
                    SVG_CATALOG_REVIEWS.c.created_at.desc(), SVG_CATALOG_REVIEWS.c.review_id.desc()
                )
                .limit(1)
            )
            .mappings()
            .one_or_none()
        )

    @staticmethod
    def _object_key(asset_ref: str, version: int, file_name: str) -> str:
        return f"svg-catalog/{asset_ref}/v{version}/{file_name}"

    def _delete_if_written(self, key: str, written: bool) -> None:
        if written:
            with contextlib.suppress(ObjectStorageFailure):
                self.storage.delete_object(key)

    @staticmethod
    def _not_found() -> NoReturn:
        raise SvgCatalogPersistenceError(
            404, "SVG_CATALOG_ITEM_NOT_FOUND", "SVG catalog item was not found"
        )


__all__ = [
    "SqlSvgCatalogRepository",
    "SqlSvgSanitizer",
    "SvgCatalogPersistenceError",
    "school_drawing_is_public",
]
