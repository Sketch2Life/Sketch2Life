"""Neutral password recovery; only the outbox owns email delivery."""

# ruff: noqa: B008
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from sketch2life.application.ports.identity import IdentityAccountProvisioningUnavailable
from sketch2life.contracts.schemas.platform_admin import PasswordRecoveryInput
from sketch2life.infrastructure.persistence.be1_models import AdultIdentityModel
from sketch2life.infrastructure.persistence.platform_models import EmailDeliveryModel
from sketch2life.interfaces.http.be1_runtime import get_db
from sketch2life.infrastructure.platform_admin.email_throttle import admit_email
from sqlalchemy import select

router = APIRouter(prefix="/api/auth/v1", tags=["authentication"])


@router.post("/password-recovery", status_code=202)
def recovery(payload: PasswordRecoveryInput, request: Request, db: Session = Depends(get_db)):
    address = request.client.host if request.client else "unknown"
    admit_email(payload.email, address)
    try:
        provider = request.app.state.identity_account_provisioner
        identity = provider.find_account_by_email(payload.email.lower())
        if identity is not None:
            account = db.get(AdultIdentityModel, identity.subject)
            if (
                account
                and account.state in {"active", "pending_verification"}
                and account.issuer == identity.issuer
            ):
                pending = db.scalar(select(EmailDeliveryModel.delivery_id).where(
                    EmailDeliveryModel.recipient_ref == identity.subject,
                    EmailDeliveryModel.template == "password_recovery",
                    EmailDeliveryModel.state.in_(["pending", "sending"]),
                ).limit(1))
                if pending:
                    return {"status": "RECOVERY_REQUESTED"}
                db.add(
                    EmailDeliveryModel(
                        delivery_id=str(uuid4()),
                        recipient_ref=identity.subject,
                        template="password_recovery",
                        state="pending",
                        attempts=0,
                    )
                )
                db.commit()
    except IdentityAccountProvisioningUnavailable:
        # Provider diagnostics are retained at the adapter boundary, never returned to a caller.
        pass
    return {"status": "RECOVERY_REQUESTED"}
