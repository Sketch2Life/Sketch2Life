# FEAT-115 status

- Plan revision 4: APPROVED (2026-12-07). App changes done, tests green, release APK installed on the emulator.
  NOT checked on the device (the reinstall signed the app out). Backend NOT deployed. Nothing committed.

## Revision 4

- Merged origin/deploy/staging-cloud (6 teammate commits) into the working tree; 7 conflicts resolved. The teammate's
  centre tab-bar button is the only capture button; the home picture has no button. Pre-merge work stays in
  `git stash list` ("FEAT-115 before merging").
- One teammate test was already red (`'<Switch'` also matched `<SwitchIndicator`); the assertion was tightened.
- Root cause of "Chưa tải được giáo án của nhóm" and the nameless group: the per-group lessons route and the name and
  count fields exist only in the uncommitted backend code; staging answers 404 for the route.
- App: invitation screen split into two tabs with counts and red dots; red dots on the tab bar; group detail title and
  404 message; video player first with "Xem ngang toàn màn hình" (landscape lock); session detail sections fold.
- Checks: tsc clean; vitest 45 files, 442 tests passed; UI copy check valid; repository security check passed.
  Backend: two OpenAPI catalog tests fail both here and on the clean merged HEAD (pre-existing).

- Plan revision 3 (layout): APPROVED (2026-12-07). Implementation: code done, tests green, release APK built and
  installed; "after" screenshots wait for the owner to sign in again (the reinstall signs the app out).

## Revision 3 done

- A, home: hero 300 → 200 px so recent videos show on the first screen; section links read "Xem tất cả"; the
  Ghi chú / Giáo viên / Nhóm tiles and the wide "Kho giáo án" tile are gone (child page, settings and the tab cover them).
- B, third tab renamed "Truyện" → "Video" (film icon); its screen is "Video của bé" with no back button, and the
  phone's back key returns home (`fallbackForStep('history') = 'home'`). Loading shows above the list; the empty state
  reads "Chưa có video nào" with a "Chụp tranh" button.
- C, library: empty state adds one line saying where lessons come from; the invitation button now reads "Lời mời".
- D, settings: "Đăng xuất" in its own group at the end, app version below it.
- Finding: during the check the staging server returned no PUBLIC/SHARED lessons (home and library both empty);
  data, not an app bug.

## Revision 3 checks

- `tsc -p tsconfig.typecheck.json`: clean. `vitest run tests`: 44 files, 441 tests passed (pins updated for the
  tab name, the history entry and the removed tiles). `validate-ui-copy.mjs`: UI_COPY_AND_RECOVERY_VALID.
- Before screenshots: `evidence/screenshots/rev3/before/` (home, video tab, library, settings).

- Plan revision 2: APPROVED (2026-12-07). Implementation: IN_PROGRESS. Code done for parts A–D and covered by tests;
  release APK build and emulator screenshots pending (the app was logged out by the reinstall).

## Revision 2 done

- A, home: one "Chụp tranh" button on the hero (gallery button gone); the round camera button left the tab bar, which
  now has four plain tabs. With no child yet the button opens profile creation; with several, the child picker first.
- B, settings rebuilt as a platform-style list: account card, child avatars (tap opens the new child page), sections
  "Gói và lượt video", "Gia đình và trường", "Ứng dụng" with the current value on each row, app version, and
  "Đăng xuất" behind a confirmation. Help, privacy and terms rows stay hidden until real URLs exist (choice 3).
- New child page (`ChildProfileScreen`): edit, notes, teacher, one-line consent state, delete profile.
- C, parent groups: the list now merges invitations (the memberships endpoint returns only ACTIVE rows); each card
  shows group, school, number of parents, number of shared lessons and the joined date; invitations read
  "Trường X mời bạn vào nhóm Y". A joined group opens a detail page with its lessons (topic pictures, tap opens
  the lesson) and "Rời nhóm" behind a confirmation. No other parent is named or shown.
- Backend: four optional fields on `ParentGroupMembershipV1` (V1, choice 4), `GET /me/parent-groups/{id}/lessons`
  (404 unless the parent has an active membership). Leaving uses the existing member DELETE route with `If-Match`.
- D4, parent account deletion: split to a separate feature (choice 2), not built here.

## Revision 2 checks

- Mobile: tsc clean; vitest 44 files, 441 tests passed (3 new in `parentFamily.test.ts`); UI copy valid.
- Backend: group identity and route tests pass (21). Two OpenAPI catalog tests fail the same way on an untouched HEAD
  copy (pre-existing baseline).
- Backend changes need a Railway deploy before the names, counts and group lessons appear in the app; until then the
  screen falls back to "Nhóm phụ huynh" with no counts.

## Revision 1 (history)

- Plan revision 1: APPROVED (2026-12-07). Implementation: IN_PROGRESS — code done, emulator check pending.

## Done

- Home: logo + video units chip + bell with unread dot; child chip; hero picture with "Chụp tranh" and gallery
  buttons laid over it; session in progress; "Video gần đây" row (completed sessions, topic pictures, tap to watch);
  "Giáo án cho bé" row (up to 6 lessons, tap opens that lesson in the library); three shortcuts (Ghi chú, Giáo viên,
  Nhóm). With no video yet, a three-step picture strip (Bé vẽ → Chụp tranh → Xem video) takes the row's place; with no
  lesson, one "Kho giáo án" tile.
- Settings list: "Hoạt động" removed (the "Truyện" tab is the same history); "Bài giáo viên dạy" and
  "Chia sẻ với giáo viên" are one "Giáo viên" row; "Trong buổi vẽ" is a "Gợi ý nét vẽ" switch on the list.
- New `TeacherScreen` with two segments (Chia sẻ / Bài đã dạy) over the existing share and delivery content.
- Lesson library rows and history cards show a topic picture (`pictureForText`, whole-word match) instead of a book
  or state icon; the lesson topic line is dropped from the row (still read by screen readers).
- New `openLessonInLibrary` in the controller and `useHomeLessons` hook; home reads runs, run contents and the video
  units on arrival through the existing loaders.

## Files

`apps/ui-mobile/src/parent/presentation/`: `ParentExpoApp.tsx`, `screens/HomeScreen.tsx`, `screens/ProfileScreen.tsx`,
`screens/TeacherScreen.tsx` (new), `screens/ShareGrantsScreen.tsx`, `screens/ShareDeliveriesScreen.tsx`,
`screens/LessonGalleryScreen.tsx`, `screens/StoryHistoryScreen.tsx`, `components/ui.tsx` (`SwitchRow`),
`components/topicVisuals.ts` (`pictureForText`), `navigation/useParentController.ts`, `navigation/useHomeLessons.ts`
(new). Tests updated where they pinned old copy: `parentRunContent`, `parentRunHistory`, `parentSettingsHome`,
`parentSrsBehavior`.

## Checks

- `tsc --noEmit -p tsconfig.typecheck.json`: no errors.
- `vitest run tests`: 438 passed.
- `node scripts/validate-ui-copy.mjs`: UI_COPY_AND_RECOVERY_VALID.

## Open

- `SettingsScreen.tsx` stays for the visual preview harness only; the app no longer routes to it.
- Not committed.
