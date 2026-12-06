"""Claim and inspect a client-generated web session."""

# ruff: noqa: B008
import asyncio

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.infrastructure.identity import web_session_registry
from sketch2life.interfaces.http.be1_runtime import (
    Be1Runtime,
    _bearer,
    get_runtime,
    get_verified_adult,
)

router = APIRouter(prefix="/api/auth/v1/web-session", tags=["auth"])


async def _claim_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    runtime: Be1Runtime = Depends(get_runtime),
) -> VerifiedPrincipal:
    return await get_verified_adult(credentials, runtime, None)


def _required_session_id(value: str | None) -> str:
    if not web_session_registry.valid_session_id(value):
        raise HTTPException(status_code=400, detail={"code": "INVALID_WEB_SESSION_ID"})
    assert value is not None
    return value


@router.post("/claim")
async def claim_session(
    session_id: str | None = Header(default=None, alias="X-Web-Session-Id"),
    principal: VerifiedPrincipal = Depends(_claim_principal),
    runtime: Be1Runtime = Depends(get_runtime),
) -> dict[str, bool]:
    session_id = _required_session_id(session_id)
    if not runtime.settings.web_single_session_enabled:
        return {"active": False}
    active = await asyncio.to_thread(
        web_session_registry.claim, runtime.settings.redis_url, principal.subject, session_id
    )
    return {"active": active}


@router.get("/status")
async def session_status(
    session_id: str | None = Header(default=None, alias="X-Web-Session-Id"),
    principal: VerifiedPrincipal = Depends(get_verified_adult),
    runtime: Be1Runtime = Depends(get_runtime),
) -> dict[str, bool]:
    _required_session_id(session_id)
    return {"active": runtime.settings.web_single_session_enabled}
