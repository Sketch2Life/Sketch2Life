# Feature plan: Parent home redesign and fewer, lighter screens

- Status: APPROVED
- Plan revision: 1
- Implementation status: CODE_DONE, emulator check pending (superseded by revision 2 in PLAN.md)

## Goal

The Parent app home shows only a hero, one button and one tile, so the lower half of the screen is empty.
Rebuild it around what a parent uses most, merge screens that do the same job, and swap text for pictures where a
picture says the same thing.

## Scope

1. Home (`HomeScreen.tsx`)
   - Header: logo, child chip, bell with an unread dot.
   - Hero picture with the "Chụp tranh" button and the gallery button laid over it.
   - The session in progress (existing continue card).
   - Video units left, as a small chip that opens the quota screen.
   - "Video gần đây": the latest finished sessions, each with a topic picture; tap to watch.
   - "Giáo án cho bé": a horizontal row of lessons with topic pictures; tap to open the lesson.
   - Shortcut grid with pictures: lesson library, the child's stories, notes about the child, teacher.
   - Each section hides itself when it has nothing to show; no new backend calls beyond the existing list reads.
2. Merge screens that do the same job
   - Settings list: drop "Hoạt động" (the same history as the "Truyện" tab).
   - "Chia sẻ với giáo viên" and "Bài giáo viên dạy" become one "Giáo viên" screen with two segments.
   - The single "Trong buổi vẽ" toggle moves onto the settings list as a switch row; its own screen route goes.
3. Less text, more pictures
   - Lesson cards and history cards use the existing topic pictures instead of a generic book or tick icon.
   - Empty states use the existing illustrations instead of a paragraph.

Pictures come only from images already in `apps/ui-mobile/assets/` (home, topics, applied) and from Ionicons. No new
generated image is added, so no new visual-approval cycle is needed. Should a new image be wanted, it goes through
`assets/generated/` and visual approval first.

Out of scope: backend changes, the capture/story/video flow screens, the auth screen, the Teacher web.

## Acceptance criteria

- Home on a 1080x2424 emulator fills the first screen with no empty band below the last section when data exists.
- Home with no runs and no lessons still shows hero, capture buttons and shortcut grid (no blank sections, no errors).
- "Hoạt động" no longer appears on the settings list; the "Truyện" tab still opens the history.
- One "Giáo viên" screen shows both the share codes and the lessons the teacher taught.
- The "Trong buổi vẽ" toggle works from the settings list and keeps its stored value.
- `pnpm --filter ui-mobile typecheck` and `pnpm --filter ui-mobile test` pass (tests updated where they pin old copy).
- Screenshots of home, settings and the teacher screen are kept in `evidence/screenshots/`.

## Risks and mitigations

- Source-string tests pin old copy and layout: update them alongside the change and say which ones.
- Home now reads runs, run contents, lessons and quota on arrival: reuse existing hooks, read once per arrival.
- Logging out on app exit (emulator): navigate in-app only during checks.

## Verification plan

Typecheck, unit tests, UI copy validator; release APK on the emulator; screenshots of each changed screen.

## Evidence plan

`evidence/screenshots/` and `evidence/README.md` with commands and results.
