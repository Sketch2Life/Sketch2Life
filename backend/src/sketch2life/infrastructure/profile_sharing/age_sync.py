"""Keep a class (managed) profile age equal to a shared Parent age (FEAT-116).

Only a grant that is ACTIVE, unexpired and carries the opt-in ``AGE_MONTHS`` field syncs. A sync
appends one immutable managed profile revision and moves the projection, the head and the audit
row in the caller's transaction, exactly like a Teacher edit. The author and the audit actor are
the provenance marker ``PARENT_SHARE_SYNC``: the Parent identity is never written into a record
of the organization.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from sketch2life.domain.be1_profile_revisions import (
    BAND_VERSION,
    HASH_VERSION,
    MAX_EDIT_AGE_MONTHS,
    MIN_AGE_MONTHS,
    age_band,
    revision_hash,
)
from sketch2life.domain.profile_sharing import ShareField
from sketch2life.infrastructure.persistence.be1_models import (
    ClassroomModel,
    ConsentRecordModel,
    DataLifecycleRequestModel,
    ManagedProfileModel,
    ProfileRevisionModel,
)
from sketch2life.infrastructure.persistence.core_models import CoreAuditEntryModel
from sketch2life.infrastructure.profile_sharing.tables import PROFILE_SHARE_GRANTS

PARENT_SHARE_SYNC_AUTHOR = "PARENT_SHARE_SYNC"
PARENT_SHARE_SYNC_ACTION = "profile.parent_share_age_sync"

_GRANTS = PROFILE_SHARE_GRANTS


def grant_shares_exact_age(granted_fields: Sequence[object]) -> bool:
    return ShareField.AGE_MONTHS.value in granted_fields


def managed_profile_accepts_sync(
    db: Session, profile: ManagedProfileModel, *, real_data_enabled: bool
) -> bool:
    """The write rule of a Teacher edit, without a Teacher: active, released and not withdrawn.

    A pending deletion or a revoked consent stops the sync, a legacy age above 120 months stays
    read-only, and a ``REAL`` profile needs the real-data switch and an effective consent.
    """
    if profile.state != "active" or profile.age_months > MAX_EDIT_AGE_MONTHS:
        return False
    pending_deletion = db.scalar(
        select(
            exists().where(
                DataLifecycleRequestModel.request_type == "delete",
                DataLifecycleRequestModel.state != "completed",
                DataLifecycleRequestModel.target_ref.in_(
                    (profile.child_id, profile.class_id, profile.organization_id)
                ),
            )
        )
    )
    if pending_deletion:
        return False
    if profile.data_origin == "SYNTHETIC_DEV":
        return True
    if profile.data_origin != "REAL" or not real_data_enabled:
        return False
    if profile.consent_purpose_ref is None:
        return False
    latest = db.scalar(
        select(ConsentRecordModel.state)
        .where(
            ConsentRecordModel.organization_id == profile.organization_id,
            ConsentRecordModel.class_id == profile.class_id,
            ConsentRecordModel.child_id == profile.child_id,
            ConsentRecordModel.purpose_ref == profile.consent_purpose_ref,
        )
        .order_by(ConsentRecordModel.recorded_at.desc(), ConsentRecordModel.state.desc())
        .limit(1)
    )
    return latest == "effective"


def apply_shared_age(db: Session, profile: ManagedProfileModel, age_months: int) -> bool:
    """Append one revision that sets the managed age; False (and no write) when it is equal.

    The caller holds the row lock of ``profile`` and owns the transaction.
    """
    if isinstance(age_months, bool) or not isinstance(age_months, int):
        return False
    if not MIN_AGE_MONTHS <= age_months <= MAX_EDIT_AGE_MONTHS:
        return False
    if profile.age_months == age_months:
        return False
    head = db.scalar(
        select(ProfileRevisionModel).where(
            ProfileRevisionModel.child_id == profile.child_id,
            ProfileRevisionModel.profile_revision_id == profile.current_profile_revision_id,
        )
    )
    if head is None:  # the database guarantees a head; never write without one
        return False
    band = age_band(age_months)
    revision_no = profile.profile_revision_no + 1
    interests = list(head.structured_interests)
    revision = ProfileRevisionModel(
        profile_revision_id=str(uuid4()),
        child_id=profile.child_id,
        revision_no=revision_no,
        display_name=head.display_name,
        age_months=age_months,
        age_band_version=None if band is None else BAND_VERSION,
        age_band_code=None if band is None else band[1],
        structured_interests=interests,
        authored_by=PARENT_SHARE_SYNC_AUTHOR,
        revision_hash_version=HASH_VERSION,
        revision_hash=revision_hash(
            child_id=profile.child_id,
            revision_no=revision_no,
            display_name=head.display_name,
            age_months=age_months,
            structured_interests=interests,
        ),
    )
    db.add(revision)
    # The projection of the head; `age_revision` moves with the age (FR-C-05).
    profile.age_months = age_months
    profile.age_revision = profile.age_revision + 1
    profile.current_profile_revision_id = revision.profile_revision_id
    profile.profile_revision_no = revision_no
    db.add(
        CoreAuditEntryModel(
            audit_id=str(uuid4()),
            organization_id=profile.organization_id,
            actor_ref=PARENT_SHARE_SYNC_AUTHOR,
            action=PARENT_SHARE_SYNC_ACTION,
            resource_type="child_profile",
            resource_id=profile.child_id,
            decision="allowed",
        )
    )
    return True


def sync_shared_age_for_parent_profile(
    db: Session,
    *,
    parent_profile_id: UUID,
    data_origin: str,
    age_months: int,
    now: datetime,
    real_data_enabled: bool,
) -> int:
    """After a Parent saved an age: move every class profile linked by an AGE_MONTHS grant.

    Runs in the caller's transaction, after the Parent profile row lock. Returns the number of
    class profiles that received a revision.
    """
    rows = db.execute(
        select(
            _GRANTS.c.organization_ref,
            _GRANTS.c.class_ref,
            _GRANTS.c.managed_profile_ref,
            _GRANTS.c.granted_fields,
        )
        .where(
            _GRANTS.c.parent_profile_id == parent_profile_id,
            _GRANTS.c.state == "ACTIVE",
            _GRANTS.c.expires_at > now,
            _GRANTS.c.data_origin == data_origin,
        )
        .order_by(_GRANTS.c.managed_profile_ref)
    ).mappings().all()
    changed = 0
    for row in rows:
        if not grant_shares_exact_age(row["granted_fields"]):
            continue
        class_state = db.scalar(
            select(ClassroomModel.state)
            .where(
                ClassroomModel.organization_id == row["organization_ref"],
                ClassroomModel.class_id == row["class_ref"],
            )
            .with_for_update(read=True)
        )
        if class_state != "active":
            continue
        profile = db.scalar(
            select(ManagedProfileModel)
            .where(
                ManagedProfileModel.organization_id == row["organization_ref"],
                ManagedProfileModel.class_id == row["class_ref"],
                ManagedProfileModel.child_id == row["managed_profile_ref"],
                ManagedProfileModel.state == "active",
                ManagedProfileModel.data_origin == data_origin,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if profile is None:
            continue
        if not managed_profile_accepts_sync(db, profile, real_data_enabled=real_data_enabled):
            continue
        if apply_shared_age(db, profile, age_months):
            changed += 1
    return changed


__all__ = [
    "PARENT_SHARE_SYNC_ACTION",
    "PARENT_SHARE_SYNC_AUTHOR",
    "apply_shared_age",
    "grant_shares_exact_age",
    "managed_profile_accepts_sync",
    "sync_shared_age_for_parent_profile",
]
