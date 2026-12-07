# FEAT-102 revision 2 results (2026-11-29)

## Acceptance criteria

| # | Check | Result |
|---|---|---|
| R1 | a picture of every reachable screen before and after | **met**: `r2-before/`, `r2-after/`, sheets `r2_after_sheet_*.png`. States 34 to 38 are new and have no "before" |
| R2 | the main button is seen without scrolling | **met** on topic, subject, idea, understanding, activity, story and profile form (pictures 03, 04, 11, 12, 13, 18, 21, 22) |
| R3 | back: decision tested; every screen with an arrow registers it | **met in tests** (`tests/parentCalmDesignRound2.test.ts`); **not pressed on a device** |
| R4 | no button label invisible or cut | **met** in the pictures; the two collapsed buttons of the topic drawing guide are readable (14) |
| R5 | revision 1 SRS statements remain; §10.1 warning added | **met**: source checks pass; the warning shows with a chosen picture (34) |
| R6 | type check passes, no new test failure | **met**: type check passes; 365 passed, 5 failed (the same 5 as before); copy check and repository security check pass |
| R7 | removed and added text listed | `R2_TEXT_CHANGES.md` |

## How the pictures were made

A temporary page laid the real screen components, with made-up data, over the running app. It was removed again;
`ParentExpoApp.tsx` differs from its state before the page only by the two lines of the back handling. The pictures
show layout, not behaviour against the server.

## Not verified

- Android back on a device (pressing it signs the account out if the handling is wrong).
- A field with the keyboard open: the emulator shows only a floating keyboard bar (38), not a soft keyboard.
- Any screen against the real backend; the video player with a video.
- iOS.

## What happened on the emulator

When the temporary page was removed the app loaded from the start and now shows sign-in: the demo account has to
sign in again. The session is kept in memory only.

## Changed expectations in older tests

`parentSrsBehavior.test.ts`: the "skip" control of the lesson drawing guide is a text button; the library list is a
view, not a card.

## Rulings

1. The lesson guide's last step says "Xong, tiếp tục": it leads to the context review, not to the camera. When steps
   remain, "Bước tiếp" is the main button; "Bước trước" replaces "Quay lại bước đầu".
2. Lesson picker: "Không dùng bài học" calls the existing clear action, which no control called before.
3. Video: before the video is opened "Mở video" is the main button and finishing the session is a soft one.
4. Activities: details open for the chosen one only; the safety note always shows.
5. The removed "Cần xác nhận" line on the transcript: the confirm button says it.
6. Back on home and sign-in is left to the system.

## Open

- Context review still shows the profile revision reference, a technical string (kept for SRS 5.1 step 7).
- A story with a learning note also shows the AI authorship line; they say nearly the same.
- `HandoffScreen` and `VideoCandidateScreen` cannot be reached; nothing was removed.
- Sign-in still shows "Google chưa được cấu hình" on this build (configuration, not layout).
