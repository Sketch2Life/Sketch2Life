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

Added on 2026-12-08 from the owner's check of the School Manager page "Duyệt học liệu"
(`/school/review-content`); web only, no migration, no backend change:

18. The Manager review detail shows the lesson as fully as the Teacher lesson view, read-only: age band, drawing subject, script direction, every activity field with its kind ("Trong lớp", "Ngoài trời", "Kết hợp"), the lesson picture the Teacher uploaded, and the slide preview ("Xem trình chiếu"). It reuses the Teacher read-only components and hooks. The decision flow (confirm box, reason, "Duyệt công khai", "Yêu cầu chỉnh sửa") is unchanged. The catalog SVG drawing and the progressive strokes in the preview were left out of item 18 because their routes accepted the `teacher` role only; item 18b adds them.

Owner decision of 2026-12-08, relayed by the coordinator session: the School Manager may read the drawing of the lesson under review. Backend and web; no SRS edit, no migration:

18b. A School Manager (`school_admin`) of the same organization may read the approved catalog drawing a lesson uses and its drawing steps, read-only. Three routes change from `teacher` to `teacher` or `school_admin`: `GET /api/svg-catalog/v1/organizations/{org}/assets`, `GET /api/svg-catalog/v1/organizations/{org}/assets/{id}` and `POST /api/teacher/v1/organizations/{org}/ai/preview-drawing` (local strokes, no AI call). For a Manager the list is fixed to approved drawings and a drawing that is not approved answers 404. Every write route of the catalog (create, submit, guide revisions), the guide-revision list and every other Teacher AI route stay Teacher-only; the Manager page gets no picker, search or approval control. The web review page then shows the drawing box ("Hình vẽ mẫu") and the progressive strokes in the slide preview, as the Teacher view does.

Owner decision of 2026-12-08, relayed by the coordinator session: a Teacher is told in the inbox when the School Manager decides their Public lesson request. Backend and web; no SRS edit, no migration; web push stays out of scope:

19. When the School Manager approves or returns a Teacher's Public lesson request (`POST /api/lesson-library/v1/organizations/{org}/access-grants/{id}/decision`), the Teacher who owns the lesson gets one inbox notice, written in the database transaction of the decision: `LESSON_PUBLIC_APPROVED` or `LESSON_PUBLIC_CHANGES_REQUESTED` (template version 1, kind `LESSON_REVIEW`, recipient role `teacher`, not push-eligible). The notice carries two opaque parameters only, `lesson_ref` and `version_no`; the Manager's reason is free text and is not copied, and no child data is sent. The dedupe key is built from the grant id, its new revision and the decision, so a replayed or retried decision adds no second notice. An author who is not an active Teacher of the organization gets none, and a failed decision writes none. The web inbox shows Vietnamese text for both types ("Giáo án đã được duyệt công khai", "Quản lý trường yêu cầu chỉnh sửa giáo án") and a link "Mở giáo án" that opens that lesson on the Teacher lesson page (`/teacher/t02-lesson-authoring?lesson=<id>`); opening an unread notice marks it read. Notification display text is kept in the web code (owner decision), not taken from the SRS.

Acceptance: a unit test per item; teacher vitest, tsc -b, lint, validators pass; backend tests if the backend changes.

Owner request of 2026-12-08, relayed by the coordinator session: in the dark theme the School Manager overview shortcut cards turn near-white on hover while their text stays light. Web CSS only; no backend, route or SRS change:

20. In the dark theme no hover, focus, active or selected state puts light text on a light fill, or dark text on a dark fill, in the School Manager, Teacher and Platform Admin portals. The School overview shortcut cards ("Lớp học", "Duyệt học liệu", "Nhóm phụ huynh", "Phân công giáo viên") keep a dark surface on hover and on keyboard focus. The same class of bug is audited in the three portals and fixed where a real screen shows it: the hover of filled primary buttons, the label of filled danger buttons, two icons, the selected chart range of the Platform dashboard, two Platform rest states (the neutral e-mail environment value and the initials of a Platform admin account) and the "monthly" quota badge. Every new rule is gated by `data-theme="dark"`, so the light theme does not change. The fixes go to `shared/theme/dark-theme.css` and `school-manager/be1/styles/manager-dark.css` only; the role stylesheets and the Teacher deck files are not edited.

Acceptance for item 20: every fixed pair has a contrast of at least 4.5:1 (WCAG AA), measured from the computed styles of the live stylesheets; a test reads the stylesheets and fails without the fix; shared, school-manager, teacher and platform-admin vitest, `tsc -b`, lint and the validators pass; every fixed selector and every unsure one is listed in `evidence/RESULTS.md`.

Owner decision of 2026-12-08, relayed by the coordinator session: the support-needs part of the child profile ("Nhu cầu hỗ trợ") is removed from every user-facing screen. Web and mobile client code only; no backend, route, table, migration or SRS change:

21. No screen shows, edits or offers the child's support needs. Web Teacher: the class roster profile actions keep "Lịch sử hồ sơ" only; the "Nhu cầu hỗ trợ" button and its panel are gone, with the client calls `getSupportNeeds` and `putSupportNeeds`, their types and the `SUPPORT_NEEDS_UNAVAILABLE` message. Platform Admin: the two audit labels for `profile.support_needs.read` and `profile.support_needs.write` are gone; an old audit row with one of these actions shows the general label "Hoạt động quản trị". Parent mobile: the notes screen ("Ghi chú về bé") keeps the notes a Parent writes ("Điều bố mẹ ghi lại"); the card "Cách bé học tốt hơn" (category, extra note, suggestion chips, save button) is gone, with the hook state, the use cases, the port methods, the HTTP calls and the reader behind it. The Parent share fields were never a part of this (DISPLAY_NAME, AGE_BAND, AGE_MONTHS, INTERESTS_SUMMARY), so no backend contract forces the client to send support needs. School Manager screens had no support-needs part. The backend routes `/support-needs` stay as they are and are no longer called by either client.

Acceptance for item 21: no "Nhu cầu hỗ trợ" text or support-needs call is left in `apps/web/src` or `apps/ui-mobile/src`; the profile panel, the roster page and the notes screen still work with no empty heading; teacher, platform-admin and shared vitest, `tsc -b`, lint, the mobile tests and typecheck, and the validators pass.
