"""Permit erasure only on deleted Parent profiles, retaining the profile identity."""

from alembic import op

revision = "20270101_child_media_retention"
down_revision = "20261123_parent_topic_rotation"
branch_labels = None
depends_on = ("20261121_psn_0001",)

_GUARDS = {
    "reject_profile_revision_mutation": "Parent profile revisions are immutable",
    "refuse_profile_support_needs_delete": "PARENT_PROFILE_SUPPORT_NEEDS_DELETE_FORBIDDEN",
}


def _guards(*, allow_purge: bool) -> None:
    exception = (
        """
      IF TG_OP = 'DELETE' AND EXISTS (
        SELECT 1 FROM parent.child_profiles p
        WHERE p.parent_profile_id = OLD.parent_profile_id
          AND p.state = 'DELETED' AND p.deleted_at IS NOT NULL
          AND p.current_revision_no IS NULL
      ) THEN
        RETURN OLD;
      END IF;
    """
        if allow_purge
        else ""
    )
    for function, message in _GUARDS.items():
        op.execute(f"""
            CREATE OR REPLACE FUNCTION parent.{function}() RETURNS trigger
            LANGUAGE plpgsql AS $$
            BEGIN
              {exception}
              RAISE EXCEPTION '{message}' USING ERRCODE = 'integrity_constraint_violation';
            END;
            $$
        """)


def upgrade() -> None:
    # The composite FK otherwise requires retaining the current personal snapshot.
    op.alter_column("child_profiles", "current_revision_no", schema="parent", nullable=True)
    op.create_check_constraint(
        "ck_parent_profile_revision_or_tombstone",
        "child_profiles",
        "current_revision_no IS NOT NULL OR (state = 'DELETED' AND deleted_at IS NOT NULL)",
        schema="parent",
    )
    _guards(allow_purge=True)


def downgrade() -> None:
    # NOT NULL deliberately refuses a downgrade after irreversible erasure.
    op.alter_column("child_profiles", "current_revision_no", schema="parent", nullable=False)
    op.drop_constraint(
        "ck_parent_profile_revision_or_tombstone", "child_profiles", type_="check", schema="parent"
    )
    _guards(allow_purge=False)
