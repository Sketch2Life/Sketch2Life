# FEAT-102 results (2026-11-29)

## Acceptance criteria

| # | Check | Result |
|---|---|---|
| 1 | no brown crayon colour or dark outline left; contrast pairs pass | **met** (`tests/parentCalmDesign.test.ts`, contrast test of `parentSrsBehavior.test.ts`) |
| 2 | three radii; no text under 13 except tab labels at 12 | **met** in source (same test); the development preview harness is not covered |
| 3 | home, library, family at most 40 % of today's words | **met for home (35 %) and family (39 %)**; **library 64 %** with the server error banner on screen, 38 % without it (`count_words.py`) |
| 4 | removed sentences listed, none of the kept kinds among them | listed in `TEXT_CHANGES.md`; see "Sentences worth the owner's look" |
| 5 | bottom bar fully visible above the gesture area | **met** (`after/home.webp`) |
| 6 | type check and app tests show no new failure | **met**: type check passes; 338 passed, 5 failed, the same 5 as before the change; copy check passes |
| 7 | emulator screenshot of every changed screen that can be reached | **partly**: see "Screens seen" |

## Screens seen on the emulator (`after/`)

- Through the app itself (backend not connected): home, library, family (with and without a chosen child), settings,
  notifications, video quota, session history. Settings was retaken after its note changed colour; that second picture
  is `after/settings.webp`.
- Account was looked at but not saved: it shows the demo account's address.
- With **made-up data**, the real screen components laid over the running app by a temporary file that was removed
  again (`ParentExpoApp.tsx` restored byte for byte at that moment): `made-up-*.webp` (capture empty and with a
  picture, story, story end, story rewrite, understanding, idea, activity). They show layout, not behaviour.
- Not seen after the change: sign-in, profile form, sharing, delivered lessons, lesson list contents and detail,
  lesson picker, topic, drawing subject, drawing guide, sketch guide, transcript, context, video, candidate video,
  hand-off, learning path.

## Faults found on the emulator and fixed

- "Yêu cầu xóa hồ sơ" was cut to "Yêu cầu xóa hồ" (Android measures bold centred text too narrow).
- An empty bordered box showed under "Bài học" when the list had failed to load.
- A blue note box remained on settings (also recoloured on quota and sign-in).

## Rulings

1. `ScreenFrame` lost `subtitle`, `step`, the brand image and the `creative` variant: one look, so no switches.
   Cost if wrong: screens without a back button no longer show the logo.
2. The step line covers four steps; topic, subject, idea, guide and capture are "Tranh"; understanding, transcript,
   context and activity are "Nhân vật". Cost: the old "n / 8" count is gone.
3. Library: the three parts open in place from three large rows, as the mockup shows; the invitation rows carry the
   number still waiting. The back button of the library tab is gone (the bottom bar goes home). A retry button was
   added to the error banner; it calls the same load as the tab.
4. Story: learning points open on tap; the AI's doubts and the source note stay visible. The rewrite field opens from
   the pencil button, and starts open after an unusable video.
5. Family: list rows show the mockup's short names; a screen reader hears the full ones.
6. Context screen keeps the profile revision text: SRS 5.1 step 7 lists it in what the adult reviews. The lesson's
   internal version id was removed; the lesson version number stays.
7. Tests that described the old look were changed to the approved one (44 lines of `parentSrsBehavior.test.ts`,
   1 of `parentDrawingTerminal.test.ts`).
8. The development preview harness was only adjusted so it compiles; it was not restyled.

9. After the text review, two things are shown again: the error screen says that the session data is incomplete, and
   a confirmed data-processing consent shows as one short line.

## Sentences worth the owner's look

- Story: "Video sẽ đọc đúng các câu dưới đây." is gone, as in the mockup. It told the adult that these exact words are
  spoken in the video.
- Home: "Từ nét vẽ đến câu chuyện. Chụp tranh của bé để tạo video riêng." is now only the picture's screen-reader
  label.

## Open, not changed by this task

- SRS §10.1 asks for a warning, with preview, that text in a drawing may identify a child before it goes to a
  provider. The capture screen showed no such warning before this change and shows none now; it only says when the
  picture is sent.
- The story screen can show both the learning note ("Hãy đọc lại trước khi xác nhận") and the line about AI
  authorship, which say nearly the same.
- The 5 failing tests look for code in the controller, the API and the activity screen that was already missing before
  this task.
- The notifications screen keeps its own header and card style, a little different from the other screens.
