"""FEAT-116: the opt-in exact age share field, the class age sync and the derived age band."""

from __future__ import annotations

import ast
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

import pytest
from sqlalchemy import CheckConstraint
from sqlalchemy.orm import Session

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.contracts.schemas.profile_sharing import (
    Be1ParentSharedProfileV1,
    CreateShareGrantRequestV1,
)
from sketch2life.domain.be1_profile_revisions import revision_hash
from sketch2life.domain.profile_sharing import (
    ALLOWED_FIELDS,
    REFUSED_FIELDS,
    ShareFieldError,
    normalize_granted_fields,
)
from sketch2life.infrastructure.persistence.be1_models import (
    ManagedProfileModel,
    ProfileRevisionModel,
)
from sketch2life.infrastructure.persistence.core_models import CoreAuditEntryModel
from sketch2life.infrastructure.profile_sharing import age_sync
from sketch2life.infrastructure.profile_sharing.age_sync import (
    PARENT_SHARE_SYNC_ACTION,
    PARENT_SHARE_SYNC_AUTHOR,
    apply_shared_age,
    grant_shares_exact_age,
    managed_profile_accepts_sync,
    sync_shared_age_for_parent_profile,
)
from sketch2life.infrastructure.profile_sharing.service import read_teacher_shared_profile
from sketch2life.infrastructure.profile_sharing.tables import PROFILE_SHARE_GRANTS

_BACKEND = Path(__file__).resolve().parents[2]
_MIGRATION = _BACKEND / "alembic" / "versions" / "20261208_sh_0002_share_grant_age_months.py"
_NOW = datetime(2026, 12, 8, 9, tzinfo=UTC)
_PARENT_PROFILE_ID = UUID(int=7)


class _Result:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def mappings(self) -> _Result:
        return self

    def first(self) -> dict[str, Any] | None:
        return self._rows[0] if self._rows else None

    def all(self) -> list[dict[str, Any]]:
        return list(self._rows)


class _Db:
    """A scripted session: `scalar` and `execute` answer in order; `add` records the writes."""

    def __init__(self, *, scalars: list[Any], executes: list[list[dict[str, Any]]] | None = None):
        self._scalars = list(scalars)
        self._executes = list(executes or [])
        self.added: list[Any] = []

    def scalar(self, _statement: object) -> Any:
        return self._scalars.pop(0)

    def execute(self, _statement: object) -> _Result:
        return _Result(self._executes.pop(0))

    def add(self, row: object) -> None:
        self.added.append(row)

    def rollback(self) -> None:  # pragma: no cover - only on a database error
        raise AssertionError("unexpected rollback")

    @property
    def unused(self) -> int:
        return len(self._scalars) + len(self._executes)


def _session(db: _Db) -> Session:
    return cast(Session, db)


def _managed(age_months: int = 60, **changes: Any) -> ManagedProfileModel:
    values: dict[str, Any] = {
        "child_id": "child-1",
        "organization_id": "org-1",
        "class_id": "class-1",
        "display_name": "Bé Na",
        "age_months": age_months,
        "age_revision": 1,
        "age_source": "SYNTHETIC_FIXTURE",
        "data_origin": "SYNTHETIC_DEV",
        "state": "active",
        "created_by": "teacher-1",
        "current_profile_revision_id": "rev-1",
        "profile_revision_no": 1,
        "consent_purpose_ref": None,
    }
    values.update(changes)
    return ManagedProfileModel(**values)


def _head(age_months: int = 60) -> ProfileRevisionModel:
    return ProfileRevisionModel(
        profile_revision_id="rev-1",
        child_id="child-1",
        revision_no=1,
        display_name="Bé Na",
        age_months=age_months,
        age_band_version=1,
        age_band_code="AGE_36_71",
        structured_interests=["khủng long"],
        authored_by="teacher-1",
        revision_hash_version=1,
        revision_hash="0" * 64,
    )


# --- the field ----------------------------------------------------------------------------


def test_age_months_is_an_allowed_opt_in_field_and_sensitive_fields_stay_refused() -> None:
    assert "AGE_MONTHS" in ALLOWED_FIELDS
    assert "AGE_MONTHS" not in REFUSED_FIELDS
    assert normalize_granted_fields(["AGE_MONTHS", "DISPLAY_NAME"]) == (
        "AGE_MONTHS",
        "DISPLAY_NAME",
    )
    for refused in ("SUPPORT_NEEDS", "CONTEXT_ENTRIES"):
        with pytest.raises(ShareFieldError) as error:
            normalize_granted_fields([refused])
        assert error.value.code == "NOT_SUPPORTED"


def test_contract_accepts_four_fields_and_projects_age_months() -> None:
    request = CreateShareGrantRequestV1(
        profile_id=_PARENT_PROFILE_ID,
        granted_fields=["DISPLAY_NAME", "AGE_BAND", "INTERESTS_SUMMARY", "AGE_MONTHS"],
    )
    assert len(request.granted_fields) == 4
    schema = CreateShareGrantRequestV1.model_json_schema()["properties"]["granted_fields"]
    assert schema["maxItems"] == 4
    assert "AGE_MONTHS" in schema["items"]["enum"]
    shared = Be1ParentSharedProfileV1.model_validate(
        {
            "share_grant_id": str(UUID(int=1)),
            "child_id": "child-1",
            "granted_fields": ["AGE_MONTHS"],
            "expires_at": _NOW.isoformat(),
            "fields": {"age_months": 48},
        }
    )
    assert shared.fields.age_months == 48
    assert shared.model_dump(exclude_unset=True)["fields"] == {"age_months": 48}


def test_table_and_migration_widen_the_granted_fields_check() -> None:
    check = next(
        constraint
        for constraint in PROFILE_SHARE_GRANTS.constraints
        if isinstance(constraint, CheckConstraint) and constraint.name == "ck_psg_fields"
    )
    text = str(check.sqltext)
    assert "BETWEEN 1 AND 4" in text and '"AGE_MONTHS"' in text

    raw = _MIGRATION.read_bytes()
    source = raw.decode("ascii")
    assert b"\r\n" not in raw
    constants: dict[str, object] = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in {"revision", "down_revision", "depends_on", "branch_labels"}:
                constants[name] = ast.literal_eval(node.value)
    assert constants == {
        "revision": "20261208_sh_0002",
        "down_revision": "20261126_dc_0001",
        "branch_labels": None,
        "depends_on": None,
    }
    assert "BETWEEN 1 AND 4" in source and '\\"AGE_MONTHS\\"' in source
    downgrade = source.split("def downgrade()", 1)[1]
    assert "downgrade refused" in downgrade and "BETWEEN 1 AND 3" in source


# --- the sync -----------------------------------------------------------------------------


def test_apply_shared_age_appends_a_revision_moves_the_head_and_audits() -> None:
    profile = _managed(age_months=60)
    db = _Db(scalars=[_head(60)])

    assert apply_shared_age(_session(db), profile, 48) is True

    revision = next(row for row in db.added if isinstance(row, ProfileRevisionModel))
    assert revision.revision_no == 2
    assert revision.age_months == 48
    assert (revision.age_band_version, revision.age_band_code) == (1, "AGE_36_71")
    assert revision.display_name == "Bé Na"
    assert revision.structured_interests == ["khủng long"]
    assert revision.authored_by == PARENT_SHARE_SYNC_AUTHOR
    assert revision.revision_hash == revision_hash(
        child_id="child-1",
        revision_no=2,
        display_name="Bé Na",
        age_months=48,
        structured_interests=["khủng long"],
    )
    assert profile.age_months == 48
    assert profile.age_revision == 2
    assert profile.profile_revision_no == 2
    assert profile.current_profile_revision_id == revision.profile_revision_id
    audit = next(row for row in db.added if isinstance(row, CoreAuditEntryModel))
    assert audit.action == PARENT_SHARE_SYNC_ACTION
    assert audit.actor_ref == PARENT_SHARE_SYNC_AUTHOR
    assert audit.organization_id == "org-1"
    assert (audit.resource_type, audit.resource_id) == ("child_profile", "child-1")


def test_apply_shared_age_skips_an_equal_age_and_a_value_outside_the_range() -> None:
    profile = _managed(age_months=48)
    db = _Db(scalars=[])
    assert apply_shared_age(_session(db), profile, 48) is False
    assert apply_shared_age(_session(db), profile, 35) is False
    assert apply_shared_age(_session(db), profile, 72) is False
    assert apply_shared_age(_session(db), profile, 121) is False
    assert db.added == []
    assert (profile.age_months, profile.profile_revision_no, profile.age_revision) == (48, 1, 1)


def test_sync_rule_refuses_withdrawn_quarantined_and_unreleased_profiles() -> None:
    assert managed_profile_accepts_sync(
        _session(_Db(scalars=[False])), _managed(), real_data_enabled=False
    )
    # A pending deletion.
    assert not managed_profile_accepts_sync(
        _session(_Db(scalars=[True])), _managed(), real_data_enabled=True
    )
    # A legacy age above 120 months is read-only; an inactive profile is never written.
    assert not managed_profile_accepts_sync(
        _session(_Db(scalars=[])), _managed(age_months=130), real_data_enabled=True
    )
    assert not managed_profile_accepts_sync(
        _session(_Db(scalars=[])), _managed(state="archived"), real_data_enabled=True
    )
    real = {"data_origin": "REAL", "consent_purpose_ref": "purpose-1"}
    # REAL: the real-data switch, then the newest consent record of the purpose.
    assert not managed_profile_accepts_sync(
        _session(_Db(scalars=[False])), _managed(**real), real_data_enabled=False
    )
    assert not managed_profile_accepts_sync(
        _session(_Db(scalars=[False, "revoked"])), _managed(**real), real_data_enabled=True
    )
    assert managed_profile_accepts_sync(
        _session(_Db(scalars=[False, "effective"])), _managed(**real), real_data_enabled=True
    )


def _grant_row(fields: list[str]) -> dict[str, Any]:
    return {
        "organization_ref": "org-1",
        "class_ref": "class-1",
        "managed_profile_ref": "child-1",
        "granted_fields": fields,
    }


def test_parent_save_syncs_only_grants_that_carry_age_months() -> None:
    assert grant_shares_exact_age(["AGE_MONTHS"]) is True
    assert grant_shares_exact_age(["AGE_BAND", "DISPLAY_NAME"]) is False

    # A grant without AGE_MONTHS: no class lock, no profile read, no write.
    db = _Db(scalars=[], executes=[[_grant_row(["AGE_BAND", "DISPLAY_NAME"])]])
    changed = sync_shared_age_for_parent_profile(
        _session(db),
        parent_profile_id=_PARENT_PROFILE_ID,
        data_origin="SYNTHETIC_DEV",
        age_months=48,
        now=_NOW,
        real_data_enabled=False,
    )
    assert changed == 0 and db.added == [] and db.unused == 0

    profile = _managed(age_months=60)
    db = _Db(
        # class state, locked profile, pending deletion, head revision
        scalars=["active", profile, False, _head(60)],
        executes=[[_grant_row(["AGE_MONTHS", "DISPLAY_NAME"])]],
    )
    changed = sync_shared_age_for_parent_profile(
        _session(db),
        parent_profile_id=_PARENT_PROFILE_ID,
        data_origin="SYNTHETIC_DEV",
        age_months=48,
        now=_NOW,
        real_data_enabled=False,
    )
    assert changed == 1 and db.unused == 0
    assert profile.age_months == 48 and profile.profile_revision_no == 2


def test_parent_save_skips_a_class_that_is_not_active_and_a_missing_profile() -> None:
    db = _Db(scalars=["suspended"], executes=[[_grant_row(["AGE_MONTHS"])]])
    assert (
        sync_shared_age_for_parent_profile(
            _session(db),
            parent_profile_id=_PARENT_PROFILE_ID,
            data_origin="SYNTHETIC_DEV",
            age_months=48,
            now=_NOW,
            real_data_enabled=False,
        )
        == 0
    )
    db = _Db(scalars=["active", None], executes=[[_grant_row(["AGE_MONTHS"])]])
    assert (
        sync_shared_age_for_parent_profile(
            _session(db),
            parent_profile_id=_PARENT_PROFILE_ID,
            data_origin="SYNTHETIC_DEV",
            age_months=48,
            now=_NOW,
            real_data_enabled=False,
        )
        == 0
    )
    assert db.added == []


def test_sync_module_has_no_http_layer_import() -> None:
    source = Path(age_sync.__file__).read_text(encoding="utf-8")
    assert "interfaces" not in source and "fastapi" not in source


# --- the projection -----------------------------------------------------------------------


def _read(fields: list[str], *, age_months: int, band: tuple[str, str] | None = None) -> Any:
    grant = {
        "share_grant_id": UUID(int=1),
        "parent_profile_id": _PARENT_PROFILE_ID,
        "granted_fields": fields,
        "expires_at": _NOW + timedelta(days=30),
    }
    parent_profile = SimpleNamespace(parent_profile_id=_PARENT_PROFILE_ID, current_revision_no=3)
    revision = SimpleNamespace(
        display_name="Na",
        age_months=age_months,
        age_band_ref=None if band is None else band[0],
        age_band_version=None if band is None else band[1],
        interests_summary="vẽ",
    )
    db = _Db(scalars=[parent_profile, revision], executes=[[grant]])
    principal = VerifiedPrincipal(subject="teacher-1", issuer="unit", roles=frozenset())
    body = read_teacher_shared_profile(
        _session(db),
        principal,
        organization_id="org-1",
        class_id="class-1",
        child_id="child-1",
        profile=_managed(),
        now=_NOW,
    )
    return body["fields"]


def test_projection_derives_the_band_from_the_parent_age_when_none_is_stored() -> None:
    assert _read(["AGE_BAND"], age_months=48) == {
        "age_band": {"band_ref": "age-36-71-months-v1", "band_version": "1"}
    }
    assert _read(["AGE_BAND"], age_months=72)["age_band"]["band_ref"] == "age-72-107-months-v1"
    assert _read(["AGE_BAND"], age_months=120)["age_band"]["band_ref"] == "age-108-120-months-v1"
    # A stored band still wins.
    assert _read(["AGE_BAND"], age_months=48, band=("stored-ref", "7")) == {
        "age_band": {"band_ref": "stored-ref", "band_version": "7"}
    }


def test_projection_exposes_exact_months_only_for_an_age_months_grant() -> None:
    without = _read(["AGE_BAND", "DISPLAY_NAME", "INTERESTS_SUMMARY"], age_months=48)
    assert "age_months" not in without
    assert set(without) == {"age_band", "display_name", "interests_summary"}
    assert _read(["AGE_MONTHS"], age_months=48) == {"age_months": 48}
    Be1ParentSharedProfileV1.model_validate(
        {
            "share_grant_id": str(UUID(int=1)),
            "child_id": "child-1",
            "granted_fields": ["AGE_BAND", "AGE_MONTHS"],
            "expires_at": _NOW.isoformat(),
            "fields": _read(["AGE_BAND", "AGE_MONTHS"], age_months=48),
        }
    )
