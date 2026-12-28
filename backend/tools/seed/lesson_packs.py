"""Publish the repository's lesson packs into the local demo, once.

Run by the ``seed-lessons`` service after the API is healthy. The packs go through the same
admin API as in production (create, submit, approve, publish), with a second local reviewer
account because an author cannot approve their own lesson. Local synthetic data only.
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import Request, urlopen

import httpx
import sqlalchemy as sa

from sketch2life.infrastructure.lesson_library.lesson_packs import load_packs
from tools.apply_lesson_packs import publish, published_hashes
from tools.seed import data, real_firebase
from tools.seed.run_all import ISSUER, PROJECT, emulator_call, ensure_logins
from tools.seed.stage_common import open_guarded_engine

API = os.environ.get("S2L_SEED_API_URL", "http://api:8000")
SIGN_IN = (
    "http://firebase-auth:9099/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword"
    "?key=fake-api-key"
)
MARKER = Path("/demo-state/lessons-complete")
PACKS = Path(__file__).resolve().parents[2] / "src/sketch2life/resources/lesson_packs"
REVIEWER = "qt-duyet-local"
REVIEWER_EMAIL = "reviewer.local@sketch2life.com.test"


def _ensure_reviewer(password: str) -> None:
    issuer = ISSUER
    accounts = f"projects/{PROJECT}/accounts"
    if real_firebase.enabled():
        issuer = f"https://securetoken.google.com/{real_firebase.project()}"
        real_firebase.ensure_account(REVIEWER, REVIEWER_EMAIL, "Local reviewer", password)
    elif not emulator_call(f"{accounts}:lookup", {"localId": [REVIEWER]}).get("users"):
        emulator_call(accounts, {
            "localId": REVIEWER, "email": REVIEWER_EMAIL, "password": password,
            "emailVerified": True, "displayName": "Local reviewer",
        })
    identity = sa.text(
        "insert into be1_adult_identities (subject, issuer, state, created_at, account_id, "
        "account_role, role_revision, email_verification_required) values "
        "(:subject, :issuer, 'active', :now, :account, 'platform_admin', 1, false) "
        "on conflict do nothing"
    )
    grant = sa.text(
        "insert into identity_permission_grants (subject, permission, active, revision, "
        "granted_by) values (:subject, 'content_admin', true, 1, :by) on conflict do nothing"
    )
    engine = open_guarded_engine()
    try:
        with engine.begin() as connection:
            connection.execute(identity, {
                "subject": REVIEWER, "issuer": issuer, "now": datetime.now(UTC),
                "account": str(uuid.uuid5(uuid.NAMESPACE_URL, REVIEWER)),
            })
            for subject in (data.PLATFORM_ADMIN_SUBJECT, REVIEWER):
                connection.execute(grant, {"subject": subject, "by": data.PLATFORM_ADMIN_SUBJECT})
    finally:
        engine.dispose()


def _token(email: str, password: str) -> str:
    if real_firebase.enabled():
        return real_firebase.sign_in(email, password)
    body = {"email": email, "password": password, "returnSecureToken": True}
    request = Request(SIGN_IN, data=json.dumps(body).encode("utf-8"),
                      headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(request, timeout=15) as response:
        return str(json.load(response)["idToken"])


def main() -> int:
    if os.environ.get("S2L_LOCAL_DEMO") != "1" or os.environ.get("SKETCH2LIFE_ENV") != "local":
        print("Lesson seed runs only in the local demo", file=sys.stderr)
        return 2
    if MARKER.is_file() and os.environ.get("S2L_SEED_LESSONS_AGAIN") != "1":
        print("Lesson packs already seeded.")
        return 0
    if real_firebase.enabled():
        if missing := real_firebase.missing_settings():
            print(f"Lesson seed skipped; set {', '.join(missing)} to load the demo data.")
            return 0
        if not Path("/demo-state/seed-complete").is_file():
            print("Lesson seed skipped: the demo data was not seeded.")
            return 0
    password = os.environ.get("S2L_DEMO_PASSWORD", "")
    ensure_logins(password)
    _ensure_reviewer(password)
    author = _token(data.DEMO_ACCOUNT_PROFILES[data.PLATFORM_ADMIN_SUBJECT][0], password)
    reviewer = _token(REVIEWER_EMAIL, password)
    failed: list[str] = []
    with httpx.Client(base_url=API, timeout=60) as client:
        published = published_hashes(client, author)
        for pack in load_packs(PACKS).values():
            if pack.content_hash in published:
                continue
            try:
                publish(client, pack, author, reviewer)
                print(f"{pack.pack_key}: published", flush=True)
            except (httpx.HTTPError, ValueError, KeyError) as exc:
                failed.append(pack.pack_key)
                print(f"{pack.pack_key}: FAILED {type(exc).__name__}", file=sys.stderr)
    if failed:
        return 1
    MARKER.write_text("complete\n", encoding="utf-8")
    print("Lesson packs seeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
