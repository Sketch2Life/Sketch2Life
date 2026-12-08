# Feature plan

- Status: APPROVED
- Plan revision: 1
- Implementation status: NOT_STARTED

## Goal

Parent can share the exact age in months; the class profile age follows it; the shared age band is filled; the lesson "Chỉnh sửa" button no longer saves.

## Scope

1. Share field AGE_MONTHS: `contracts/schemas/profile_sharing.py`, `domain/profile_sharing.py`, `infrastructure/profile_sharing/tables.py`, new Alembic migration widening the `granted_fields` CHECK, share projection `fields.age_months`, OpenAPI contract catalog, `docs/api/PARENT_API.md`.
2. Sync: on `accept_teacher_share` and on Parent `patch_profile` (age change), for each active grant with AGE_MONTHS, append a managed profile revision with the Parent age through the same revision + projection + audit path that the Teacher `edit_profile` uses; actor recorded as the Parent share sync; skip when equal.
3. AGE_BAND: projection derives the band from the Parent `age_months` with `domain/age_bands.age_band_for_months` (version 1) when the stored band is null.
4. Web: `teacherProfileShareApi.ts` accepts `age_months`; `TeacherParentSharePanel.tsx` shows "Tuổi: N tháng"; the class header and `TeacherClassAgeCheck` use the shared exact age when present.
5. Mobile: `apps/ui-mobile/src/parent/application/parentShares.ts` adds the field with label "Tuổi chính xác (tháng)", off by default.
6. Lesson page: `TeacherApiLessonPage.tsx` gives the "Chỉnh sửa" and save buttons distinct `key`s; a test clicks "Chỉnh sửa" and asserts no save request.

## Acceptance criteria

- Unit tests for each item; existing share, profile and lesson tests stay green.
- A grant without AGE_MONTHS never exposes or syncs exact months.
- Web vitest, tsc, lint; mobile tests; backend pytest and mypy for touched modules.

## Verification plan

Backend pytest (unit) and, if available, the profile sharing Postgres integration test; web and mobile test suites; repository validators.

## Evidence plan

`evidence/RESULTS.md` with commands and results.
