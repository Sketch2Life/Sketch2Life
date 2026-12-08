# Feature plan

- Status: APPROVED
- Plan revision: 3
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

## Revision 2: SVG bulk approve all

1. New button "Duyệt tất cả mục chờ duyệt" on the Platform Admin SVG list (`apps/web/src/modules/platform-admin/pages/AdminSvgCatalogPage.tsx`).
2. Page through `GET /platform/assets?review_state=PENDING_REVIEW` (current source filter) to collect all pending items; one confirm dialog with the total.
3. Send `bulkApproveSvgCatalogAssets` in chunks of 25 in order; show "Đang duyệt x/y"; keep going after per-item failures; stop on a request error with a message.
4. One summed receipt and failure list; refresh the list.

Acceptance: 60 pending items give 25/25/10 requests; failures summed; a request error stops; the button is disabled while busy; platform-admin vitest, tsc -b, lint and validators pass.

## Revision 3: Teacher lesson page fixes from the deep staging test

Source: `tmp/web-test-rev6/lesson-deep/REPORT.md` (deploy 94443af5).

1. Slide guide captions follow the lesson's drawing steps in order (step text and figure agree).
2. Saving without an age band shows a clear Vietnamese error on the field.
3. A small illustration upload finishes promptly; find why the completion call arrives 25-35 s late and fix it.
4. Required fields show Vietnamese inline errors, not native browser bubbles.
5. Activities can be reordered.
6. The catalog SVG auto-match also finds a drawing when the subject has extra words ("con bướm vàng" finds "Vẽ con bướm").
7. Different messages for a wrong file type and a file that is too large.
8. Disabled buttons in light edit mode are readable.
9. The page writes to the OS clipboard only on an explicit copy action.

Added on 2026-12-08 from the staging test of the lesson "Tổ chim để làm gì?"
(`tmp/web-test-rev6/lesson-nest/REPORT.md`, bugs 1 and 3); web only, no migration:

10. The slide preview never loses text: a long "Kiến thức" slide starts at the top and scrolls, in the in-page preview and in the deck (light and dark), instead of being centred and cut at both ends.
11. An activity slide shows no filler text: the "Vật liệu" and "Chuẩn bị" parts are hidden when the lesson gives none.
12. The picture a Teacher uploads to a lesson shows in the slide preview and the deck (light and dark), on the opening slide: fitted inside the slide, with Vietnamese alt text; a loading state; no broken image on failure; gone when the picture is removed; no layout change for a lesson without a picture. Web only.

Added on 2026-12-08 from the staging retest of deploy ecd48f83
(`tmp/web-test-rev6/feat116-rev3/REPORT.md`) and one sweep of the lesson and deck code; web only:

13. Item 10 failed on staging: a rule in `teacher-cozy.css` forced `overflow: hidden` on the deck slide body. The body scrolls on every slide except the drawing-step slide, which keeps its own inner scrolling; a test reads the stylesheet.
14. The stage label of an activity slide follows the lesson status: "Hoạt động đã duyệt" only for an approved lesson, otherwise "Hoạt động".
15. Sweep: the slide preview gives one item per line, as the lesson page does; a ";" no longer cuts a drawing step or a note in two.
16. Sweep: no filler text anywhere in the deck; an empty "Mục tiêu" or "Cách thực hiện" part is hidden and empty lists show nothing.
17. Sweep: each slide starts at its top; a scrolled slide does not leave the next slide scrolled.

Acceptance: a unit test per item; teacher vitest, tsc -b, lint, validators pass; backend tests if the backend changes.
