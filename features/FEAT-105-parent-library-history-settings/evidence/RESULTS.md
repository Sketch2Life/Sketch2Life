# FEAT-105 results (2026-11-30, plan revision 1)

App only (`apps/ui-mobile`). No backend, API, database or SRS change.

## What changed

| Plan | Result |
|---|---|
| 1 Home | "Tập vẽ" and its wiring removed; one wide "Kho giáo án" entry |
| 2 Library | Tab "Giáo án"; accent-free search with topic chips, count and no-result state; invitations and groups behind one button; the picker has the same search; all lesson pages read (at most 10 of 50) |
| 3 History | Cards name the activity (else story, drawing, date); "Chi tiết" view with activity, safety note, story; cancel and delete inside it; content read per run, three at a time, in memory only |
| 4 Settings | Tab "Cài đặt"; quota card first, read on every arrival; row "Cài đặt" renamed "Trong buổi vẽ" |

## Checks

- App tests: 397 passed, 5 failed. The same 5 failed before this change (baseline 377 passed, 5 failed). Run with
  soft assertions, their 7 failing assertions are about the learning controller, the activity screen, activity
  selection and the activity API routes, none of which this change touches.
- Type check passed; UI copy check valid; repository security check passed.
- Existing tests updated to the approved screens: the settings title, the two tab labels, the preview tab labels,
  and the quota row replaced by the quota card.

## Seen with made-up data (preview, no sign-in)

- Web preview at phone size: home, library, search "con buom", no result, invitations, settings, history, details.
  Screenshots `screenshots/web_*.jpg`.
- Android emulator: library, search "con buom" finds "con bướm" on the device, settings, history, details, tab bar;
  Android Back goes from the details to the list. Screenshots `screenshots/emulator_*.webp`. The preview now answers
  Android Back the way the app does (preview only).

## Not verified

- The signed-in app with real server data: the emulator is back on the normal build at sign-in, waiting for the
  owner. Not yet seen live: activity names from real runs, the quota card from the server, invitations.

## Known limits

- The history asks the server once per listed session (up to 25 per page) to name it.
- Search works on the lessons read to the phone; beyond 500 lessons the rest are not searched.
- On "Cài đặt" the quota card comes first, so the child's profile and "Dùng hồ sơ này" sit lower than before.
