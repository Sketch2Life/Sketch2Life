import pytest

from tools.seed.guard import SeedGuardError, check_target


def test_compose_target_is_explicit_and_narrow():
    env = {"S2L_SEED_DATABASE_URL": "postgresql+psycopg://u:p@postgres:5432/frc08_demo_seed"}
    with pytest.raises(SeedGuardError):
        check_target(env)
    env.update(S2L_LOCAL_DEMO="1", SKETCH2LIFE_ENV="local")
    assert check_target(env).host == "postgres"
    for host in ("example.com", "postgres.example.com"):
        env["S2L_SEED_DATABASE_URL"] = f"postgresql+psycopg://u:p@{host}:5432/frc08_demo_seed"
        with pytest.raises(SeedGuardError):
            check_target(env)


def test_plain_database_name_only_inside_the_flagged_compose_stack():
    flagged = {"S2L_LOCAL_DEMO": "1", "SKETCH2LIFE_ENV": "local"}
    url = "S2L_SEED_DATABASE_URL"
    inside = {url: "postgresql+psycopg://u:p@postgres:5432/sketch2life"}
    assert check_target({**inside, **flagged}).database == "sketch2life"
    for env in (
        inside,
        {url: "postgresql+psycopg://u:p@127.0.0.1:55433/sketch2life", **flagged},
        {url: "postgresql+psycopg://u:p@example.com:5432/sketch2life", **flagged},
    ):
        with pytest.raises(SeedGuardError):
            check_target(env)


def test_emulator_recreates_missing_accounts_and_rejects_conflicts(monkeypatch):
    from tools.seed import data, run_all
    from tools.seed.stage_common import StageError

    uid = next(iter(data.DEMO_ACCOUNT_PROFILES))
    email, name = data.DEMO_ACCOUNT_PROFILES[uid]
    monkeypatch.setattr(data, "DEMO_ACCOUNT_PROFILES", {uid: (email, name)})
    calls = []

    def emulator(path, body):
        calls.append((path, body))
        if path.endswith(":lookup"):
            return {}
        return {"localId": uid}

    monkeypatch.setattr(run_all, "emulator_call", emulator)
    run_all.ensure_logins("demo-password")
    assert len(calls) == 3 and calls[-1][1]["localId"] == uid

    def conflicting(_path, _body):
        return {"users": [{"localId": "someone-else", "email": email}]}

    monkeypatch.setattr(run_all, "emulator_call", conflicting)
    with pytest.raises(StageError, match="EMULATOR_ACCOUNT_CONFLICT"):
        run_all.ensure_logins("demo-password")


def test_emulator_refreshes_existing_account(monkeypatch):
    from tools.seed import data, run_all

    uid = next(iter(data.DEMO_ACCOUNT_PROFILES))
    email, name = data.DEMO_ACCOUNT_PROFILES[uid]
    monkeypatch.setattr(data, "DEMO_ACCOUNT_PROFILES", {uid: (email, name)})
    calls = []

    def emulator(path, body):
        calls.append((path, body))
        if path.endswith(":lookup"):
            return {"users": [{"localId": uid, "email": email}]}
        return {"localId": uid}

    monkeypatch.setattr(run_all, "emulator_call", emulator)
    run_all.ensure_logins("new-password")
    assert calls[-1][0].endswith("accounts:update")
    assert calls[-1][1]["password"] == "new-password"


def test_teacher_quota_uses_settled_non_expiring_top_up(monkeypatch):
    from datetime import UTC, datetime

    from tools.seed import data
    from tools.seed import s13_system_demo as stage

    actions = []

    class Session:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def rollback(self):
            pass

    class Commerce:
        def __init__(self, *_args, **_kwargs):
            pass

        def save_product(self, product, key):
            return {"offer_id": product["owner_kind"]}

        def ensure_monthly_included_grant(self, owner, _month):
            units = 2 if owner[0] == "PARENT_ACCOUNT" else 8
            return {"units": units}

        def allocate(self, **kwargs):
            actions.append(("allocate", kwargs))

    class Billing:
        def __init__(self, *_args, **_kwargs):
            pass

        def create_invoice(self, payload, _key):
            actions.append(("invoice", payload))
            return {"invoice_id": "invoice", "revision": 1, "amount_vnd": 100}

        def settle(self, _invoice_id, payload, _revision, _key):
            actions.append(("settle", payload))

    monkeypatch.setattr(stage, "QuotaCommerceService", Commerce)
    monkeypatch.setattr(stage, "SandboxBillingService", Billing)
    stage._seed_products_and_quota(Session, datetime(2026, 12, 5, tzinfo=UTC))
    assert [action for action, _ in actions] == ["invoice", "settle", "allocate"]
    assert actions[0][1]["offer_id"] == "ORGANIZATION"
    assert actions[1][1]["paid"] is True
    assert actions[2][1]["teacher_ref"] == data.ORG_A_TEACHERS[0]
    assert actions[2][1]["units"] >= 5


def test_s10_preserves_missing_reference_error(monkeypatch):
    from contextlib import nullcontext

    from tools.seed import s10_inbox
    from tools.seed.stage_common import StageError

    class Engine:
        def connect(self):
            return nullcontext(object())

    def fail(_factory):
        raise StageError("S10_REFERENCE_MISSING")

    monkeypatch.setattr(s10_inbox, "count_stage_rows", lambda _connection: {})
    monkeypatch.setattr(s10_inbox, "create_core_session_factory", lambda _engine: object())
    monkeypatch.setattr(s10_inbox, "seed_inbox", fail)
    with pytest.raises(StageError, match="S10_REFERENCE_MISSING"):
        s10_inbox.run_s10(Engine())
