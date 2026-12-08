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
