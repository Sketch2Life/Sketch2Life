"""Authenticated SVG catalog, immutable guide revisions, and exact-hash review API."""

# ruff: noqa: B008

from __future__ import annotations

import unicodedata
from typing import Annotated, Literal, NoReturn

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.application.ports.svg_catalog import SvgSample
from sketch2life.application.services.svg_catalog import (
    SvgCatalogApplicationService,
    SvgCatalogError,
)
from sketch2life.application.services.svg_sample_import import import_samples
from sketch2life.contracts.schemas.svg_engine import (
    CreateSvgGuideRevisionRequestV1,
    SvgBulkApprovalReceiptV1,
    SvgBulkApprovalRequestV1,
    SvgCatalogAssetCreateRequestV1,
    SvgCatalogAssetResponseV1,
    SvgCatalogPageV1,
    SvgCurationRequestV1,
    SvgGuideCatalogPageV1,
    SvgGuideReviewRequestV1,
    SvgGuideRevisionPageV1,
    SvgGuideRevisionReceiptV1,
    SvgPlatformCatalogPageV1,
    SvgReviewDecisionRequestV1,
    SvgReviewReceiptV1,
    SvgSampleImportReceiptV1,
    SvgSampleImportRequestV1,
    SvgSourceReviewRequestV1,
    SvgSubmissionRequestV1,
)
from sketch2life.domain.platform_admin import AdminError
from sketch2life.infrastructure.catalog.svg_assets import (
    SqlSvgCatalogRepository,
    SqlSvgSanitizer,
    SvgCatalogPersistenceError,
)
from sketch2life.infrastructure.persistence.be1_models import (
    AdultIdentityModel,
)
from sketch2life.infrastructure.platform_admin.service import PlatformAdminService
from sketch2life.infrastructure.svg.recipe_samples import bundled_recipe_samples
from sketch2life.interfaces.http.be1_runtime import get_db, get_verified_adult
from sketch2life.interfaces.http.routers.be1_common import require_assignment

router = APIRouter(prefix="/api/svg-catalog/v1", tags=["SVG catalog v1"])


def get_svg_catalog_service(
    request: Request,
    db: Session = Depends(get_db),
) -> SvgCatalogApplicationService:
    storage = getattr(request.app.state, "lesson_library_storage", None)
    if storage is None:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "DEPENDENCY_UNAVAILABLE",
                "message": "SVG object storage is not configured",
            },
        )
    repository = SqlSvgCatalogRepository(db, storage)
    return SvgCatalogApplicationService(catalog=repository, sanitizer=SqlSvgSanitizer())


def get_svg_samples() -> tuple[SvgSample, ...]:
    return bundled_recipe_samples()


def _call(function):
    try:
        return function()
    except (SvgCatalogError, SvgCatalogPersistenceError) as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from None


def _identity(db: Session, principal: VerifiedPrincipal, role: str) -> AdultIdentityModel:
    identity = db.get(AdultIdentityModel, principal.subject)
    if (
        identity is None
        or identity.state != "active"
        or identity.account_role != role
        or identity.issuer != principal.issuer
    ):
        raise HTTPException(
            status_code=403, detail={"code": "FORBIDDEN", "message": f"{role} role is required"}
        )
    return identity


def _search_text(q: str | None) -> str | None:
    return (unicodedata.normalize("NFC", q).strip() if q else "") or None


def _teacher(db: Session, principal: VerifiedPrincipal, organization_id: str) -> None:
    require_assignment(db, principal, organization_id, roles={"teacher"})


def _catalog_reader(db: Session, principal: VerifiedPrincipal, organization_id: str) -> bool:
    """Admit a Teacher, or the School Manager who reviews a lesson of the school.

    FEAT-116 item 18b. The answer is True for a School Manager: that caller reads approved
    drawings only, and every write route of this catalog stays with the Teacher.
    """
    assignments = require_assignment(
        db, principal, organization_id, roles={"teacher", "school_admin"}
    )
    return all(row.role == "school_admin" for row in assignments)


def _platform_admin(db: Session, principal: VerifiedPrincipal) -> None:
    _identity(db, principal, "platform_admin")


def _content_admin(db: Session, principal: VerifiedPrincipal) -> None:
    try:
        PlatformAdminService(db, principal).identity(content=True)
    except AdminError as exc:
        raise HTTPException(status_code=exc.status, detail={"code": exc.code}) from None


def _retired() -> NoReturn:
    raise HTTPException(
        status_code=410,
        detail={
            "code": "SVG_REVIEW_FLOW_RETIRED",
            "message": "SVG drawings are reviewed by one content-admin decision",
        },
    )


@router.get("/parent/guides", response_model=SvgGuideCatalogPageV1)
def list_parent_guides(
    topic_key: Annotated[
        str | None, Query(min_length=1, max_length=120, pattern=r"^[a-z0-9-]+$")
    ] = None,
    limit: int = Query(default=50, ge=1, le=100),
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
) -> dict[str, object]:
    _identity(db, principal, "parent")
    return _call(lambda: service.list_parent_guides(topic_key=topic_key, limit=limit))


@router.get("/organizations/{organization_id}/assets", response_model=SvgCatalogPageV1)
def list_teacher_assets(
    organization_id: str,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    q: Annotated[str | None, Query(max_length=120)] = None,
    review_state: Literal["NOT_SUBMITTED", "PENDING_REVIEW", "APPROVED", "REJECTED"]
    | None = None,
    source: Literal["PLATFORM", "ORGANIZATION"] | None = None,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
) -> dict[str, object]:
    manager = _catalog_reader(db, principal, organization_id)
    return _call(
        lambda: service.list_teacher_assets(
            organization_id=organization_id,
            actor=principal.subject,
            limit=limit,
            offset=offset,
            query=_search_text(q),
            review_state="APPROVED" if manager else review_state,
            source=source,
        )
    )


@router.get(
    "/organizations/{organization_id}/assets/{catalog_entry_id}",
    response_model=SvgCatalogAssetResponseV1,
    responses={
        404: {
            "description": "Catalog asset does not exist or is not visible to this organization."
        }
    },
)
def get_teacher_asset(
    organization_id: str,
    catalog_entry_id: str,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
) -> dict[str, object]:
    manager = _catalog_reader(db, principal, organization_id)
    asset = _call(
        lambda: service.get_asset_for_teacher(
            organization_id=organization_id,
            actor=principal.subject,
            catalog_entry_id=catalog_entry_id,
        )
    )
    if manager and asset.get("review_state") != "APPROVED":
        raise HTTPException(
            status_code=404,
            detail={
                "code": "SVG_CATALOG_ITEM_NOT_FOUND",
                "message": "SVG catalog item was not found",
            },
        )
    return asset


@router.post(
    "/organizations/{organization_id}/assets",
    response_model=SvgCatalogAssetResponseV1,
    status_code=status.HTTP_201_CREATED,
)
def create_organization_asset(
    organization_id: str,
    payload: SvgCatalogAssetCreateRequestV1,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
) -> dict[str, object]:
    _teacher(db, principal, organization_id)
    return _call(
        lambda: service.create_asset(
            scope_kind="ORGANIZATION",
            organization_id=organization_id,
            actor=principal.subject,
            request=payload.model_dump(mode="json"),
        )
    )


@router.post(
    "/platform/assets",
    response_model=SvgCatalogAssetResponseV1,
    status_code=status.HTTP_201_CREATED,
)
def create_platform_asset(
    payload: SvgCatalogAssetCreateRequestV1,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
) -> dict[str, object]:
    _platform_admin(db, principal)
    return _call(
        lambda: service.create_asset(
            scope_kind="PLATFORM",
            organization_id=None,
            actor=principal.subject,
            request=payload.model_dump(mode="json"),
        )
    )


@router.get("/platform/assets", response_model=SvgPlatformCatalogPageV1)
def list_platform_assets(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    q: Annotated[str | None, Query(max_length=120)] = None,
    review_state: Literal["PENDING_REVIEW", "APPROVED", "REJECTED"] | None = None,
    source: Literal["PLATFORM", "ORGANIZATION"] | None = None,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
) -> dict[str, object]:
    _platform_admin(db, principal)
    return _call(
        lambda: service.list_platform_assets(
            limit=limit,
            offset=offset,
            query=_search_text(q),
            review_state=review_state,
            source=source,
        )
    )


@router.get(
    "/platform/assets/{catalog_entry_id}",
    response_model=SvgCatalogAssetResponseV1,
    responses={404: {"description": "Platform catalog asset does not exist."}},
)
def get_platform_asset(
    catalog_entry_id: str,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
) -> dict[str, object]:
    _platform_admin(db, principal)
    return _call(lambda: service.get_asset_for_admin(catalog_entry_id=catalog_entry_id))


@router.post(
    "/platform/assets/{catalog_entry_id}/decision", response_model=SvgCatalogAssetResponseV1
)
def decide_platform_review(
    catalog_entry_id: str,
    payload: SvgReviewDecisionRequestV1,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
) -> dict[str, object]:
    _content_admin(db, principal)
    return _call(
        lambda: service.decide(
            catalog_entry_id=catalog_entry_id,
            reviewer=principal.subject,
            source_sha256=payload.source_sha256,
            guide_sha256=payload.guide_sha256,
            decision=payload.decision,
            reason=payload.reason,
        )
    )


@router.post("/platform/bulk-approvals", response_model=SvgBulkApprovalReceiptV1)
def bulk_approve_platform_reviews(
    payload: SvgBulkApprovalRequestV1,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
) -> dict[str, object]:
    _content_admin(db, principal)
    reviewer = principal.subject
    return _call(
        lambda: service.bulk_approve(
            reviewer=reviewer, items=[item.model_dump(mode="json") for item in payload.items]
        )
    )


@router.post(
    "/organizations/{organization_id}/assets/{catalog_entry_id}/submissions",
    response_model=SvgCatalogAssetResponseV1,
)
def submit_organization_asset(
    organization_id: str,
    catalog_entry_id: str,
    payload: SvgSubmissionRequestV1,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
) -> dict[str, object]:
    _teacher(db, principal, organization_id)
    return _call(
        lambda: service.submit_asset(
            organization_id=organization_id,
            catalog_entry_id=catalog_entry_id,
            actor=principal.subject,
            source_sha256=payload.source_sha256,
            guide_sha256=payload.guide_sha256,
            audience=payload.audience,
        )
    )


@router.post("/platform/sample-assets/import", response_model=SvgSampleImportReceiptV1)
def import_platform_sample_assets(
    payload: SvgSampleImportRequestV1,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
    samples: tuple[SvgSample, ...] = Depends(get_svg_samples),
) -> dict[str, object]:
    _platform_admin(db, principal)
    return _call(lambda: import_samples(service, samples, limit=payload.limit))


@router.post(
    "/organizations/{organization_id}/assets/{catalog_entry_id}/guide-revisions",
    response_model=SvgGuideRevisionReceiptV1,
    status_code=status.HTTP_201_CREATED,
)
def create_organization_guide_revision(
    organization_id: str,
    catalog_entry_id: str,
    payload: CreateSvgGuideRevisionRequestV1,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
) -> dict[str, object]:
    _teacher(db, principal, organization_id)
    asset_response = _call(
        lambda: service.catalog.get_asset_for_teacher(
            organization_id=organization_id,
            actor=principal.subject,
            catalog_entry_id=catalog_entry_id,
        )
    )
    asset_record = _call(
        lambda: service.catalog.get_asset_record_for_teacher(
            organization_id=organization_id,
            actor=principal.subject,
            catalog_entry_id=catalog_entry_id,
        )
    )
    return _call(
        lambda: service.create_guide_revision(
            asset_response=asset_response,
            asset_record=asset_record,
            actor=principal.subject,
            organization_id=organization_id,
            guide=payload.guide.model_dump(mode="json"),
        )
    )


@router.get(
    "/organizations/{organization_id}/assets/{catalog_entry_id}/guide-revisions",
    response_model=SvgGuideRevisionPageV1,
)
def list_organization_guide_revisions(
    organization_id: str,
    catalog_entry_id: str,
    limit: int = Query(default=50, ge=1, le=100),
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
) -> dict[str, object]:
    _teacher(db, principal, organization_id)
    return _call(
        lambda: service.list_guide_revisions(
            organization_id=organization_id,
            actor=principal.subject,
            catalog_entry_id=catalog_entry_id,
            limit=limit,
        )
    )


@router.post(
    "/platform/assets/{catalog_entry_id}/guide-revisions",
    response_model=SvgGuideRevisionReceiptV1,
    status_code=status.HTTP_201_CREATED,
)
def create_platform_guide_revision(
    catalog_entry_id: str,
    payload: CreateSvgGuideRevisionRequestV1,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
    service: SvgCatalogApplicationService = Depends(get_svg_catalog_service),
) -> dict[str, object]:
    _platform_admin(db, principal)
    asset_response = _call(
        lambda: service.catalog.get_asset_for_platform(catalog_entry_id=catalog_entry_id)
    )
    asset_record = _call(
        lambda: service.catalog.get_asset_record_for_platform(catalog_entry_id=catalog_entry_id)
    )
    return _call(
        lambda: service.create_guide_revision(
            asset_response=asset_response,
            asset_record=asset_record,
            actor=principal.subject,
            organization_id=None,
            guide=payload.guide.model_dump(mode="json"),
        )
    )


@router.post(
    "/organizations/{organization_id}/assets/{catalog_entry_id}/source-reviews",
    response_model=SvgReviewReceiptV1,
)
def review_organization_source(
    organization_id: str,
    catalog_entry_id: str,
    payload: SvgSourceReviewRequestV1,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
) -> dict[str, object]:
    _retired()


@router.post(
    "/platform/assets/{catalog_entry_id}/source-reviews", response_model=SvgReviewReceiptV1
)
def review_platform_source(
    catalog_entry_id: str,
    payload: SvgSourceReviewRequestV1,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
) -> dict[str, object]:
    _retired()


@router.post(
    "/organizations/{organization_id}/assets/{catalog_entry_id}/guide-revisions/{guide_revision_id}/educator-reviews",
    response_model=SvgReviewReceiptV1,
)
def review_organization_guide(
    organization_id: str,
    catalog_entry_id: str,
    guide_revision_id: str,
    payload: SvgGuideReviewRequestV1,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
) -> dict[str, object]:
    _retired()


@router.post(
    "/platform/assets/{catalog_entry_id}/guide-revisions/{guide_revision_id}/educator-reviews",
    response_model=SvgReviewReceiptV1,
)
def review_platform_guide(
    catalog_entry_id: str,
    guide_revision_id: str,
    payload: SvgGuideReviewRequestV1,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
) -> dict[str, object]:
    _retired()


@router.post("/platform/assets/{catalog_entry_id}/curation", response_model=SvgReviewReceiptV1)
def curate_platform_asset(
    catalog_entry_id: str,
    payload: SvgCurationRequestV1,
    principal: VerifiedPrincipal = Depends(get_verified_adult),
) -> dict[str, object]:
    _retired()
