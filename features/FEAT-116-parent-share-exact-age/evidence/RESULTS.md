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

## Revision 2: SVG bulk approve all

- Date: 2026-12-08. Branch `chore/staging-work`, working tree, not committed.
- Session model: started on Claude Sonnet 5.5, switched to Claude Fable 5.2 by the coordinator
  (owner Fable allowance for 2026-12-08). No side session or reviewer was started.
- Scope: web only, Platform Admin "Danh mục SVG" page. No backend, contract or migration change.
- Cause: the bulk-approval request accepts at most 25 items and the page approved only the
  selected items of the visible page, so 25 of 150 imported sample SVGs were approved on staging.

### What changed

| File | Change |
|------|--------|
| `apps/web/src/modules/platform-admin/services/svgCatalogAdminService.ts` | New `listPendingSvgCatalogAssets({ source })`: pages `GET /platform/assets?review_state=PENDING_REVIEW` with `limit=100` (the backend maximum) until the total is reached or a page is empty; keeps the source filter; drops items that are not pending; removes duplicates; bounded at 100 pages. |
| `apps/web/src/modules/platform-admin/pages/AdminSvgCatalogPage.tsx` | New button "Duyệt tất cả mục chờ duyệt". `useBulkApproval` sends `bulkApproveSvgCatalogAssets` in batches of 25 in order, shows "Đang duyệt x/y" with a progress bar, continues after item failures, stops on a request error with "Đã dừng sau x/y mục vì yêu cầu duyệt bị lỗi: ...", shows one summed receipt and the failure list, then reloads the list. One confirm dialog shows the total and the count of school drawings that become public. All bulk buttons and checkboxes are disabled while collecting or approving. |
| `apps/web/src/modules/platform-admin/pages/__tests__/AdminSvgCatalog.test.tsx` | Four new tests. |
| `apps/web/src/modules/platform-admin/services/__tests__/svgCatalogAdminService.test.ts` | Two new tests for the pending-list paging. |

The approval of selected items on the visible page uses the same batched path (one batch, as before).

### Acceptance criteria

| Criterion | Test | Result |
|-----------|------|--------|
| 60 pending items give 3 requests of 25/25/10, in order | `sends 60 pending items as 25, 25 and 10 in order and sums the receipts` | PASS |
| Failures are summed and listed | same test: "Đã duyệt 58 mục, 2 mục chưa duyệt được." and both failed titles | PASS |
| A request error stops with a message | `stops on a request error and says how many were done`: 2 requests only, "Đã dừng sau 25/60 mục ..." and the receipt of the first batch | PASS |
| Button disabled while busy | `keeps the buttons disabled and shows progress while a batch is running`: "Đang duyệt 0/60", a second click sends nothing | PASS |
| Source filter kept; nothing pending | `keeps the source filter and reports when nothing waits for review` | PASS |
| Paging over all list pages | service tests `reads every pending item across list pages with the source filter`, `stops reading pending pages when a page comes back empty` | PASS |

### Commands and output

Run from `apps/web` unless stated.

| Command | Result |
|---------|--------|
| `npx vitest run src/modules/platform-admin --maxWorkers=8` | 20 files passed, 158 tests passed |
| `npx tsc -b` | exit 0, no output |
| `npm run lint` (`oxlint`) | exit 0; no finding in the four changed files |
| `python tools/validate_harness.py` (repo root) | `HARNESS_VALID`, exit 0 |
| `python tools/validate_repository_security.py` (repo root) | exit 0 |
| `python tools/validate_architecture.py` (repo root) | exit 0 |
| `git diff --check` (repo root) | exit 0, no output |

### Not done

- Not tested in a browser or on staging; unit tests only. After deployment the Platform Admin
  still has to press the new button once to approve the remaining sample SVGs.
- No commit and no push by this session.
- The search text is not applied to "approve all" (only the source filter is kept).

## Revision 3: lesson authoring fixes from the web test

Date: 2026-12-08. Implemented by a Claude Fable 5.2 side session, from the twelve items of
"Revision 3" in `plan/PLAN.md` (items 10 to 12 were added the same day from the staging test in
`tmp/web-test-rev6/lesson-nest/REPORT.md`). Web only (`apps/web/src/modules/teacher/`); no backend file
changed.

### What changed, by item

| # | Item | Fix | Unit test |
|---|------|-----|-----------|
| 1 | Slide guide captions follow the lesson's drawing steps | `lessonStepDrawings` (`services/useTeacherLessonPreview.ts`) keeps the recipe captions only when each one says the same as the lesson step at that index; otherwise it drops them, so the slide shows the lesson's own step and the figure is marked as a reference picture | `useTeacherLessonPreview.test.ts`: `drops recipe words that disagree with the lesson's own steps`, `keeps recipe words that say the same as the lesson steps, in order`, `leaves drawings without words unchanged` |
| 2 | Save without an age band | `save()` stops before any request, marks the field and shows "Hãy chọn nhóm tuổi." under it | `TeacherApiLessonPage.form.test.tsx`: `says that the age band is missing when everything else is filled, and does not save` |
| 3 | Small picture upload finishes 25-35 s late | Cause found, see below. The panel now shows "Đang kiểm tra tệp…" and a status line once the bytes are sent | `tells the Teacher that the file is being checked once its bytes are sent` |
| 4 | Required fields: Vietnamese inline errors, no native bubbles | The form is `noValidate`; `missingRequiredFields` lists the empty fields in form order, every one gets its inline error, the first one gets the focus | `names every empty required field in Vietnamese under the field and focuses the first one`, `lists missing required fields in form order` |
| 5 | Activities can be reordered | "↑ Lên" / "↓ Xuống" on each activity (shown when there are two or more); the saved order follows | `moves an activity up or down and saves the new order`, `moves list items one place and leaves the ends alone` |
| 6 | Catalog match with extra words | `lessonSvgQueries` also tries shorter forms of the subject (at most five subject queries), so "con bướm vàng" reaches "Vẽ con bướm" | `lessonIllustration.test.ts`: `finds the drawing of a subject that has extra describing words`, `asks the catalog a bounded number of times for a long subject` |
| 7 | Wrong type and too large give different messages | `lessonPictureProblem` checks the file before any request; one message for a non JPEG/PNG/WebP file, one for a file above 20 MiB, one for an empty file | `tells a wrong type from a file that is too large`; page test `gives one message for a wrong file type and another for a file that is too large, with no request` |
| 8 | Disabled buttons readable in light edit mode | Light-theme rules in `styles/teacher-cozy.css`: disabled buttons and tabs use the neutral ink colour on a solid background at full opacity; ghost header actions use the darker primary colour | `keeps disabled buttons and tabs solid and readable in the light theme` |
| 9 | Clipboard only on explicit copy | No code change needed, see below | `never writes to the clipboard while the Teacher uses the form` |
| 10 | Slide preview never loses text | `components/TeacherDeckPresentation.tsx`: the body of an opening or knowledge slide scrolls (`overflow-y-auto`, keyboard focusable) and its content uses `min-h-full` centring, so short text stays centred and long text starts at the top. The same component draws the in-page preview and the deck in both themes | `TeacherDeckPresentation.test.tsx`: `shows every long knowledge note in a body that starts at the top and scrolls`, `lets a long opening slide scroll too` |
| 11 | No filler text on activity slides | The "Vật liệu" and "Chuẩn bị" parts are drawn only when the lesson gives them; the two filler sentences are removed | `hides materials and preparation when the activity has none, with no filler text`, `still shows materials and preparation that the lesson gives` |
| 12 | Uploaded lesson picture shows in the slide preview | New hook `services/useLessonPicture.ts` reads the picture while the preview is open (the saved lesson's picture when viewing, the form's picture when editing; a file chosen a moment ago is used directly, before the lesson is saved). `TeacherDeckPresentation` takes it as `picture` and draws it beside the text of the opening slide: `object-contain`, bounded height and width, alt text "Tranh minh họa của giáo án: <title>". While it loads the slide says "Đang tải tranh minh họa…"; a picture that cannot be read or drawn is hidden. Without a picture the slide markup is the same as before. The drawing-steps slide is unchanged | `TeacherDeckPresentation.test.tsx`: `shows the lesson picture on the opening slide, fitted inside it, with Vietnamese alt text`, `says that the picture is loading and shows no image yet`, `hides a picture that the browser cannot draw`, `keeps the opening slide layout unchanged when the lesson has no picture`; `useLessonPicture.test.ts` (5 tests); `TeacherApiLessonPage.view.test.tsx`: `shows the saved lesson picture on the opening slide of the preview`, `shows no picture in the preview for a lesson without one, and after the picture is removed`, `shows a newly uploaded picture in the preview before the lesson is saved` |

### Item 3: cause of the late completion

The delay is staging infrastructure, not application code. `POST /v1/upload-sessions/{id}/complete`
runs the malware scan inside the request. On staging the scanner adapter is the Modal ClamAV
function, which is deployed with no warm container (`min_containers=0`, scale-down after 300 s in
`deployment/modal/srs_v23/malware_scan_app.py`). The first upload after an idle period therefore
waits for a cold start that loads the ClamAV signatures; that is the 25-35 s. A second upload
within five minutes is fast. Removing the wait needs a warm container, which is a spending
decision for the deployment owner and was not changed here. The web change only tells the Teacher
what is happening during the wait.

### Item 9: clipboard

No code in the Teacher module or in the shared web code writes to the clipboard; the only
clipboard call in the web app is the explicit copy button on the School Manager parent-groups
page. The writes seen in the test came from the browser automation tool used for the test run.
The new test guards the lesson form against a future regression.

### Commands and output

Run from `apps/web` unless stated.

| Command | Result |
|---------|--------|
| `npx vitest run src/modules/teacher --maxWorkers=8` | 61 files passed, 676 tests passed (660 before items 10 to 12) |
| `npx tsc -b` | exit 0, no output |
| `npm run lint` (`oxlint`) | exit 0, warnings only; one new `only-export-components` warning for the two helpers exported from `TeacherApiLessonPage.tsx` |
| `python tools/validate_harness.py` (repo root) | exit 0 |
| `python tools/validate_repository_security.py` (repo root) | exit 0 |
| `python tools/validate_architecture.py` (repo root) | exit 0 |
| `git diff --check` (repo root) | exit 0, no output |

Backend pytest and mypy were not run: no backend file changed.

### Changed files

- `apps/web/src/modules/teacher/components/LessonIllustrationPanel.tsx`
- `apps/web/src/modules/teacher/components/TeacherDeckPresentation.tsx`
- `apps/web/src/modules/teacher/components/__tests__/TeacherDeckPresentation.test.tsx`
- `apps/web/src/modules/teacher/pages/TeacherApiLessonPage.tsx`
- `apps/web/src/modules/teacher/pages/__tests__/TeacherApiLessonPage.form.test.tsx` (new)
- `apps/web/src/modules/teacher/pages/__tests__/TeacherApiLessonPage.view.test.tsx`
- `apps/web/src/modules/teacher/services/__tests__/lessonIllustration.test.ts`
- `apps/web/src/modules/teacher/services/__tests__/useTeacherLessonPreview.test.ts` (new)
- `apps/web/src/modules/teacher/services/lessonIllustration.ts`
- `apps/web/src/modules/teacher/services/lessonSvgMatch.ts`
- `apps/web/src/modules/teacher/services/useLessonPicture.ts` (new)
- `apps/web/src/modules/teacher/services/__tests__/useLessonPicture.test.ts` (new)
- `apps/web/src/modules/teacher/services/useTeacherLessonPreview.ts`
- `apps/web/src/modules/teacher/styles/teacher-cozy.css`

### Not done

- Not checked in a browser or on staging; unit tests only. Item 8 in particular is a CSS change
  that was not looked at on screen: in the code nothing is disabled in edit mode, so the pale
  buttons of the test screenshot were ghost buttons and unselected tabs, which the new rules
  darken.
- Item 3 is explained and softened in the page, not removed (see above).
- Item 10 is checked by class and content in jsdom, which has no layout; the real scroll was not
  looked at on screen. Activity slides already scrolled inside their two columns and were left so.
- Item 12 uses the existing read route for a lesson picture; no backend file changed. The size of
  the picture on a real slide was not looked at on screen.
- The full recheck before the commit ran teacher and platform-admin vitest together: 81 files,
  834 tests passed; `tsc -b`, lint, the three validators and `git diff --check` exit 0.
- In one earlier full run `TeacherSlidesPage.test.tsx > shows the operation chip from 40 changes`
  hit the 5 s test timeout under load; it passes alone and in the final full run, and the file
  was not changed.
- No commit and no push by this session.

### Items 13 to 17: staging retest of deploy ecd48f83 and one code sweep

Source: `tmp/web-test-rev6/feat116-rev3/REPORT.md`. Items 1 to 9, 11, 12 and the revision 2 button
passed on staging; item 10 failed. Not committed and not deployed when this was written.

| # | Item | Fix | Check |
|---|------|-----|-------|
| 13 | Long slide still could not scroll on staging | `styles/teacher-cozy.css`: the deck body rule (`... > section > div > div:nth-child(3)`) set `overflow: hidden` and beat the component's scroll class, because the Tailwind utilities sit in a layer. It now sets `overflow-x: hidden; overflow-y: auto; overscroll-behavior: contain`; a new rule keeps `overflow: hidden` for `.teacher-deck-drawing-slide` only, whose step text scrolls inside. The two media rules for that box set no overflow and are unchanged | `TeacherApiLessonPage.form.test.tsx`: `lets the deck slide body scroll in the Teacher stylesheet, except on the drawing-step slide` (reads the stylesheet from disk). Also looked at in a browser, see below |
| 14 | Activity slide always said "Hoạt động đã duyệt" | New `activitiesApproved` prop of `TeacherDeckPresentation` (default true, for decks built from approved activities). The lesson page passes true only for a saved lesson in state APPROVED with no unsaved edits; otherwise the label is "Hoạt động" | `TeacherDeckPresentation.test.tsx`: `calls the activity slide approved only when the lesson is approved`; `TeacherApiLessonPage.view.test.tsx`: `does not call the activities approved for a draft lesson`, `calls the activities approved for an approved lesson` |
| 15 | ";" cut lesson text into extra slide items | `splitPreviewNotes` splits on line breaks only. Reason: the lesson page (`LessonReadView`) shows one item per line, and the form asks for one item per line; splitting on ";" made the slide disagree with the page, and for drawing steps it changed the step count that the sample drawing is matched against. No backend or form code joins items with ";". Numbered markers typed on one line ("1. ... 2. ...") still start new items | `useTeacherLessonPreview.test.ts`: `gives one item per line and keeps a semicolon inside its sentence`, `drops list markers and empty lines, and still splits numbered items typed on one line` |
| 16 | Leftover filler text | The four remaining filler sentences are removed: an empty "Mục tiêu" or "Cách thực hiện" part is hidden, and an opening or knowledge slide with no items shows no sentence | `shows no filler text for an empty goal, empty instructions or an empty list` |
| 17 | Scroll position carried over | The slide body is keyed by slide, so a new slide starts at its top | `starts each slide body afresh, so a scrolled slide does not leave the next one scrolled` |

Sweep, looked at and left unchanged: the cozy rules for the activity columns (each column keeps
its own scroll; the body scroll now also covers narrow screens), the card footer, the dark deck
(the card stays light), and the picture figure on the opening slide (the `max-width: 850px` rule
targets `div` children only, so the figure keeps its own bounds).

Browser check of item 13: a static page with the deck's element structure and the real
`teacher-cozy.css` (scratch, under `tmp/`), 12 long notes, 1024 x 768. Computed `overflow-y` of
the body is `auto` (light and dark); content 448 px in a 356 px box; scrolling reaches the last
note; with the drawing-slide class the value is `hidden`. The page has no design tokens and no
Tailwind build, so it shows the cascade of the stylesheet, not the final look.

| Command | Result |
|---------|--------|
| `npx vitest run src/modules/teacher src/modules/platform-admin --maxWorkers=8` | 81 files passed, 842 tests passed |
| `npx tsc -b` | exit 0, no output |
| `npm run lint` (`oxlint`) | exit 0, warnings only (102, unchanged) |
| `python tools/validate_harness.py`, `validate_repository_security.py`, `validate_architecture.py` | exit 0 |
| `git diff --check` | exit 0, no output |

Changed files for items 13 to 17: `components/TeacherDeckPresentation.tsx`,
`components/__tests__/TeacherDeckPresentation.test.tsx`, `pages/TeacherApiLessonPage.tsx`,
`pages/__tests__/TeacherApiLessonPage.form.test.tsx`,
`pages/__tests__/TeacherApiLessonPage.view.test.tsx`, `services/useTeacherLessonPreview.ts`,
`services/__tests__/useTeacherLessonPreview.test.ts`, `styles/teacher-cozy.css` (all under
`apps/web/src/modules/teacher/`).

Not done: not checked on staging or in the running app; item 15 changes how an existing lesson
that used ";" between items is shown on slides (it now reads as one line, as on the lesson page).

### Item 18: Manager review page shows the whole lesson (2026-12-08)

Item 18b below changes three points of this section: the two off-switches (`fetchDrawings`,
`catalogDrawing`) are removed again, the Manager page now shows the catalog drawing and the
strokes, and the test and the counts are the ones listed under item 18b.

Before: the detail on `/school/review-content` had its own short layout (topic, objectives,
drawing subject and steps, knowledge notes, and five activity fields). It did not show the age
band, the script direction, the activity kind, the preparation and observation notes, the lesson
picture or the slide preview.

What changed:

- New `school-manager/components/ManagerLessonReview.tsx`. It renders the Teacher read-only
  pieces: `LessonIllustrationPanel` (`editing={false}`), `LessonReadView`, and the deck
  (`useTeacherLessonPreview`, `useLessonPicture`, `TeacherDeckPresentation`) behind a
  "Xem trình chiếu" button. `ManagerScreens.tsx` uses it in place of its own content blocks; the
  version check, the privacy note and the decision form are untouched.
- New `teacher/services/lessonPreviewValues.ts`: the deck input built from a lesson's content.
  The Teacher lesson page now calls it too, so both pages build the same deck from one function.
  The Teacher page still uses its `TEACHER_AGE_BANDS` and `teacherAgeBandLabel` imports (list
  column and age-band select); the two imports it no longer needs were removed.
- `useTeacherLessonPreview` takes `fetchDrawings` and `LessonIllustrationPanel` takes
  `catalogDrawing` (both default to the Teacher behaviour). The Manager page sets both to false,
  so it makes no request that the backend would refuse.
- Deck stylesheet. The deck's layout, scrolling and theme rules were in `teacher-cozy.css`, which
  is loaded only by the Teacher portal and scoped to it; on `/school` routes the deck would have
  had Tailwind classes only. All 52 rules for `.teacher-deck-presentation` moved, in the same
  order and with no other edit, to the new `teacher/styles/teacher-deck.css`. Their scope is now
  `:is([data-portal="teacher"], [data-portal="school-be1"])` (same specificity as before), and
  `TeacherDeckPresentation.tsx` imports the file, so the deck brings its styles to every portal
  that opens it. `teacher-cozy.css` only lost lines (355 deletions, 0 insertions). No other
  stylesheet has a rule for the deck, and the generic Teacher rules that reach inside it have a
  lower specificity, so the new load order does not change the Teacher deck.
- New `school-manager/styles/manager-lesson-review.css`: the read view and the picture box are
  styled for the Manager portal (their Teacher rules are scoped to the Teacher portal).
- The privacy note is unchanged and still true: the picture is the Teacher's lesson picture, read
  through the lesson route; no child picture, video or story is loaded.

Backend roles (read only, nothing changed):

| Route | Roles | Manager page |
|-------|-------|--------------|
| `GET /api/lesson-library/v1/organizations/{org}/lessons/{id}/illustration-images/{ref}` | `teacher`, `school_admin` | used; shows the picture of the current version |
| `GET /api/svg-catalog/v1/organizations/{org}/assets` and `/assets/{id}` | `teacher` only | not called; the catalog SVG drawing is not shown |
| `POST /api/teacher/v1/organizations/{org}/ai/preview-drawing` | `teacher` only | not called; the drawing slide shows the step text without progressive strokes |

Blocked, needs the owner's decision: the catalog SVG drawing (and the progressive strokes) is not
shown to Managers because both routes are teacher-only. No backend change was made. Until then
the drawing slide of the Manager preview shows the deck's own line "Bài này chưa có hình vẽ mẫu.
Giáo viên hướng dẫn trẻ theo từng bước bằng lời.", also for a lesson whose Teacher view does show
a catalog drawing.

Not in scope: the Teacher view has no sources block ("Tài liệu nguồn" is in edit mode only), so
the Manager page has none either. The lesson title is the heading of the detail card, as before.

Tests in `school-manager/pages/__tests__/ManagerScreens.test.tsx`:

- `shows the whole lesson read-only like the Teacher view, with the picture and the slide preview
  (FEAT-116 item 18)`: age band, script direction, activity kind, preparation and observation
  notes; the picture read through the illustration route; the privacy note; no edit tools; the
  deck opens; its drawing slide shows the step text with no image, `svg` or `figure`; the deck
  closes; `previewDrawing` is never called and no request goes to `svg-catalog`.
- `gives the deck its layout, scrolling and theme on the Manager portal (FEAT-116 item 18)`: the
  component imports `teacher-deck.css`; every deck rule in it is scoped to both portals; the slide
  body rule scrolls; the fixed stage and the dark-theme rule are there; `teacher-cozy.css` has no
  deck rule left.

The two Teacher tests that read the deck rules from disk (`TeacherApiLessonPage.form.test.tsx`)
now read `teacher-deck.css`.

| Command | Result |
|---------|--------|
| `npx vitest run src/modules/school-manager src/modules/teacher --maxWorkers=8` | 81 files passed, 955 tests passed (953 before item 18; 2 new) |
| `npx tsc -b` | exit 0, no output |
| `npm run lint` (`oxlint`) | exit 0, 0 errors, 105 warnings (102 before; the 3 new ones are the `react(refs)` warning on the preview button ref in `ManagerLessonReview.tsx`, the same pattern as in the Teacher page; no unused import) |
| `npx vite build --outDir ../../tmp/mgr-review-full/dist` | built; the deck rules are in a shared CSS chunk that both the Teacher and the School Manager lazy chunks list as a dependency; the Manager chunk has the review styles and none of `teacher-cozy.css` |
| `python tools/validate_harness.py`, `validate_repository_security.py`, `validate_architecture.py` | exit 0 |
| `git diff --check` | exit 0, no output |

Changed files for item 18 (under `apps/web/src/modules/`):
`school-manager/components/ManagerLessonReview.tsx` (new),
`school-manager/styles/manager-lesson-review.css` (new),
`school-manager/pages/ManagerScreens.tsx`,
`school-manager/pages/__tests__/ManagerScreens.test.tsx`,
`teacher/services/lessonPreviewValues.ts` (new),
`teacher/services/useTeacherLessonPreview.ts`,
`teacher/components/LessonIllustrationPanel.tsx`,
`teacher/components/TeacherDeckPresentation.tsx`,
`teacher/pages/TeacherApiLessonPage.tsx`,
`teacher/pages/__tests__/TeacherApiLessonPage.form.test.tsx`,
`teacher/styles/teacher-deck.css` (new),
`teacher/styles/teacher-cozy.css`.

Not done: no check in a browser. A static page with the Manager portal attributes and the real
stylesheets was planned for the deck; the command that set it up was refused by the session's
permission layer and was not worked around. The look of the deck and of the read view on the
Manager portal (light and dark) therefore rests on the stylesheet tests and the build check, and
needs the staging check with a Manager account. Not committed.

### Item 18b: School Manager reads the drawing of the lesson under review (2026-12-08)

Decision: the owner allowed the read for the School Manager on 2026-12-08 (relayed by the
coordinator session), with no SRS edit and no migration. Scope: read-only, same organization,
approved drawings only; no catalog picker, search or approval for the Manager.

Design choice. The web view finds the drawing of a lesson in two ways: by the id the Teacher
picked (`illustration.svg_catalog_entry_id`), or, when none is picked, by matching the lesson's
drawing subject and topic against the approved drawings (`findLessonSvg`, up to six list requests
that already send `review_state=APPROVED`). The match lives in the web client, so a lesson-scoped
backend route would have needed a second copy of that logic on the server. The three existing
read routes were widened instead, and the Manager side of them was narrowed.

Backend:

| Route | Before | Now | Limit for a Manager |
|-------|--------|-----|---------------------|
| `GET /api/svg-catalog/v1/organizations/{org}/assets` | `teacher` | `teacher`, `school_admin` | `review_state` is fixed to `APPROVED`, whatever the query asks |
| `GET /api/svg-catalog/v1/organizations/{org}/assets/{id}` | `teacher` | `teacher`, `school_admin` | 404 `SVG_CATALOG_ITEM_NOT_FOUND` unless the drawing is approved |
| `POST /api/teacher/v1/organizations/{org}/ai/preview-drawing` | `teacher` | `teacher`, `school_admin` | none; the route resolves local strokes and calls no AI provider |

- `routers/svg_catalog.py`: new `_catalog_reader` (`require_assignment` with both roles; True for
  a caller whose rows are all `school_admin`). The existing visibility rule already hides
  unapproved drawings from anyone but their author, and a Manager account cannot author one; the
  fixed filter and the 404 make that explicit at the route.
- `routers/teacher_ai.py`: `preview_drawing` accepts both roles. `lesson-plan-suggestions`,
  `sketch-decks` and `lesson-visuals` stay `teacher`.
- Unchanged and still Teacher-only: `POST .../assets`, `POST .../assets/{id}/submissions`,
  `POST` and `GET .../assets/{id}/guide-revisions`. Platform routes are unchanged.
- No migration, no schema change, no SRS edit. `openapi_contract.py` records no roles for these
  operations, so it is unchanged.
- Known width: at the API a Manager can list and search the approved drawings visible to the
  school (the same set every Teacher of that school reads). The web gives the Manager no control
  for it. Drawings are catalog content, not child data.

Backend tests (`backend/tests/unit/test_svg_catalog_review_routes.py`, on the existing SQLite
route fixture, with a `school_manager` identity and a `school_admin` assignment added per test):

- `test_a_school_manager_reads_approved_drawings_of_the_school`: the list has the approved drawing
  only, also when the query asks for `PENDING_REVIEW`; get-by-id returns the approved drawing with
  its document; a pending drawing and a draft answer 404.
- `test_a_school_manager_never_writes_to_the_catalog`: create, submit, new guide revision,
  guide-revision list and the platform decision all answer 403; the drawing stays approved.
- `test_catalog_reads_stay_closed_outside_the_school_staff` (3 cases): a Manager in another
  organization, a Parent, and an unknown adult get 404 on list and get.
- `test_a_school_manager_reads_the_drawing_steps_of_a_lesson`: `preview-drawing` answers 200 for
  the Manager with the same body as for a Teacher.
- `test_drawing_steps_stay_closed_outside_the_school_staff` (3 cases): the same three callers get
  404 on `preview-drawing`.
- `test_the_manager_keeps_out_of_the_teacher_ai_routes`: `lesson-plan-suggestions` answers 403
  `ACTION_NOT_ALLOWED` for the Manager.
- `tests/contract/test_teacher_ai_request_limits.py`: the assignment test now expects both roles
  (renamed `test_preview_drawing_checks_staff_assignment_before_resolution`).

Web:

- `ManagerLessonReview.tsx` no longer turns the drawing off. `fetchDrawings` and `catalogDrawing`
  had no other caller and were removed, so `LessonIllustrationPanel.tsx` is back to its committed
  text and `useTeacherLessonPreview.ts` only keeps the exported `PreviewValues` type.
- `manager-lesson-review.css`: one rule for the drawing box (`.teacher-lesson-illustration-svg`)
  on the Manager portal, with the same paper and ink colours as the Teacher rule.
- In view mode the panel shows no "Đổi hình vẽ", "Chọn hình vẽ", search box or upload, so the
  Manager gets no catalog control.
- The privacy note is unchanged and still true: a catalog drawing is not child media.

Web tests (`school-manager/pages/__tests__/ManagerScreens.test.tsx`; the catalog client is mocked
for the whole file):

- `shows the whole lesson read-only like the Teacher view, with the drawing, the picture and the
  slide preview (FEAT-116 items 18 and 18b)`: as in item 18, and now the picked drawing is read by
  its id ("Hình vẽ mẫu: Tổ chim") with no list request; no picker, search, upload or delete
  control; the drawing slide of the deck shows the strokes figure and `previewDrawing` is called
  with the drawing subject and four steps.
- `keeps the review usable when the drawing cannot be read (FEAT-116 item 18b)`: with no picked
  drawing the page asks for approved drawings only; when every drawing request fails there is no
  drawing box, the deck shows its text line with no `svg` or `figure`, and the decision button is
  still there.

| Command | Result |
|---------|--------|
| `pytest tests/unit/test_svg_catalog_review_routes.py tests/contract/test_teacher_ai_request_limits.py tests/contract/test_openapi_contract_catalog.py tests/contract/test_app_composition.py` | 120 passed, 1 skipped, 1 failed. The failure is `test_app_composition.py::test_compatibility_app_preserves_baseline_route_surface`: the mounted app has three routes the baseline list lacks (`/api/lesson-library/v1/me/parent-groups/{parent_group_id}/lessons`, `/api/auth/v1/web-session/claim`, `/api/auth/v1/web-session/status`). Item 18b adds and removes no route; the failure was not fixed here. |
| `ruff check` on the two routers and the two test files | exit 0 |
| `mypy` on the two routers | 33 errors, all in `svg_catalog.py` (the untyped `_call` helper); the committed file gives the same 33; none in `teacher_ai.py` |
| `npx vitest run src/modules/school-manager src/modules/teacher --maxWorkers=8` | 81 files passed, 956 tests passed (955 after item 18; 1 new) |
| `npx tsc -b` | exit 0, no output |
| `npm run lint` (`oxlint`) | exit 0, 0 errors, 105 warnings (as after item 18) |
| `python tools/validate_harness.py`, `validate_repository_security.py`, `validate_architecture.py` | exit 0 |
| `git diff --check` | exit 0 |

Changed files for item 18b:
`backend/src/sketch2life/interfaces/http/routers/svg_catalog.py`,
`backend/src/sketch2life/interfaces/http/routers/teacher_ai.py`,
`backend/tests/unit/test_svg_catalog_review_routes.py`,
`backend/tests/contract/test_teacher_ai_request_limits.py`,
`apps/web/src/modules/school-manager/components/ManagerLessonReview.tsx`,
`apps/web/src/modules/school-manager/styles/manager-lesson-review.css`,
`apps/web/src/modules/school-manager/pages/__tests__/ManagerScreens.test.tsx`,
`apps/web/src/modules/teacher/services/useTeacherLessonPreview.ts`,
`apps/web/src/modules/teacher/components/LessonIllustrationPanel.tsx` (back to the committed text).

Not done: no check in a browser and none against a running backend or PostgreSQL; the backend
tests run on SQLite. The staging check with a Manager account should open a pending lesson that
has a catalog drawing, in light and dark theme. The SRS role table was left as it is, by the
owner's decision. Not committed.

### Item 19: the Teacher gets an inbox notice when the Manager decides a Public lesson request (2026-12-08)

Decision: the owner approved item 19 on 2026-12-08 (relayed by the coordinator session), with no
SRS edit and no migration. Web push is out of scope. Found on staging: the Teacher and Manager
inboxes were empty because the backend had templates only for Parent run reminders and billing,
so a Teacher never learned that a lesson was approved or returned.

Backend:

- `domain/lesson_review_notice.py` (new): the two notice types `LESSON_PUBLIC_APPROVED` and
  `LESSON_PUBLIC_CHANGES_REQUESTED`, template version 1, kind `LESSON_REVIEW`, recipient role
  `teacher`, and the trigger id `lesson-review.<access_grant_id>.<new revision>.<decision>`.
- `application/services/lesson_review_notice.py` (new): `build_lesson_review_notice` returns the
  `NotificationCommandV1`. `safe_parameters` holds `lesson_ref` (the lesson id) and `version_no`
  only. The dedupe key equals the trigger id.
- `application/services/notification_templates.py`: both types are registered with
  `allowed_parameters=("lesson_ref", "version_no")` and `push_eligible=False`, so the push sweep
  never enrolls them.
- `infrastructure/lesson_library/service.py`: `decide_access_grant` calls the new
  `_notify_lesson_author` inside its `execute()` step, after the audit row and before the command
  receipt and the commit, so the notice is written in the transaction of the decision through
  `SqlNotificationProducer.enqueue`. The recipient is the lesson author (`library_items.created_by`)
  when that identity is active, has `account_role = 'teacher'` and holds an active `teacher`
  assignment in the organization; any other author is skipped. The route is School Manager only
  (`school_admin` assignment), so a Platform Admin decision does not reach this code. A command
  the notification validator refuses is dropped and does not block the decision.

Why a replay adds no notice: a request with the same `Idempotency-Key` returns the stored receipt
before `execute()` runs; a second decision with a new key fails earlier (stale revision or state
not `PENDING_REVIEW`); and the dedupe key is unique per recipient, grant revision and decision
(`uq_notif_inbox_dedupe`). A later decision on a re-submitted request has a new revision and gives
a new notice.

Privacy: the payload has the lesson id and the version number only. The Manager's reason is free
text, which the notification validator forbids, so it is not sent; no child data and no lesson
title is sent.

Web:

- `shared/notifications/notificationTemplates.ts`: display text for `LESSON_PUBLIC_APPROVED:1`
  ("Giáo án đã được duyệt công khai" / "Giáo án của bạn đã được hiển thị công khai.") and
  `LESSON_PUBLIC_CHANGES_REQUESTED:1` ("Quản lý trường yêu cầu chỉnh sửa giáo án" / "Hãy mở giáo
  án, chỉnh sửa rồi gửi duyệt công khai lại."). The comment now states that display text is kept
  in the web code (owner decision). New `resolveNotificationLink`: for these two types and an
  opaque `lesson_ref` it returns `/teacher/t02-lesson-authoring?lesson=<lesson_ref>` with the label
  "Mở giáo án"; any other type, version or reference gives no link.
- `shared/notifications/InboxPage.tsx` and `InboxPage.css`: a notice with a link shows "Mở giáo án"
  under its text (a router link, or a plain link when the page renders without a router). Opening
  an unread notice also marks it read. The reference is used only in the address, never as text.
- `modules/teacher/pages/TeacherApiLessonPage.tsx`: `?lesson=<id>` opens that saved lesson as the
  read-only page (the same state a click in the list gives). A value that is not an opaque
  reference is ignored and the list shows. The other uncommitted changes in this file belong to
  another session and were left as they are.

Tests added or changed:

- `backend/tests/unit/test_lesson_review_notice.py` (new, 10 tests): the built command passes
  `validate_command`, matches its registered template and is not push-eligible, for both
  decisions; an unknown decision gives none; `_notify_lesson_author` queues one command for an
  assigned active Teacher and none when the author has no identity, is not a Teacher, is inactive,
  has no Teacher assignment in the organization or the version is missing; a refused command does
  not raise.
- `backend/tests/unit/test_notification_templates.py`: the registry order now ends with the two
  lesson keys; the push-eligible set is unchanged.
- `backend/tests/integration/lesson_library/test_lesson_library_api.py` (3 PostgreSQL tests added):
  approve and request-changes each give exactly one inbox row for the author with the expected
  type, role, organization, parameters and dedupe key; a replay with the same key adds none; a
  second Teacher of the organization, the Manager and the Parent have no row; a stale `If-Match`
  (409) writes no row. These tests need `BE1_TEST_DATABASE_URL` and were skipped here.
- `apps/web/src/shared/notifications/__tests__/notificationTemplates.test.ts` (3 tests added) and
  `InboxPage.test.tsx` (2 tests added): text for both types; the link target; no link for another
  type, version or a reference that is not opaque; a click on the link opens the Teacher lesson
  route with `?lesson=` and marks the notice read once; the reference is never rendered as text.
- `apps/web/src/modules/teacher/pages/__tests__/TeacherApiLessonPage.link.test.tsx` (new, 2
  tests): `?lesson=` opens the lesson without a click in the list; a bad value is ignored.

| Command | Result |
|---------|--------|
| `pytest -p no:cacheprovider -v` on 53 files: the lesson, notification, push and billing-notice unit and contract tests, `test_openapi_contract_catalog.py`, `test_app_composition.py`, `test_http_error_conventions.py` and `tests/integration/lesson_library/test_lesson_library_api.py` | 887 passed, 43 skipped, 3 failed (857 s). `test_lesson_review_notice.py` 10 passed; `test_notification_templates.py` 4 passed. The 3 failures are in committed code that item 19 does not touch: `test_app_composition.py::test_compatibility_app_preserves_baseline_route_surface` (known); `test_notifications_routes.py::test_no_route_accepts_a_recipient_or_an_account` (the OpenAPI now lists the `X-Web-Session-Id` header, added by commit 0e4aa905); `test_push_delivery_ddl.py::test_migration_is_the_notification_leaf_and_preserves_head_counts` (92 tracked revisions against the pinned 89). The skips include all 12 tests of `test_lesson_library_api.py`, the 3 new ones among them (no `BE1_TEST_DATABASE_URL`) |
| `ruff check` on the new and edited backend files | exit 0 for the 2 new modules, `notification_templates.py` and the 3 test files; `service.py` gives 38 findings, the same count as the committed file |
| `ruff format --check` on the 3 new backend files | already formatted |
| `mypy` on the 2 new modules, `notification_templates.py` and `service.py` | 9 errors, all in `service.py` on lines that item 19 did not add or change; none in the new modules |
| `npx vitest run src/shared src/modules/teacher --maxWorkers=8` | 111 files passed, 1123 tests passed (runs 2 and 3). Run 1 gave 110 files, 1121 tests and one unhandled error: a worker process exited with code 3221226505 while it ran `TeacherApiLessonPage.link.test.tsx`, at the same time as the backend pytest run; that file alone passed 3 of 3 runs |
| `npx tsc -b` | exit 0, no output |
| `npm run lint` (`oxlint`) | exit 0, 0 errors, 105 warnings (as after item 18b) |
| `python tools/validate_harness.py`, `validate_repository_security.py`, `validate_architecture.py` | exit 0 |
| `git diff --check` | exit 0 |

Changed files for item 19:
`backend/src/sketch2life/domain/lesson_review_notice.py` (new),
`backend/src/sketch2life/application/services/lesson_review_notice.py` (new),
`backend/src/sketch2life/application/services/notification_templates.py`,
`backend/src/sketch2life/infrastructure/lesson_library/service.py`,
`backend/tests/unit/test_lesson_review_notice.py` (new),
`backend/tests/unit/test_notification_templates.py`,
`backend/tests/integration/lesson_library/test_lesson_library_api.py`,
`apps/web/src/shared/notifications/notificationTemplates.ts`,
`apps/web/src/shared/notifications/InboxPage.tsx`,
`apps/web/src/shared/notifications/InboxPage.css`,
`apps/web/src/shared/notifications/__tests__/notificationTemplates.test.ts`,
`apps/web/src/shared/notifications/__tests__/InboxPage.test.tsx`,
`apps/web/src/modules/teacher/pages/TeacherApiLessonPage.tsx`,
`apps/web/src/modules/teacher/pages/__tests__/TeacherApiLessonPage.link.test.tsx` (new).

Not done, and known gaps:

- No PostgreSQL run: the three new integration tests were collected and skipped, so the insert
  into `notifications.inbox_items` inside the decision transaction was not executed on a database
  here. Run them with a disposable `*be1_acceptance` database before the push.
- No check in a browser and none on staging. After deploy: a Teacher sends a Public request, the
  Manager approves or returns it, and the Teacher inbox shows the notice with a working "Mở giáo
  án" link, in light and dark theme.
- The Teacher still cannot read the Manager's reason: `decision_reason` is stored on the grant but
  no API returns it, and it cannot travel in the notice. Showing it on the Teacher lesson page
  needs a small API and web change and an owner decision.
- `docs/api/TEACHER_API.md` (section 8) and `SCHOOL_MANAGER_API.md` do not yet mention the two
  notice types.
- The School Manager gets no notice when a Teacher sends a Public request; item 19 covers the
  Teacher side only.
- Two failing backend tests found on the way are not fixed, because they are outside item 19:
  `test_notifications_routes.py::test_no_route_accepts_a_recipient_or_an_account` and
  `test_push_delivery_ddl.py::test_migration_is_the_notification_leaf_and_preserves_head_counts`.
- Not committed.

### Item 20: dark theme, hover and focus states stay readable (2026-12-08)

Request: on 2026-12-08 the owner reported (relayed by the coordinator session) that in the dark
theme the shortcut cards of the School Manager overview ("Tổng quan nhà trường": "Lớp học",
"Duyệt học liệu", "Nhóm phụ huynh", "Phân công giáo viên") turn near-white on hover while the
title, the description and the icon stay light. The same class of bug was to be audited in the
School Manager, Teacher and Platform Admin portals. Web CSS only; no backend, route or SRS change.

Cause: `school-manager/be1/styles/manager-content-polish.css:22` gives the card a fixed light
hover wash (`background: #f6f0ff`) and no dark rule overrode it. The card text takes the dark ink
tokens, so light text sat on a light fill: title 1.05:1, description 1.40:1, action link 2.00:1.

Audit method. A grep of the CSS files for state rules with a light background finds the reported
bug, but it misses colours that come from tokens and classes that Tailwind generates at build
time. The audit therefore has three levels. Its scripts and output are scratch files under
`tmp/teacher-lesson-notice/` (git-ignored, not part of the change):

1. A static scan of the state rules (`:hover`, `:focus`, `:focus-visible`, `:focus-within`,
   `:active`, `aria-current|selected|pressed|expanded|checked`, `.is-*`, `.active`, `.selected`)
   for fixed colours, in the stylesheets the three portals load.
2. The same rules with their tokens resolved to the dark values.
3. A browser harness (`dark_state_harness.py`, `dark_state_runner.js`, headless Chrome). It loads
   the live stylesheets of a portal in import order on
   `<html data-theme="dark" data-portal="..." data-cozy="1">`, with the Tailwind utilities
   compiled from the class names in the TSX files. The state pseudo-classes are rewritten to
   marker classes. For each state rule, and for 37 real class combinations of shared components,
   it builds the element chain inside the real shell ancestors and compares the computed text
   colour with the background behind it. Cases: Teacher 371, School Manager 424, Platform Admin
   483, entry pages (login, 404) 168. Every result below 4.5:1 was then checked by hand against
   the TSX file that renders the class.

Finding a CSS grep cannot see: the shared `Button` (`shared/ui/Button.tsx`) sets its hover fill
with the Tailwind state utility `enabled:hover:bg-primary-hover`, which exists only in the build
output. In the dark theme `--s2l-ui-primary-hover` is `#C49CF6`, a light colour that is a text
colour first, while `--s2l-ui-on-primary` stays white. The dark coral scale is inverted in the
same way, so the danger fill `#FF8877` sat under a white label.

Fixed selectors. Every rule is new, sets tokens only, and is gated by `data-theme="dark"`, so the
light theme does not change. D is `apps/web/src/shared/theme/dark-theme.css` (prefix
`html[data-theme="dark"][data-theme="dark"]`, written `…` below); M is
`apps/web/src/modules/school-manager/be1/styles/manager-dark.css`. Contrast is the harness value
inside the portal that renders the element.

| # | File | Selector of the new dark rule | What it fixes | Before | After |
|---|------|-------------------------------|---------------|--------|-------|
| 1 | M | `html[data-portal="school-be1"][data-theme="dark"] .school-manager-overview-card:is(:hover, :focus-visible)` (`background: var(--s2l-ui-row-hover)`, `border-color: var(--s2l-ui-input-focus)`) | School overview shortcut cards on hover. Keyboard focus had no light fill; it now takes the same dark surface | title 1.05, description 1.40, action link 2.00 | title 12.07, description 8.15, action link 5.73, icon 5.79 |
| 2 | D | `… .s2l-ui-button.bg-primary:hover:not(:disabled)` (`background: var(--s2l-ui-primary-hover-gradient)`) | Shared `Button` primary and the primary action of `ConfirmDialog`, in Teacher and School Manager | 2.23 | 6.54 |
| 3 | D | `… .s2l-button.is-primary:hover:not(:disabled)` and `… .s2l-shell-v9.s2l-shell-v9.s2l-shell-v9 .s2l-button.is-primary:hover:not(:disabled)` | Older primary button in the app shell. Teacher was already covered by `teacher-cozy.css`; the School Manager shell was not | 2.23 | 6.54 |
| 4 | D | `… .s2l-session-limit-dialog .s2l-session-limit-actions .s2l-session-limit-continue:hover` | Session-limit dialog, the continue button | 2.23 | 6.54 |
| 5 | D | `… .s2l-route-not-found-action:hover` | Link on the 404 page (entry portal) | 2.23 | 6.54 |
| 6 | D | `… .s2l-access-action:hover` | Button on the role-mismatch page | 2.23 | 6.54 (Platform 4.95) |
| 7 | D | `…:is([data-portal="teacher"], [data-portal="school-be1"]) .tw-btn:not(.is-ghost):not(.is-amber):not(.is-danger):hover:not(:disabled)` (`!important`, because the shared rule in `components.css` is) | Retry buttons of the inbox and the Teacher `.tw-btn` buttons. Platform is left out: it puts a dark label on this fill (7.11) | 2.23 | 6.54 |
| 8 | D | `… .s2l-ui-button.bg-danger-base:not(:disabled)` and `…[data-portal] .s2l-ui-button.bg-danger-base:hover:not(:disabled)` (`color: var(--s2l-ui-coral-50)`) | Shared `Button` danger and the danger action of `ConfirmDialog`, at rest and on hover, in all three portals | rest 2.32; Platform hover 1.39 | rest and hover 6.72; Platform hover 11.24 |
| 9 | D | `… .s2l-shell-v9.s2l-shell-v9.s2l-shell-v9 .s2l-record-list a:hover > svg` (`color: var(--s2l-ui-primary-hover)`) | Icon of a record-list row on hover | 2.60 | 7.64 |
| 10 | D | `… .s2l-nav-ai-status.is-pending` (`color: var(--s2l-ui-primary-hover)`) | Pending AI status icon in the navigation | 2.42 to 2.60 | 7.31 |
| 11 | D | `…[data-portal="platform"] .pa-dashboard-v3 .pa-dashboard-range-picker button[aria-pressed="true"]` (`color: var(--s2l-ui-primary-ink)`) | Platform dashboard, the selected chart range | 2.26 | 11.19 |
| 12 | D | `…[data-portal="platform"] .pa-email-environment-item dd.is-neutral` (`color: var(--s2l-ui-primary-hover)`) | Platform e-mail settings, the neutral environment value (a rest state) | 2.60 | 7.64 |
| 13 | D | `…[data-portal="platform"] .platform-accounts [data-account-role="platform_admin"] .accounts-avatar` (`color: var(--s2l-ui-on-primary)`) | Platform accounts, initials of a Platform admin (a rest state) | 2.26 | 6.54 |
| 14 | M | `html[data-portal="school-be1"][data-theme="dark"] .manager-quota-product-top > span.is-monthly` (`color: var(--s2l-ui-butter-ink)`) | School Manager video quota, the "monthly" badge (a rest state) | 1.67 | 9.45 |

Rows 9, 10 and 12 to 14 are the reverse case of the request: dark text or a primary-fill colour
on a dark surface. Rows 12 to 14 are rest states that the harness reached through a variant
class; they are real screens, so they are fixed here.

Checked and left as they are, because the real screen is readable:

- A rule that fails when the harness builds it from the selector alone, while the real class
  combination passes: `.s2l-confirm-action.is-primary` and `.is-danger` (always on a `Button`),
  and the utility `enabled:hover:bg-primary-hover` alone.
- Classes that no TSX file renders: `.tw-item`, `.chip`, `.table`, `.tw-chip`, `.is-mint`,
  `.is-amber`, `.is-lift`, `.tw-btn.is-danger`, `.tw-btn.is-ghost` outside Teacher, and
  `.pa-button.is-danger`.
- `.pa-shortcut:hover`: the label is a `<strong>` with the ink colour, 14.95.
  `.pa-org-feedback-link`: the real link computes `#E8DAFF`, 9.75 to 12.87.
- Platform navigation hover rules: the real shell overrides them.
- Elements without text: `.pa-school-stack` chart segments, `.pa-dashboard-chart-legend i.is-line`,
  the dot in `.s2l-status-badge[data-tone="info"]`, the dot in `.s2l-session-status`, and
  `.s2l-login-submit-icon` (4.37, an icon chip of the older login layout).
- `.manager-quota-cancel:hover` and `.manager-quota-reconcile:hover`: a fixed light fill with a
  fixed dark label, readable as a light chip on the dark page.
- `.s2l-date-field.is-empty-idle .s2l-date-input` (1.00): the empty date field hides its
  placeholder on purpose.
- The other four School Manager state rules with a fixed light background
  (`.s2l-account-menu-action:hover`, `.s2l-manager-section-tabs a:hover`,
  `.manager-feedback-thread:hover`, `.assignment-class-choice:hover`) already had a dark rule.
- Teacher lesson deck (`TeacherDeckPresentation.tsx`, utilities `hover:bg-slate-800`,
  `hover:!bg-slate-200`, `hover:!bg-blue-800`, `hover:bg-blue-500`): measured with the real class
  combinations inside `div.teacher-deck-presentation`, 7.09 to 16.58. The deck files carry another
  session's uncommitted work and were not edited.

Unsure, not changed:

- Platform `html[data-portal="platform"] .pa-page button.bg-danger-base:disabled`
  (`admin-components.css:47`): a disabled danger button keeps a white label on `#FF8877`, 2.32. A
  disabled control is outside the AA text rule, and in Teacher and School Manager the same button
  takes the muted disabled look (8.83). Whether Platform should follow is a design call.
- School Manager `tokens.css:1315` and `1638`, `.tw-btn.is-danger:hover` (1.67): no TSX file
  renders `.tw-btn.is-danger`, so no screen shows it today.
- `Button.tsx`, danger variant: `enabled:hover:bg-coral-700` produces no CSS, because the theme has
  no `--color-coral-700` key. Outside Platform the danger button therefore has no hover change, in
  either theme. It is not a contrast bug and was left alone.
- Rest states were not audited one by one. The harness reaches a rest state only through a variant
  class or a real class combination. Fixed rest-state colours such as
  `.manager-quota-payment-hold strong { color: #60430f }`, and other uses of
  `color: var(--pa-primary)` as a text colour in Platform, can still be below 4.5:1 in the dark theme.
- The harness builds elements from selectors; it does not render the React pages. Text inside a
  nested component with its own colour, or a state that only script sets, can differ.

Test: `apps/web/src/shared/theme/__tests__/darkStateContrast.test.ts` (new, 5 tests) reads the
stylesheets from disk, as the item 13 test does, and computes contrast from the dark tokens in
`shared/styles/tokens.css`:

- the overview card has a dark rule for hover and `:focus-visible` with a token background, and
  the title, description and link colours reach 4.5:1 on it;
- every rule in `manager-dark.css` starts with `html[data-portal="school-be1"][data-theme="dark"]`;
- a guard: every state rule in `school-manager/be1/styles/*.css` with a fixed light background has
  a dark rule for the same class and state in `manager-dark.css` or `dark-theme.css`;
- the filled-button rules exist with the right selectors and values, and white reaches 4.5:1 on
  both stops of the hover gradient, as `--s2l-ui-coral-50` does on the two danger fills;
- the icon, chart-range, Platform rest-state and quota-badge rules exist with their token values.

The test fails without the fix: run against copies of the stylesheets without the item 20 rules,
4 of the 5 tests fail, and the guard names `.school-manager-overview-card:hover`.

Commands and results (2026-12-08, after the last edit):

| Command | Result |
|---------|--------|
| `npx vitest run src/shared/theme/__tests__/darkStateContrast.test.ts` | 1 file, 5 tests passed |
| The same test against copies of the stylesheets without the item 20 rules | 4 failed, 1 passed, as expected |
| `npx vitest run src/shared src/modules/school-manager src/modules/teacher src/modules/platform-admin --maxWorkers=8` | 152 files passed, 1548 tests passed |
| `npx tsc -b` | exit 0, no output |
| `npm run lint` (`oxlint`) | exit 0, 0 errors, 104 warnings, none in the new test file |
| `python tools/validate_harness.py`, `validate_repository_security.py`, `validate_architecture.py` | exit 0 |
| `git diff --check` | exit 0 |
| Browser harness, dark theme, after the fixes | every row of the table above at or over 4.5:1 in its own portal |

Changed files for item 20:
`apps/web/src/shared/theme/dark-theme.css` (one block appended at the end; the hunk of another
session higher in the file is untouched),
`apps/web/src/modules/school-manager/be1/styles/manager-dark.css` (two rules appended),
`apps/web/src/shared/theme/__tests__/darkStateContrast.test.ts` (new),
`features/FEAT-116-parent-share-exact-age/plan/PLAN.md` and this file.

Not done, and known gaps:

- No check in the running app and none on staging: the pages need a signed-in session and data.
  The harness uses the live stylesheets in a real browser engine, but not the React pages. After
  deploy, in the dark theme: hover and tab to the four School overview cards; hover a primary and
  a danger button in each portal; open the Platform dashboard range picker and the accounts list.
- The vitest count includes the uncommitted work of the other sessions in this checkout.
- Not committed.

### Item 21: support needs removed from every screen (2026-12-08)

Owner decision of 2026-12-08: the support-needs part of the child profile ("Nhu cầu hỗ trợ") is
not shown or edited anywhere. Web and mobile client code only. The backend is unchanged: no route,
table, migration or SRS edit.

What changed:

- Web Teacher, `TeacherProfilePanels.tsx`: the "Nhu cầu hỗ trợ" button and the whole
  `SupportNeedsPanel` are removed, with their helpers and messages. The profile actions row keeps
  one button, "Lịch sử hồ sơ"; the history and edit panel is unchanged.
- Web client, `teacherProfileApi.ts`: `getSupportNeeds`, `putSupportNeeds`, `supportNeedsBody` and
  the three support-needs types are removed. `errorEnvelope.ts` and `teacherHttp.ts` lose the
  `SUPPORT_NEEDS_UNAVAILABLE` message.
- Platform Admin, `adminEventLabels.ts`: the labels for `profile.support_needs.read` and
  `profile.support_needs.write` are removed. `eventLabel` falls back to "Hoạt động quản trị", so an
  old audit row with one of these actions shows that general label and not the raw action code.
- Parent mobile, `ChildNotesScreen.tsx`: the card "Cách bé học tốt hơn" (the fields "Điều cần lưu
  ý" and "Ghi chú thêm", the four suggestion chips and the save button) is removed. The screen
  starts with "Điều bố mẹ ghi lại", which keeps its form, list, empty text and reload notice.
- Parent mobile, `useChildNotes.ts`: the hook reads and adds the Parent's notes only. The text for
  a refused note no longer speaks of supporting the child; the conflict text is removed because
  only the support-needs save could raise it.
- Parent mobile client: `SupportNeeds`, `readSupportNeeds` and the two length limits leave
  `parentFamily.ts`; `getSupportNeeds` and `putSupportNeeds` leave `ParentPorts.ts` and
  `ParentApi.ts`; `getSupportNeeds` and `saveSupportNeeds` leave `ParentFamilyUseCases.ts`; the
  preview data in `ParentVisualPreviewHarness.tsx` follows.

Checked and left as they are:

- The Parent share fields are DISPLAY_NAME, AGE_BAND, AGE_MONTHS and INTERESTS_SUMMARY. Support
  needs was never a share field, so no backend contract forces the client to send it and nothing
  is blocked.
- School Manager screens have no support-needs part.
- `teacherProfileShareApi.test.ts` still sends a `support_needs` key in one shared profile reply
  and expects the client to refuse it. This is a guard that an unknown field is never shown; it is
  not a screen.
- The backend routes `/support-needs` (Teacher and Parent), their tables and the API documents
  under `docs/api/` still describe support needs. Neither client calls these routes now.

Tests:

- `TeacherProfilePanels.test.tsx`: the eight support-needs tests are removed; `offers the profile
  history only (FEAT-116)` checks that the row has exactly one button.
- `T05ClassesScreen.test.tsx`: `offers the profile history on roster rows and no support-needs
  entry (FEAT-116)` checks that the roster page has no "Nhu cầu hỗ trợ" button.
- `teacherProfileApi.test.ts`: the four support-needs route tests are removed; two tests keep the
  same error-envelope checks on the profile edit route (`preserves STALE_REVISION
  current_version`, `keeps diagnosis field errors as field and code only`).
- Mobile `parentNotesRecovery.test.ts`: the two support-needs tests are replaced by `loads the
  notes, adds one, and holds no support-needs field (FEAT-116)` and `blocks adding while the notes
  cannot load, and recovers on reload`; the two tests on switching children are unchanged.
- Mobile `parentFamily.test.ts`: the reader and the PUT request for support needs are removed from
  two tests.

| Command | Result |
|---------|--------|
| `npx vitest run src/modules/teacher src/modules/platform-admin src/shared --maxWorkers=8` (in `apps/web`) | 131 files passed, 1271 tests passed |
| `npx tsc -b` (in `apps/web`) | exit 0, no output |
| `npm run lint` (`oxlint`, in `apps/web`) | exit 0, 0 errors, 104 warnings |
| `npx vitest run tests --maxWorkers=8` (in `apps/ui-mobile`) | 45 files passed, 444 tests passed |
| `node scripts/validate-ui-copy.mjs` (in `apps/ui-mobile`) | `UI_COPY_AND_RECOVERY_VALID` |
| `npm run typecheck` (in `apps/ui-mobile`) | exit 0 |
| `python tools/validate_harness.py`, `validate_repository_security.py`, `validate_architecture.py` | exit 0 |
| `git diff --check` | exit 0 |

`apps/ui-mobile` has no lint script. A search of `apps/` for the support-needs names and the text
"Nhu cầu hỗ trợ" finds only four lines, all in the three test files named above.

Changed files for item 21:
`apps/web/src/modules/teacher/components/TeacherProfilePanels.tsx`,
`apps/web/src/modules/teacher/components/__tests__/TeacherProfilePanels.test.tsx`,
`apps/web/src/modules/teacher/pages/__tests__/T05ClassesScreen.test.tsx`,
`apps/web/src/shared/api/teacherProfileApi.ts`,
`apps/web/src/shared/api/__tests__/teacherProfileApi.test.ts`,
`apps/web/src/shared/api/errorEnvelope.ts`,
`apps/web/src/shared/api/teacherHttp.ts`,
`apps/web/src/modules/platform-admin/components/dashboard/adminEventLabels.ts`,
`apps/ui-mobile/src/parent/application/parentFamily.ts`,
`apps/ui-mobile/src/parent/application/ports/ParentPorts.ts`,
`apps/ui-mobile/src/parent/application/use-cases/ParentFamilyUseCases.ts`,
`apps/ui-mobile/src/parent/infrastructure/http/ParentApi.ts`,
`apps/ui-mobile/src/parent/presentation/navigation/useChildNotes.ts`,
`apps/ui-mobile/src/parent/presentation/screens/ChildNotesScreen.tsx`,
`apps/ui-mobile/src/parent/presentation/ParentVisualPreviewHarness.tsx`,
`apps/ui-mobile/tests/parentFamily.test.ts`,
`apps/ui-mobile/tests/parentNotesRecovery.test.ts`.

Not done:

- No check in a browser, on a device or against a running backend; the checks are the unit and
  component tests above.
- Support-needs data already saved on staging stays in the database; no screen reads it.
- The backend routes, the SRS and `docs/api/` were left as they are. Removing or hiding them needs
  a separate owner decision.
- Not committed.
