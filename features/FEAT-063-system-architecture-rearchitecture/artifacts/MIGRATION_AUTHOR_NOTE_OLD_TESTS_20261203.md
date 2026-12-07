# Note for the migration author: red migration tests (2026-12-03)

Source: owner decision 3 on the old-test report (`approvals/TASK_APPROVAL.md`, "Decisions on the old-test report").
No migration was edited. Prefer a new forward revision over editing a revision that may already have run elsewhere.

## 1. `20261126_as_0003` (2 red tests)

File of the tests: `backend/tests/unit/test_activity_set_receipt_operation_migration.py`.

- `test_revision_keeps_the_full_receipt_operation_union`: the test requires `RECEIPT_OPERATIONS_BEFORE` to equal
  `20261122_t6c_0001.RECEIPT_OPERATIONS_AFTER`, and `AFTER == BEFORE` with 17 operations. In `HEAD`, the t6c list
  already holds `GENERATE_ACTIVITY_SET`; `as_0003.RECEIPT_OPERATIONS_BEFORE` has 16 entries and does not.
- `test_upgrade_converts_legacy_profile_reference_types_without_skipping_values`: the test expects `as_0003` to run
  `ALTER COLUMN source_profile_revision_ref TYPE uuid`, `ALTER COLUMN parent_profile_id TYPE uuid` and
  `ADD CONSTRAINT fk_parent_profile_share_profile`. `HEAD` has none of these in `as_0003`.
- Schema effect: `20261112_parent_story_context` creates `story.run_inputs.source_profile_revision_ref` as
  `varchar(36)`; a fresh upgrade leaves it so, while `story_run_lite/tables.py` declares it as `uuid`.

Open for the author: put the type conversion (and the share foreign key, where a database lacks it) in a new forward
revision, check existing values before the cast, and then point the two tests at that revision.

## 2. Two revisions with `depends_on = None`

`20261120_b1_0001` (story voice) and `20261123_as_0001` (story activity selections). Earlier tests expected
`20261112_parent_audio_transcripts` and `20261122_parent_activity_selection`. The tests were re-pinned to `None` so
that they describe `HEAD`. If either revision really needs the other branch to be applied first, express that in a new
forward revision (or confirm that `None` is intended).
