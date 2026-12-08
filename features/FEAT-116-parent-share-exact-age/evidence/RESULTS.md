# FEAT-116 results: Parent shares the exact age (AGE_MONTHS)

Date: 2026-12-08. Branch: `chore/staging-work`. Nothing is committed or pushed.
Implementer: one Claude session (Fable 5.2), started by the coordinator session for this one job.

## Status by work item

| # | Item | Status |
|---|------|--------|
| 1 | Opt-in share field `AGE_MONTHS` (contract, domain, tables, migration, projection, OpenAPI catalog, API docs) | Done |
| 2 | Class profile age follows the Parent age (on accept and on Parent profile patch) | Done |
| 3 | `AGE_BAND` derived from the Parent `age_months` when the stored band is null | Done |
| 4 | Web: API reader, share panel, class header and class age check use the exact age | Done |
| 5 | Mobile: `AGE_MONTHS` field with label "Tuổi chính xác (tháng)", off by default | Done |
| 6 | Lesson page: distinct keys on "Chỉnh sửa" and save, and a test that "Chỉnh sửa" sends no save | Skipped on the coordinator's instruction (2026-12-08): another session's Codex run owns `TeacherApiLessonPage.tsx` and its test. Neither file was edited here. |

Migration id: `20261208_sh_0002` (down revision `20261126_dc_0001`), file
`backend/alembic/versions/20261208_sh_0002_share_grant_age_months.py`. The upgrade recreates the
CHECK `ck_psg_fields` (1 to 4 fields, `AGE_MONTHS` allowed). The downgrade refuses while a grant
holds `AGE_MONTHS`, then restores the old CHECK.

## Changed files

Backend, new:
- `backend/alembic/versions/20261208_sh_0002_share_grant_age_months.py`
- `backend/src/sketch2life/infrastructure/profile_sharing/age_sync.py`
- `backend/tests/unit/test_profile_sharing_age_months.py` (11 tests)

Backend, changed:
- `backend/src/sketch2life/contracts/schemas/profile_sharing.py`
- `backend/src/sketch2life/domain/profile_sharing.py`
- `backend/src/sketch2life/infrastructure/profile_sharing/tables.py`
- `backend/src/sketch2life/infrastructure/profile_sharing/service.py`
- `backend/src/sketch2life/infrastructure/persistence/parent_profile_repository.py`
- `backend/src/sketch2life/interfaces/http/parent_runtime.py`
- `backend/src/sketch2life/interfaces/http/routers/be1_registry.py` (2 lines, accept route)
- `backend/src/sketch2life/interfaces/http/openapi_contract.py`
- Tests: `tests/unit/test_profile_sharing_domain.py`,
  `tests/contract/test_profile_sharing_review_gaps_routes.py`,
  `tests/unit/test_parent_profile_synthetic_gate.py`, `tests/unit/test_parent_profiles_service.py`,
  and the revision graph pins (91 to 92 revisions, new leaf `20261208_sh_0002`) in
  `test_be1_profile_purge_ddl.py`, `test_child_selection_ddl.py`,
  `test_parent_profile_context_ddl.py`, `test_story_activity_ddl.py`,
  `test_story_review_epoch_ddl.py`, `test_support_needs_ddl.py`, `test_notifications_domain.py`,
  `test_enrollment_active_unique_ddl.py`

Docs: `docs/api/PARENT_API.md`, `docs/api/TEACHER_API.md`.

Web:
- `apps/web/src/shared/api/teacherProfileShareApi.ts` (+ test)
- `apps/web/src/modules/teacher/components/TeacherParentSharePanel.tsx` (+ test)
- `apps/web/src/modules/teacher/components/TeacherClassAgeCheck.tsx`
- `apps/web/src/modules/teacher/pages/T05ClassesScreen.tsx` (+ test)

Mobile:
- `apps/ui-mobile/src/parent/application/parentShares.ts`
- `apps/ui-mobile/tests/parentShares.test.ts`

## Behaviour and design choices

- A grant without `AGE_MONTHS` never exposes or syncs exact months; `fields.age_months` is in the
  projection only when the field is granted.
- The sync appends one managed profile revision and moves the projection, the head, `age_revision`
  and one audit row in the caller's transaction (same path as a Teacher edit). It is skipped when
  the ages are equal or the Parent age is outside 36..120 months.
- The revision author and the audit actor are the marker `PARENT_SHARE_SYNC` (audit action
  `profile.parent_share_age_sync`). No Parent identity is written into an organization record.
- On Parent `patch_profile` the sync runs only when the Parent age actually changed, so a later
  Teacher edit is not overwritten by an unrelated Parent save.
- The sync is skipped for: an inactive class, a profile with a pending deletion request, a legacy
  class age above 120 months, and a `REAL` profile without the real-data switch and an effective
  consent. `SYNTHETIC_DEV` profiles sync.
- `AGE_BAND`: when the stored band is null it is derived with
  `domain/age_bands.age_band_for_months` and sent with `band_version` "1".
- Web: the backend sends `band_version` as a string, so the web reader now accepts an integer or a
  numeric string. With an exact shared age the header reads "Theo phụ huynh: N tháng", and when the
  class age differs the check offers one button, "Dùng tuổi phụ huynh chia sẻ (N tháng)".
- Mobile: the default selection stays `DISPLAY_NAME` only; the share screen lists fields from
  `SHARE_FIELDS`, so it needed no edit.

## Checks run

| Check | Result |
|-------|--------|
| Backend pytest, 13 touched modules (`backend/.venv/Scripts/python -m pytest ... -q`) | 173 passed |
| Backend mypy on the touched modules | 9 errors, all in `be1_registry.py` lines 163, 794 and 1645..1717, none on the 2 lines changed here (3894, 3919); no error in any other touched module |
| Backend ruff on the touched and new files | All checks passed (`parent_runtime.py:142` has an older E501, not from this task) |
| Web vitest `src/modules/teacher src/shared/api --maxWorkers=8` | 85 files, 913 tests passed |
| Web `tsc -b` | 1 error: `TeacherApiLessonPage.view.test.tsx(169,5)` TS18047, in a line added by another session's uncommitted change; not edited here |
| Web `oxlint` | exit 0; warnings only (3 lines name files touched here; not checked whether each is new) |
| Mobile `vitest run tests/parentShares.test.ts` | 7 passed |
| Mobile `npm run typecheck`, `validate-ui-copy.mjs` | clean, `UI_COPY_AND_RECOVERY_VALID` |
| `python tools/validate_harness.py` | `HARNESS_VALID` |
| `python tools/validate_repository_security.py` | passed |
| `python tools/validate_architecture.py` | passed |
| `git diff --check` | clean |

## Not done, and known gaps

- No PostgreSQL run: the migration upgrade and downgrade and the sync were not executed on a
  database (no test database URL was set; no docker was used). The sync is covered by unit tests
  with doubles only.
- A wider backend run earlier in the task showed 10 failures outside this task (tests pinned at
  89 revisions and 13 heads such as `test_sketch_deck_migration.py`, the activity set receipt
  migration tests, and three contract tests) and collection errors for missing `tools.*` modules.
  They were not changed here. The full backend suite was not rerun at the end.
- Bruno: the one request that lists share fields
  (`1038-create-parent-share-grant-key-mismatch-400.bru`) was not changed and not checked in detail.
- Accept and a Parent patch on the same child at the same moment can lock in opposite order; the
  database would abort one of them. No retry was added.
- Item 6 is skipped and belongs to another session (see the table above).
- The SRS and the approval records were not edited.

## Combined review of the working tree (2026-12-08, second pass)

Asked by the coordinator after the test session's Codex run ended. Scope: every uncommitted file in
the checkout, 39 changed and 4 new paths. The review was done by the implementing session itself
(Fable 5.2); it is not an independent or cold review.

Files of the FEAT-114 revision 6 fixes (test session, not edited here), all under
`apps/web/src/modules/teacher/`:
- `pages/TeacherApiLessonPage.tsx` (keys `lesson-edit` / `lesson-save`, band label for the
  preview, deck status)
- `pages/__tests__/TeacherApiLessonPage.view.test.tsx`, `pages/__tests__/TeacherApiLessonPage.ux.test.tsx`
- `components/LessonIllustrationPanel.tsx` (Enter in the search box no longer submits the form)
- `components/TeacherDeckPresentation.tsx` (+ test): `status` prop replaces the fixed "Bản nháp"
- `services/useTeacherLessonPreview.ts` (`ageLabel`)
- `styles/teacher-cozy.css` (deck stage tokens, light slide card in the dark theme)

All other changed paths belong to FEAT-116 (list above).

| Check over the combined tree | Result |
|------------------------------|--------|
| Web vitest `src/modules/teacher src/shared/api --maxWorkers=8` | 85 files, 913 tests passed |
| Web `tsc -b` | FAILS, 1 error: `TeacherApiLessonPage.view.test.tsx(169,5)` TS18047 `'detail.current_version.content' is possibly 'null'` (a line added by the FEAT-114 fix) |
| Web `oxlint` (whole app) | exit 0, warnings only |
| Backend pytest, the 13 touched modules | 173 passed |
| Backend mypy, touched modules | 9 errors, all in `be1_registry.py` on lines not changed here; other modules clean |
| Mobile `vitest run tests --maxWorkers=8` | 45 files, 444 tests passed; typecheck clean; `UI_COPY_AND_RECOVERY_VALID` |
| `validate_harness.py`, `validate_repository_security.py`, `validate_architecture.py` | exit 0 each |
| `git diff --check` | clean |

Findings:
1. Blocker for `npm run build` (`tsc -b && vite build`): the TS18047 error above. It needs a
   one-line fix in the test file (narrow or assert `content` before the assignment). Not fixed
   here, because that file belongs to the test session.
2. `teacher-cozy.css` re-declares about 250 light-theme tokens inside the dark-theme slide card.
   It works, but the copy can drift from the source tokens. Not a blocker.
3. `TeacherDeckPresentation.tsx` has CRLF line endings in the working copy (Git warns that it will
   normalise them). The diff itself is small. Not a blocker.
4. No other problem found in the FEAT-114 fixes; the deck status and band label behave as their
   tests state.

## Fix of finding 1 (2026-12-08, third pass)

On the coordinator's instruction this session fixed the TS18047 error: one non-null assertion at
`apps/web/src/modules/teacher/pages/__tests__/TeacherApiLessonPage.view.test.tsx:169`
(`detail.current_version.content!.target_age_band_ref`). No other line of that file was changed.

| Check | Result |
|-------|--------|
| Web `tsc -b` | exit 0, no error |
| Web vitest `TeacherApiLessonPage.view.test.tsx` | 12 passed |
| `git diff --check` | clean |

The other suites were not rerun after this one-line test change. Finding 1 is closed; findings 2
and 3 stay as notes.
