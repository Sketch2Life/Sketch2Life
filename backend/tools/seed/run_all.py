"""Seed a fresh, migrated local demo database and its Firebase emulator users.

Run from backend: python -m tools.seed.run_all. Never targets a real Firebase service.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from sketch2life.infrastructure.config.settings import CoreDatabaseSettings, Settings
from tools.seed import data
from tools.seed.guard import SeedGuardError
from tools.seed.stage_common import StageError, open_guarded_engine

PROJECT = "sketch2life-local"
EMULATOR = (
    "http://firebase-auth:9099/identitytoolkit.googleapis.com/v1"
    if os.environ.get("S2L_LOCAL_DEMO") == "1" and os.environ.get("SKETCH2LIFE_ENV") == "local"
    else "http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1"
)
RESET = (
    "docker compose -p sketch2life -f compose.yaml -f compose.demo.yaml "
    "--profile firebase-emulator down -v"
)
MARKER = Path("/demo-state/seed-complete")
ISSUER = f"https://securetoken.google.com/{PROJECT}"


def emulator_call(path: str, body: dict) -> dict:
    request = Request(
        f"{EMULATOR}/{path}",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer owner"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=15) as response:
            return json.load(response)
    except (URLError, ValueError, OSError):
        raise StageError("EMULATOR_REQUEST_FAILED") from None


def ensure_logins(password: str, *, create: bool = True) -> None:
    """Recreate missing emulator accounts; refuse any conflicting UID or email."""
    prefix = f"projects/{PROJECT}/accounts"
    for uid, (email, name) in data.DEMO_ACCOUNT_PROFILES.items():
        by_uid = emulator_call(f"{prefix}:lookup", {"localId": [uid]}).get("users", [])
        by_email = emulator_call(f"{prefix}:lookup", {"email": [email]}).get("users", [])
        if any(user.get("localId") != uid or user.get("email", "").lower() != email.lower()
               for user in (*by_uid, *by_email)):
            raise StageError("EMULATOR_ACCOUNT_CONFLICT_RESET_DEMO")
        if not create:
            continue
        body = {"localId": uid, "email": email, "displayName": name,
                "emailVerified": True, "password": password}
        response = emulator_call(f"{prefix}:update" if by_uid else prefix, body)
        if response.get("localId") != uid:
            raise StageError("EMULATOR_ACCOUNT_UPDATE_FAILED_RESET_DEMO")


def check_emulator_empty() -> None:
    """Legacy preflight used by standalone callers."""
    for uid, (email, _name) in data.DEMO_ACCOUNT_PROFILES.items():
        for query in ({"localId": [uid]}, {"email": [email]}):
            if emulator_call(f"projects/{PROJECT}/accounts:lookup", query).get("users"):
                raise StageError("EMULATOR_ACCOUNT_EXISTS_RESET_DEMO")


def create_logins(password: str) -> None:
    for uid, (email, name) in data.DEMO_ACCOUNT_PROFILES.items():
        response = emulator_call(
            f"projects/{PROJECT}/accounts",
            {"localId": uid, "email": email, "displayName": name,
             "emailVerified": True, "password": password},
        )
        if response.get("localId") != uid:
            raise StageError("EMULATOR_CREATE_FAILED_RESET_DEMO")


def main() -> int:
    password = os.environ.get("S2L_DEMO_PASSWORD", "")
    if len(password) < 6:
        print("S2L_DEMO_PASSWORD must contain at least six characters", file=sys.stderr)
        return 2
    # These settings normally read a repository .env; this runner must not read one.
    Settings.model_config["env_file"] = None
    CoreDatabaseSettings.model_config["env_file"] = None
    data.SEED_ISSUER = ISSUER
    engine = None
    current = "preflight"
    completed = 0
    try:
        engine = open_guarded_engine()
        from tools.seed import (
            s1_core,
            s7a_runs,
            s14_lifecycle,
            s14_screen_demo,
            s14_svg,
            seed2_abc,
        )

        demo = os.environ.get("S2L_LOCAL_DEMO") == "1"
        if demo:
            from alembic.config import Config

            from alembic import command

            command.upgrade(Config("alembic.ini"), "heads")
        with engine.connect() as connection:
            counts = s1_core.count_rows(connection)
        if demo and MARKER.is_file():
            if counts != data.EXPECTED_COUNTS:
                raise StageError("MARKER_DATABASE_MISMATCH_RESET_DEMO")
            ensure_logins(password)
            print("Seed already complete; emulator logins refreshed.")
            return 0
        if any(counts.values()):
            raise StageError("DATABASE_NOT_FRESH_RESET_DEMO")
        if demo:
            ensure_logins(password, create=False)
        else:
            check_emulator_empty()
        current = "s1_core"
        s1_core.run_s1(engine)
        with engine.connect() as connection:
            if s1_core.count_rows(connection) != data.EXPECTED_COUNTS:
                raise StageError("S1_COUNT_MISMATCH")
        completed += 1
        current = "s7a_runs"
        s7a_runs.run_s7a(engine)
        with engine.connect() as connection:
            if s7a_runs.count_s7a_rows(connection) != data.EXPECTED_S7A_COUNTS:
                raise StageError("S7A_COUNT_MISMATCH")
        completed += 1
        stages = (*seed2_abc.STAGES, ("s14_screen_demo", s14_screen_demo.run_s14),
                  ("s14_lifecycle", s14_lifecycle.run_s14_lifecycle),
                  ("s14_svg", s14_svg.run_s14_svg))
        for current, run in stages:
            result = run(engine)
            if not result.ok:
                raise StageError("STAGE_COUNT_MISMATCH")
            completed += 1
            print(f"{current}: ok", flush=True)
        current = "emulator logins"
        if demo:
            ensure_logins(password)
            temporary_marker = MARKER.with_suffix(".tmp")
            temporary_marker.write_text("complete\n", encoding="utf-8")
            temporary_marker.replace(MARKER)
        else:
            create_logins(password)
        print(f"Seed complete: {completed} stages, {len(data.DEMO_ACCOUNT_PROFILES)} logins.")
        return 0
    except Exception as exc:
        detail = str(exc) if isinstance(exc, (SeedGuardError, StageError)) else type(exc).__name__
        print(
            f"Seed stopped at {current}: {detail}; {completed} stages complete. "
            f"Reset demo before retrying: {RESET}", file=sys.stderr,
        )
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
