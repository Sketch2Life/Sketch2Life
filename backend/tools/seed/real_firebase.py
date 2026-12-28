"""Demo logins in a developer's own Firebase project, for the default compose stack.

The seed process keeps its application settings free of any provider (see ``guard``), so the
project values arrive in ``S2L_SEED_FIREBASE_*`` variables of its own. Local only: deployed
environments never run the seed. Missing accounts are created; an existing account is never
changed, and an email or UID already used by somebody else stops the seed.
"""
from __future__ import annotations

import json
import os
from urllib.request import Request, urlopen

from sketch2life.infrastructure.identity.firebase_admin_app import decode_firebase_admin_json
from tools.seed.stage_common import StageError

APP_NAME = "s2l-local-seed"
SIGN_IN_PATH = "identitytoolkit.googleapis.com/v1/accounts:signInWithPassword"


def enabled() -> bool:
    return os.environ.get("S2L_SEED_REAL_FIREBASE") == "1"


def project() -> str:
    return os.environ.get("S2L_SEED_FIREBASE_PROJECT_ID", "")


def missing_settings() -> list[str]:
    names = (
        "S2L_SEED_FIREBASE_PROJECT_ID",
        "S2L_SEED_FIREBASE_ADMIN_JSON_BASE64",
        "S2L_SEED_FIREBASE_API_KEY",
        "S2L_DEMO_PASSWORD",
    )
    return [name for name in names if not os.environ.get(name, "").strip()]


def _app():
    import firebase_admin
    from firebase_admin import credentials

    try:
        return firebase_admin.get_app(APP_NAME)
    except ValueError:
        try:
            info = decode_firebase_admin_json(
                os.environ["S2L_SEED_FIREBASE_ADMIN_JSON_BASE64"].strip(), project()
            )
            return firebase_admin.initialize_app(
                credentials.Certificate(info), {"projectId": project()}, name=APP_NAME
            )
        except Exception:
            # SDK details can carry credential content.
            raise StageError("FIREBASE_ADMIN_NOT_USABLE") from None


def ensure_account(uid: str, email: str, name: str, password: str, *, create: bool = True) -> None:
    from firebase_admin import auth

    app = _app()
    found = []
    for lookup, value in ((auth.get_user, uid), (auth.get_user_by_email, email)):
        try:
            found.append(lookup(value, app=app))
        except auth.UserNotFoundError:
            continue
        except Exception:
            raise StageError("FIREBASE_REQUEST_FAILED") from None
    if any(user.uid != uid or (user.email or "").lower() != email.lower() for user in found):
        raise StageError("FIREBASE_ACCOUNT_CONFLICT")
    if found or not create:
        return
    try:
        auth.create_user(
            uid=uid, email=email, display_name=name, password=password,
            email_verified=True, app=app,
        )
    except Exception:
        raise StageError("FIREBASE_CREATE_FAILED") from None


def sign_in(email: str, password: str) -> str:
    emulator = os.environ.get("FIREBASE_AUTH_EMULATOR_HOST", "")
    base = f"http://{emulator}/" if emulator else "https://"
    key = os.environ["S2L_SEED_FIREBASE_API_KEY"]
    body = {"email": email, "password": password, "returnSecureToken": True}
    request = Request(f"{base}{SIGN_IN_PATH}?key={key}", data=json.dumps(body).encode("utf-8"),
                      headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=20) as response:  # noqa: S310 - fixed hosts
            return str(json.load(response)["idToken"])
    except Exception:
        # A failure here usually means the account exists with another password. The URL
        # holds the API key, so the original error is not passed on.
        raise StageError("FIREBASE_SIGN_IN_FAILED") from None
