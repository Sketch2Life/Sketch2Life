"""School Manager Teacher invitation and resend routes."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any, NoReturn, cast

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.application.ports.teacher_invitations import (
    TeacherInvitationError,
    TeacherInvitationIdempotencyMismatch,
    TeacherInvitationIdentityUnavailable,
    TeacherInvitationKeyUnavailable,
    TeacherInvitationNotFound,
    TeacherInvitationSetupUnavailable,
    TeacherInvitationStoreUnavailable,
    TeacherInvitationWriteConflict,
)
from sketch2life.application.services.teacher_invitations import TeacherInvitationService
from sketch2life.contracts.schemas.teacher_invitations import (
    TeacherInvitationRequest,
    TeacherInvitationResponse,
)
from sketch2life.infrastructure.persistence.be1_models import AdultIdentityModel, ClassroomModel, OrganizationAssignmentModel, OrganizationModel
from sketch2life.application.ports.identity import IdentityAccountProvisioningUnavailable
from sketch2life.infrastructure.identity.identity_labels import masked_email, safe_display_name
from sketch2life.interfaces.http.api_conventions import parse_idempotency_key
from sketch2life.interfaces.http.be1_runtime import get_db, get_verified_adult
from sketch2life.interfaces.http.routers.be1_common import (
    BE1_ERROR_RESPONSES,
    require_assignment,
)

router = APIRouter(
    prefix="/api/be1/v1",
    tags=["BE1 — Organizations & Classes"],
    responses=cast(dict[int | str, dict[str, Any]], BE1_ERROR_RESPONSES),
)

_NO_STORE = {"Cache-Control": "private, no-store"}
def failure(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message},
        headers=_NO_STORE,
    )


def require_teacher_invitation_manager(
    organization_id: Annotated[str, Path(min_length=1, max_length=128)],
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    db: Session = Depends(get_db),
) -> VerifiedPrincipal:
    """Reauthorize active School Manager scope before any receipt lookup or replay."""
    assignments = require_assignment(
        db,
        principal,
        organization_id,
        roles={"school_admin"},
    )
    if not any(row.role == "school_admin" and row.class_id is None for row in assignments):
        raise failure(404, "RESOURCE_NOT_FOUND", "The requested resource was not found")
    organization = db.get(OrganizationModel, organization_id)
    if organization is None or organization.state != "active":
        raise failure(404, "RESOURCE_NOT_FOUND", "The requested resource was not found")
    return principal


@router.get("/organizations/{organization_id}/teachers")
def list_school_teachers(
    organization_id: str,
    request: Request,
    response: Response,
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = Query(default=None, min_length=1, max_length=128),
    principal: VerifiedPrincipal = Depends(require_teacher_invitation_manager),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """List only teachers with active or pending membership in the manager's school."""
    response.headers.update(_NO_STORE)
    membership = select(OrganizationAssignmentModel.subject).where(
        OrganizationAssignmentModel.organization_id == organization_id,
        OrganizationAssignmentModel.role == "teacher",
        (OrganizationAssignmentModel.active.is_(True) | OrganizationAssignmentModel.pending_activation.is_(True)),
    )
    query = select(AdultIdentityModel).where(
        AdultIdentityModel.subject.in_(membership), AdultIdentityModel.account_role == "teacher",
    ).order_by(AdultIdentityModel.account_id)
    if cursor is not None:
        query = query.where(AdultIdentityModel.account_id > cursor)
    teachers = list(db.scalars(query.limit(limit + 1)))
    has_more = len(teachers) > limit
    teachers = teachers[:limit]
    provisioner = getattr(request.app.state, "identity_account_provisioner", None)
    if provisioner is None:
        raise failure(503, "IDENTITY_PROVIDER_UNAVAILABLE", "Identity service is temporarily unavailable")
    try:
        profiles = provisioner.get_account_profiles([item.subject for item in teachers]) if teachers else {}
    except IdentityAccountProvisioningUnavailable:
        raise failure(503, "IDENTITY_PROVIDER_UNAVAILABLE", "Identity service is temporarily unavailable") from None
    assignments = list(db.scalars(select(OrganizationAssignmentModel).where(
        OrganizationAssignmentModel.organization_id == organization_id,
        OrganizationAssignmentModel.role == "teacher",
        OrganizationAssignmentModel.active.is_(True),
        OrganizationAssignmentModel.pending_activation.is_(False),
        OrganizationAssignmentModel.subject.in_([item.subject for item in teachers]),
    ))) if teachers else []
    class_ids = {item.class_id for item in assignments if item.class_id is not None}
    classes = {item.class_id: item for item in db.scalars(select(ClassroomModel).where(
        ClassroomModel.organization_id == organization_id, ClassroomModel.class_id.in_(class_ids),
    ))} if class_ids else {}
    items = []
    for teacher in teachers:
        profile = profiles.get(teacher.subject)
        state = "pending_verification" if teacher.email_verification_required or teacher.state == "pending_verification" else teacher.state
        items.append({
            "account_ref": teacher.account_id,
            "display_name": safe_display_name(profile.display_name, subject=profile.subject) if profile else None,
            "email_masked": masked_email(profile.email if profile else None),
            "state": state,
            "classes": [{"class_id": class_id, "display_name": classes[class_id].display_name}
                        for class_id in sorted({row.class_id for row in assignments if row.subject == teacher.subject and row.class_id in classes})],
        })
    return {"items": items, "next_cursor": teachers[-1].account_id if has_more else None}


def get_teacher_invitation_service(
    request: Request,
    db: Session = Depends(get_db),
) -> TeacherInvitationService:
    factory = getattr(request.app.state, "teacher_invitation_service_factory", None)
    if not callable(factory):
        raise failure(503, "SERVICE_UNAVAILABLE", "The service is temporarily unavailable")
    service_factory = cast(Callable[[Session], TeacherInvitationService], factory)
    return service_factory(db)


@router.post(
    "/organizations/{organization_id}/teacher-invitations",
    status_code=202,
    response_model=TeacherInvitationResponse,
)
def invite_teacher(
    organization_id: Annotated[str, Path(min_length=1, max_length=128)],
    payload: TeacherInvitationRequest,
    request: Request,
    response: Response,
    idempotency_key_header: Annotated[
        str,
        Header(
            alias="Idempotency-Key",
            min_length=1,
            max_length=128,
            description="Required; 1–128 printable ASCII characters.",
        ),
    ],
    principal: VerifiedPrincipal = Depends(require_teacher_invitation_manager),
    service: TeacherInvitationService = Depends(get_teacher_invitation_service),
) -> TeacherInvitationResponse:
    response.headers["Cache-Control"] = "private, no-store"
    idempotency_key = parse_idempotency_key(request)
    try:
        result = service.invite_teacher(
            principal_subject=principal.subject,
            principal_issuer=principal.issuer,
            organization_id=organization_id,
            email=str(payload.email),
            idempotency_key=idempotency_key,
        )
    except TeacherInvitationError as exc:
        _raise_http_error(exc)
    return TeacherInvitationResponse(account_ref=result.account_ref, status=result.status)


@router.post(
    "/organizations/{organization_id}/teacher-invitations/{account_ref}/resend",
    status_code=202,
    response_model=TeacherInvitationResponse,
)
def resend_teacher_invitation(
    organization_id: Annotated[str, Path(min_length=1, max_length=128)],
    account_ref: Annotated[str, Path(min_length=1, max_length=36)],
    request: Request,
    response: Response,
    idempotency_key_header: Annotated[
        str,
        Header(
            alias="Idempotency-Key",
            min_length=1,
            max_length=128,
            description="Required; 1–128 printable ASCII characters.",
        ),
    ],
    principal: VerifiedPrincipal = Depends(require_teacher_invitation_manager),
    service: TeacherInvitationService = Depends(get_teacher_invitation_service),
) -> TeacherInvitationResponse:
    response.headers["Cache-Control"] = "private, no-store"
    idempotency_key = parse_idempotency_key(request)
    try:
        result = service.resend_teacher_invitation(
            principal_subject=principal.subject,
            principal_issuer=principal.issuer,
            organization_id=organization_id,
            account_ref=account_ref,
            idempotency_key=idempotency_key,
        )
    except TeacherInvitationError as exc:
        _raise_http_error(exc)
    return TeacherInvitationResponse(account_ref=result.account_ref, status=result.status)


def _raise_http_error(error: TeacherInvitationError) -> NoReturn:
    if isinstance(error, TeacherInvitationIdempotencyMismatch):
        raise failure(
            400,
            "INVALID_IDEMPOTENCY_KEY",
            "Idempotency-Key was already used for another request",
        ) from None
    if isinstance(error, TeacherInvitationNotFound):
        raise failure(404, "RESOURCE_NOT_FOUND", "The requested resource was not found") from None
    if isinstance(error, (TeacherInvitationSetupUnavailable, TeacherInvitationWriteConflict)):
        raise failure(409, "ACCOUNT_SETUP_UNAVAILABLE", "Account setup is unavailable") from None
    if isinstance(error, TeacherInvitationIdentityUnavailable):
        raise failure(
            503,
            "IDENTITY_PROVIDER_UNAVAILABLE",
            "Identity service is temporarily unavailable",
        ) from None
    if isinstance(error, TeacherInvitationKeyUnavailable):
        raise failure(
            503, "SERVICE_UNAVAILABLE", "The service is temporarily unavailable"
        ) from None
    if isinstance(error, TeacherInvitationStoreUnavailable):
        raise failure(
            503, "DATABASE_UNAVAILABLE", "The service is temporarily unavailable"
        ) from None
    raise failure(503, "SERVICE_UNAVAILABLE", "The service is temporarily unavailable") from None
