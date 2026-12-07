"""Composition and request-scoped dependencies for the real BE1 API."""

# FastAPI dependency declarations intentionally use Depends in defaults.
# ruff: noqa: B008

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from uuid import uuid4

from fastapi import Depends, Header, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Engine, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from sketch2life.application.ports.ai_jobs import AiJobRepository
from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.domain.core_foundation import (
    ActiveChildTurn,
    CoreScope,
    MembershipState,
    PrincipalKind,
    PrincipalSource,
    SessionMembership,
)
from sketch2life.domain.core_foundation import (
    VerifiedPrincipal as CoreVerifiedPrincipal,
)
from sketch2life.infrastructure.config.settings import (
    MIN_PROFILE_RECEIPT_KEY_BYTES,
    Settings,
    get_core_database_settings,
)
from sketch2life.infrastructure.identity import web_session_registry
from sketch2life.infrastructure.identity.firebase_token_verifier import (
    FirebaseTokenVerifier,
    IdentityVerificationUnavailable,
)
from sketch2life.infrastructure.persistence.be1_models import (
    ChildTurnModel,
    ClassroomSessionModel,
    DeviceGrantModel,
    SessionGroupModel,
    SessionMembershipModel,
)
from sketch2life.infrastructure.persistence.core_models import (
    CoreAggregateRevisionModel,
    CoreAuditEntryModel,
)
from sketch2life.infrastructure.persistence.database import (
    CoreDatabaseConfigurationError,
    create_core_engine,
    create_core_session_factory,
)
from sketch2life.infrastructure.storage.persistent_local_artifacts import LocalArtifactStore
from sketch2life.interfaces.http.rate_limit import SlidingWindowLimiter
from sketch2life.interfaces.http.routers.be1_common import consent_is_effective, eligibility_ready


@dataclass(slots=True)
class Be1Runtime:
    settings: Settings
    engine: Engine | None
    session_factory: sessionmaker[Session] | None
    database_error: str | None
    identity_verifier: FirebaseTokenVerifier
    artifact_store: LocalArtifactStore
    pilot_vision: object | None = None
    pilot_job_repository: AiJobRepository | None = None
    # T-7c-fix (O-2): per-account and per-IP limits of the real-data profile gate (NFR-12).
    profile_gate_limiter: SlidingWindowLimiter = field(default_factory=SlidingWindowLimiter)


@dataclass(frozen=True, slots=True)
class VerifiedDeviceContext:
    principal: CoreVerifiedPrincipal
    grant: DeviceGrantModel
    session: ClassroomSessionModel
    membership: SessionMembership
    turn: ActiveChildTurn
    scope: CoreScope


@dataclass(frozen=True, slots=True)
class VerifiedDeviceStatusContext:
    """Verified authority for reading the admitted Child's own session-scoped resources.

    Each route must bind its resource reference to this grant, session, and membership, then
    evaluate current eligibility before returning protected data.
    """

    grant: DeviceGrantModel
    session: ClassroomSessionModel
    membership: SessionMembershipModel


PilotVisionFactory = Callable[[Settings, Engine], object]
_LOGGER = logging.getLogger(__name__)


def build_be1_runtime(
    settings: Settings,
    *,
    pilot_vision_factory: PilotVisionFactory | None = None,
) -> Be1Runtime:
    _require_receipt_key_for_real_data(settings)
    configured = get_core_database_settings().database_url
    database_url = configured.get_secret_value() if configured else None
    engine: Engine | None = None
    session_factory: sessionmaker[Session] | None = None
    database_error: str | None = None
    try:
        engine = create_core_engine(database_url)
        session_factory = create_core_session_factory(engine)
    except CoreDatabaseConfigurationError:
        database_error = "database is not configured for BE1 runtime"
    pilot_vision = None
    if (
        engine is not None
        and settings.env in {"local", "test"}
        and settings.synthetic_pilot_enabled is True
    ):
        if pilot_vision_factory is None:
            from sketch2life.infrastructure.vision_analysis.pilot_composition import (
                build_default_pilot_vision,
            )

            pilot_vision_factory = build_default_pilot_vision
        pilot_vision = pilot_vision_factory(settings, engine)
    pilot_job_repository = _pilot_job_repository(pilot_vision)
    return Be1Runtime(
        settings=settings,
        engine=engine,
        session_factory=session_factory,
        database_error=database_error,
        identity_verifier=FirebaseTokenVerifier(settings),
        artifact_store=LocalArtifactStore(settings.be1_artifact_root),
        pilot_vision=pilot_vision,
        pilot_job_repository=pilot_job_repository,
        profile_gate_limiter=SlidingWindowLimiter(
            account_limit=settings.profile_gate_account_limit,
            ip_limit=settings.profile_gate_ip_limit,
            window_seconds=settings.profile_gate_window_seconds,
        ),
    )


def _require_receipt_key_for_real_data(settings: Settings) -> None:
    """T-7c-fix (O-1): real-data profiles never run in staging/production without the key.

    `Settings` refuses the same case at load; this repeats it for a hand-built or mutated object.
    The message never contains the key.
    """
    if settings.env not in {"staging", "production"} or not settings.real_profile_data_enabled:
        return
    key = settings.profile_receipt_hmac_key
    if key is None or len(key.get_secret_value().encode("utf-8")) < MIN_PROFILE_RECEIPT_KEY_BYTES:
        raise RuntimeError(
            "real profile data in staging/production requires the profile receipt key"
        )


def _pilot_job_repository(pilot_vision: object | None) -> AiJobRepository | None:
    """Expose the existing pilot job read port to the HTTP projection boundary."""
    jobs = getattr(pilot_vision, "jobs", None)
    dependencies = getattr(jobs, "_d", None)
    repository = getattr(dependencies, "repository", None)
    return repository if repository is not None else None


def get_runtime(request: Request) -> Be1Runtime:
    runtime: Be1Runtime | None = getattr(request.app.state, "be1_runtime", None)
    if runtime is None:
        raise HTTPException(status_code=503, detail={"code": "BE1_RUNTIME_UNAVAILABLE"})
    if runtime.database_error or runtime.session_factory is None:
        raise HTTPException(
            status_code=503,
            detail={"code": "DATABASE_NOT_CONFIGURED", "message": runtime.database_error},
        )
    return runtime


def get_db(runtime: Be1Runtime = Depends(get_runtime)) -> Iterator[Session]:
    assert runtime.session_factory is not None
    session = runtime.session_factory()
    try:
        # Probe at request start so unavailable PostgreSQL fails closed before any route work.
        session.execute(text("SELECT 1"))
        yield session
    except SQLAlchemyError as exc:
        try:
            session.rollback()
        except SQLAlchemyError as rollback_error:
            _LOGGER.error(
                "code=%s error_type=%s",
                "DATABASE_ROLLBACK_FAILED",
                type(rollback_error).__name__,
            )
        _LOGGER.error(
            "code=%s error_type=%s",
            "DATABASE_UNAVAILABLE",
            type(exc).__name__,
        )
        raise HTTPException(status_code=503, detail={"code": "DATABASE_UNAVAILABLE"}) from None
    finally:
        session.close()


_bearer = HTTPBearer(auto_error=False)


async def get_verified_adult(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    runtime: Be1Runtime = Depends(get_runtime),
    web_session_id: str | None = Header(default=None, alias="X-Web-Session-Id"),
) -> VerifiedPrincipal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail={"code": "AUTHENTICATION_REQUIRED"})
    try:
        principal = await runtime.identity_verifier.verify(credentials.credentials)
    except IdentityVerificationUnavailable as exc:
        if "not configured" in str(exc) or "SDK is required" in str(exc):
            raise HTTPException(
                status_code=503, detail={"code": "IDENTITY_PROVIDER_UNAVAILABLE"}
            ) from None
        raise HTTPException(status_code=401, detail={"code": "INVALID_IDENTITY_TOKEN"}) from None
    if runtime.settings.web_single_session_enabled and web_session_registry.valid_session_id(
        web_session_id
    ):
        assert web_session_id is not None
        claimed_at = await asyncio.to_thread(
            web_session_registry.check,
            runtime.settings.redis_url,
            principal.subject,
            web_session_id,
        )
        if claimed_at is not None:
            raise HTTPException(
                status_code=401,
                detail={
                    "code": "SESSION_SUPERSEDED",
                    "message": "Session superseded",
                    "claimed_at": claimed_at,
                },
            )
    return principal


def get_verified_device(
    grant_id: str | None = Header(default=None, alias="X-Be1-Grant"),
    device_key: str | None = Header(default=None, alias="X-Be1-Device-Key"),
    db: Session = Depends(get_db),
    runtime: Be1Runtime = Depends(get_runtime),
) -> VerifiedDeviceContext:
    if not grant_id or not device_key or len(device_key) < 24 or len(device_key) > 256:
        raise HTTPException(status_code=401, detail={"code": "DEVICE_AUTHENTICATION_REQUIRED"})
    grant = db.scalar(
        select(DeviceGrantModel).where(
            DeviceGrantModel.grant_id == grant_id,
            DeviceGrantModel.state == "admitted",
        )
    )
    digest = hashlib.sha256(device_key.encode("utf-8")).hexdigest()
    if grant is None or not hmac.compare_digest(grant.device_key_hash, digest):
        raise HTTPException(status_code=401, detail={"code": "INVALID_DEVICE_CREDENTIAL"})
    session = db.scalar(
        select(ClassroomSessionModel).where(
            ClassroomSessionModel.organization_id == grant.organization_id,
            ClassroomSessionModel.session_id == grant.session_id,
            ClassroomSessionModel.state == "active",
        )
    )
    if session is None or grant.admitted_child_id is None:
        raise HTTPException(status_code=403, detail={"code": "DEVICE_SCOPE_INACTIVE"})
    membership_row = db.scalar(
        select(SessionMembershipModel).where(
            SessionMembershipModel.organization_id == grant.organization_id,
            SessionMembershipModel.session_id == grant.session_id,
            SessionMembershipModel.child_id == grant.admitted_child_id,
            SessionMembershipModel.device_grant_id == grant.grant_id,
            SessionMembershipModel.state == "admitted",
        )
    )
    if membership_row is None or membership_row.group_id is None:
        raise HTTPException(status_code=403, detail={"code": "DEVICE_MEMBERSHIP_INACTIVE"})
    group = db.scalar(
        select(SessionGroupModel).where(
            SessionGroupModel.organization_id == grant.organization_id,
            SessionGroupModel.session_id == grant.session_id,
            SessionGroupModel.group_id == membership_row.group_id,
        )
    )
    if group is None or group.state != "active":
        raise HTTPException(status_code=403, detail={"code": "GROUP_NOT_WRITABLE"})
    turn_row = db.scalar(
        select(ChildTurnModel).where(
            ChildTurnModel.organization_id == grant.organization_id,
            ChildTurnModel.session_id == grant.session_id,
            ChildTurnModel.child_id == grant.admitted_child_id,
            ChildTurnModel.device_grant_id == grant.grant_id,
            ChildTurnModel.state == "active",
        )
    )
    if turn_row is None:
        raise HTTPException(status_code=403, detail={"code": "ACTIVE_TURN_REQUIRED"})
    # Typed eligibility (legal consent or a valid synthetic proof); no success audit per request.
    if not eligibility_ready(
        db,
        session=session,
        child_id=grant.admitted_child_id,
        legal_effective=consent_is_effective,
        settings=runtime.settings,
        actor=f"device:{grant.grant_id}",
    ):
        db.add(
            CoreAuditEntryModel(
                audit_id=str(uuid4()),
                organization_id=grant.organization_id,
                actor_ref=f"device:{grant.grant_id}",
                action="device.canvas_auth",
                resource_type="session",
                resource_id=grant.session_id,
                decision="denied_consent_pending",
            )
        )
        db.commit()
        raise HTTPException(
            status_code=409,
            detail={
                "code": "CONSENT_NOT_EFFECTIVE",
                "message": "Child data is blocked while consent verification is pending",
            },
        )
    canvas_revision = db.scalar(
        select(CoreAggregateRevisionModel.revision).where(
            CoreAggregateRevisionModel.aggregate_id == turn_row.canvas_id,
            CoreAggregateRevisionModel.organization_id == grant.organization_id,
        )
    )
    if canvas_revision is None:
        raise HTTPException(status_code=503, detail={"code": "CANVAS_UNAVAILABLE"})
    scope = CoreScope(
        organization_id=grant.organization_id,
        class_id=session.class_id,
        session_id=session.session_id,
        group_id=membership_row.group_id,
        child_id=grant.admitted_child_id,
        canvas_id=turn_row.canvas_id,
    )
    principal = CoreVerifiedPrincipal(
        principal_id=f"device:{grant.grant_id}",
        kind=PrincipalKind.ADMITTED_DEVICE,
        organization_id=grant.organization_id,
        source=PrincipalSource.IDENTITY_PORT,
        verified=True,
        role=None,
        capabilities=frozenset({"canvas.read", "canvas.write"}),
        authorized_scope=scope,
        device_id=grant.grant_id,
    )
    membership = SessionMembership(
        participant_id=grant.admitted_child_id,
        child_id=grant.admitted_child_id,
        organization_id=grant.organization_id,
        class_id=session.class_id,
        session_id=session.session_id,
        state=MembershipState.ADMITTED,
        group_id=membership_row.group_id,
        allowed_canvas_ids=frozenset({turn_row.canvas_id}),
    )
    turn = ActiveChildTurn(
        turn_id=turn_row.turn_id,
        device_id=grant.grant_id,
        organization_id=grant.organization_id,
        session_id=session.session_id,
        canvas_id=turn_row.canvas_id,
        participant_id=grant.admitted_child_id,
        state=turn_row.state,
        revision=canvas_revision,
        document_epoch=turn_row.document_epoch,
    )
    return VerifiedDeviceContext(principal, grant, session, membership, turn, scope)


def get_verified_device_status(
    request: Request,
    grant_id: str | None = Header(default=None, alias="X-Be1-Grant"),
    device_key: str | None = Header(default=None, alias="X-Be1-Device-Key"),
    db: Session = Depends(get_db),
    runtime: Be1Runtime = Depends(get_runtime),
) -> VerifiedDeviceStatusContext:
    """Authorize an own-status read without requiring a writable group or active turn.

    The future status route must still bind its request reference to this grant's Child/canvas.
    This dependency only establishes the current admitted device and session membership.
    """
    if not grant_id or not device_key or len(device_key) < 24 or len(device_key) > 256:
        raise HTTPException(status_code=401, detail={"code": "DEVICE_AUTHENTICATION_REQUIRED"})
    grant = db.scalar(
        select(DeviceGrantModel).where(
            DeviceGrantModel.grant_id == grant_id,
            DeviceGrantModel.state == "admitted",
        )
    )
    digest = hashlib.sha256(device_key.encode("utf-8")).hexdigest()
    if (
        grant is None
        or grant.state != "admitted"
        or not hmac.compare_digest(grant.device_key_hash, digest)
    ):
        raise HTTPException(status_code=401, detail={"code": "INVALID_DEVICE_CREDENTIAL"})

    path_params = request.path_params
    for name in ("organization_id", "org_id"):
        path_organization_id = path_params.get(name)
        if path_organization_id is not None and path_organization_id != grant.organization_id:
            raise HTTPException(status_code=403, detail={"code": "DEVICE_SCOPE_INACTIVE"})
    path_session_id = path_params.get("session_id")
    if path_session_id is not None and path_session_id != grant.session_id:
        raise HTTPException(status_code=403, detail={"code": "DEVICE_SCOPE_INACTIVE"})

    session = db.scalar(
        select(ClassroomSessionModel).where(
            ClassroomSessionModel.organization_id == grant.organization_id,
            ClassroomSessionModel.session_id == grant.session_id,
            ClassroomSessionModel.state.in_(("active", "paused")),
        )
    )
    if (
        session is None
        or session.organization_id != grant.organization_id
        or session.session_id != grant.session_id
        or session.state not in {"active", "paused"}
        or grant.admitted_child_id is None
    ):
        raise HTTPException(status_code=403, detail={"code": "DEVICE_SCOPE_INACTIVE"})

    membership = db.scalar(
        select(SessionMembershipModel).where(
            SessionMembershipModel.organization_id == grant.organization_id,
            SessionMembershipModel.session_id == grant.session_id,
            SessionMembershipModel.child_id == grant.admitted_child_id,
            SessionMembershipModel.device_grant_id == grant.grant_id,
            SessionMembershipModel.state == "admitted",
        )
    )
    if (
        membership is None
        or membership.organization_id != grant.organization_id
        or membership.session_id != grant.session_id
        or membership.child_id != grant.admitted_child_id
        or membership.device_grant_id != grant.grant_id
        or membership.state != "admitted"
    ):
        raise HTTPException(status_code=403, detail={"code": "DEVICE_MEMBERSHIP_INACTIVE"})

    if not eligibility_ready(
        db,
        session=session,
        child_id=grant.admitted_child_id,
        legal_effective=consent_is_effective,
        settings=runtime.settings,
        actor=f"device:{grant.grant_id}",
    ):
        db.add(
            CoreAuditEntryModel(
                audit_id=str(uuid4()),
                organization_id=grant.organization_id,
                actor_ref=f"device:{grant.grant_id}",
                action="device.request_status_auth",
                resource_type="session",
                resource_id=grant.session_id,
                decision="denied_consent_pending",
            )
        )
        db.commit()
        raise HTTPException(
            status_code=409,
            detail={
                "code": "CONSENT_NOT_EFFECTIVE",
                "message": "Child data is blocked while consent verification is pending",
            },
        )

    return VerifiedDeviceStatusContext(grant=grant, session=session, membership=membership)


__all__ = [
    "Be1Runtime",
    "VerifiedDeviceContext",
    "VerifiedDeviceStatusContext",
    "build_be1_runtime",
    "get_db",
    "get_runtime",
    "get_verified_adult",
    "get_verified_device",
    "get_verified_device_status",
]
