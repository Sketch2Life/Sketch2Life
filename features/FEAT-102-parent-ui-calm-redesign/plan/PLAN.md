# FEAT-102: parent app with the same colours, fewer words, a calmer and newer look

- Status: revisions 1 and 2 IMPLEMENTED, nothing committed; revision 2 results in `../evidence/R2_RESULTS.md`
- Plan revision: 2 (end of this file)
- Implementation status of revision 1: DONE; library word target not met while an error banner shows; some screens not seen
- Request (owner, in chat, 2026-11-29, verbatim): "research UI hiện tại, fix lại UI màu deungs đó, nhma bớt chữ,
  hiện đại hơn" (read as: study the current UI; keep the colours; fewer words; more modern).

## What the app looks like today

Screens seen on the emulator (`../evidence/before/`) and the code in `apps/ui-mobile/src/parent/presentation`.

| # | Seen | Where |
|---|---|---|
| 1 | Two styles at once: the purple set (violet, lavender, cream) and an older "crayon" set with thick dark brown outlines, mint and butter boxes | library, profile, settings, notices; `components/ui.tsx` palette |
| 2 | A sentence under almost every title, helper notices inside cards, two headings for one list | every screen; 109 words on the family screen without scrolling |
| 3 | Small type: sizes 8 to 12 make up about half of all font sizes set | presentation code |
| 4 | About thirty different corner radii | presentation code |
| 5 | All-capital eyebrows and badges ("ĐANG CÙNG BÉ", "BẮT BUỘC", "TỪ BỨC TRANH CỦA BÉ") | home, capture, story |
| 6 | Version ids and hashes shown to parents | story details, context review |
| 7 | The "Sáng tạo" label of the bottom bar is cut by the gesture area | bottom bar |

## Design

Mockup: `../assets/generated/mockup.html` and `mockup.png` (home, capture, story review, library, family).

- **Colour (unchanged):** ink `#281451`, violet `#7435D5`, lavender `#F1E7FF`, cream `#FFFAF6`, muted `#70667C`, and
  the logo's yellow `#FFC84D` for progress only. The brown crayon set is retired.
- **Type:** the system font as now. 24 title, 18 section, 15 body, 13 smallest (12 for tab labels).
- **Shape:** three radii (12, 20, full). No dark outlines; one soft shadow, only on the one thing to continue.
- **One screen, one main button.**
- **The one distinctive element:** a drawn line through the four real steps (Tranh, Nhân vật, Truyện, Video), in place
  of today's step pill and segment bar.
- **Words:** no sentence under a title; no eyebrows or "required" badges; a list row is an icon and a name; explanations
  that only describe the screen go. **Kept:** what is sent and when, AI authorship, what the child will learn with its
  sources and the AI's doubts, remaining counts, errors with their action, confirmations before deleting. Screen
  reader labels stay as full as now.

## Steps

1. Read the current SRS for statements a screen must show; list them before removing anything.
2. Shared parts: one palette and the type and radius scales in `components/ui.tsx`; screen header, buttons, notice,
   list row, progress line; bottom bar (labels and safe area).
3. The five mockup screens: home, capture, story review, library, family.
4. The other screens: subtitles, helper notices and technical text cut the same way (context, video, settings,
   notifications, account, quota, history, lessons, idea, topic, subject, understanding, drawing guide, hand-off,
   sign-in).
5. Tests for changed words; type check; emulator screenshots after.

No change of flows or behaviour, no new library or font, no backend change. Other uncommitted work in these files
(story, video and drawing guide screens) is kept.

## Acceptance criteria

| # | Check |
|---|---|
| 1 | no brown crayon colour or dark outline left in the parent screens; contrast pairs still pass |
| 2 | corners use the three radii; no text under 13 except tab labels at 12 |
| 3 | home, library and family show at most 40 % of today's words without scrolling |
| 4 | every removed sentence is listed in the evidence, and none of the kept kinds above is among them |
| 5 | the bottom bar is fully visible above the gesture area (screenshot) |
| 6 | type check and app tests show no new failure |
| 7 | an emulator screenshot of every changed screen that can be reached |

## Risks

- A removed sentence may be one the SRS requires: step 1 and check 4.
- The mockup is HTML; the phone's font and spacing will differ a little.
- The emulator's backend was not connected while looking, so the capture, story and video screens were read from code,
  not seen. Their screenshots after the change need the backend running.
- Another session also edits `apps/ui-mobile`; changes are made on the current files without reverting any.

## Mockup stand-ins

The two scene pictures on the story screen are topic images of the app, in place of scene previews. The story text is
made up.

## Revision 2 (2026-11-29): every screen, and the way through it

Request (owner, in chat, verbatim): "Research full màn và fix đi, nãy mock up có 5 màn ?, tối ưu cả UI UX".
Audit of all screens with pictures: `../evidence/R2_AUDIT.md`. The look is the approved one (FEAT-102-M1); this
revision applies it to every screen and fixes how a parent gets through them. No new colour, font or library; no
change of what is sent to the server.

### Shared parts

| # | Change |
|---|---|
| S1 | `ScreenFrame` gets a `footer` that stays at the bottom; the main action of a long screen goes there |
| S2 | Android back does what the back arrow does; on a tab it goes home; on a step with no arrow it stays; on home and sign-in the system decides as now |
| S3 | `ButtonRow`: two buttons side by side take equal halves, so a label cannot collapse |
| S4 | A field covered by the keyboard stays reachable (checked on the emulator) |

### Screens

| Screen | Change |
|---|---|
| sign-in | the shared colours, border and button shape |
| profile form | no preview card or section heading; shared main button in the footer; the age hint also says the years; no second "back to list" button |
| profile sharing | no introduction card or icon headings; one line keeps "Chỉ chia sẻ với giáo viên bạn chọn." |
| library | a tapped lesson opens under its own row |
| delivered lessons | sending feedback is a soft button |
| learning path | two large tiles, each one control |
| lesson picker | no introduction card; "Không dùng bài học" when one is chosen |
| topic | no introduction card; three rows with a picture; main button and "skip" in the footer |
| drawing subject | smaller header; footer |
| idea | idea and recording in one card, lesson and drawing hint as two rows; footer |
| drawing guide from a topic | the two step buttons are readable; footer |
| drawing guide from a lesson | next step is the main button, the last step goes on to the photo; "skip" is a text button |
| capture | before sending a chosen picture: a warning that names, school or address in it can identify the child (SRS §10.1) |
| understanding | confidence once; footer |
| transcript | the status line only when recognition failed; footer |
| context review | profile name inside the one card; footer |
| activity | only the chosen activity shows its details; safety notes always show; footer |
| story | confirm and rewrite in the footer |
| video | actions in the footer; step marks are icons |
| session history | no counting heading; cancel and delete side by side; "load more" soft; the unavailable card is a card |
| quota | one card; refresh is a soft button |
| notifications | the shared header and back button |

Not changed: home, family and bottom bar (revision 1), settings, account. Not reachable and left alone:
`HandoffScreen`, `VideoCandidateScreen`.

### Steps

6. Tests for the revision (source checks, the back decision), seen failing.
7. Shared parts S1 to S3 and the app-level back.
8. The screens of the drawing session (learning path to video).
9. The other screens.
10. Type check, tests, emulator pictures of every screen, removed text listed.

### Acceptance criteria

| # | Check |
|---|---|
| R1 | a picture of every reachable screen before and after |
| R2 | on topic, subject, idea, understanding, activity, story and profile form the main button is seen without scrolling |
| R3 | back: the decision for every step is tested; every screen with a back arrow registers it |
| R4 | no button label invisible or cut in the pictures |
| R5 | the SRS statements of revision 1 remain, and the §10.1 warning is added |
| R6 | type check passes and app tests show no new failure |
| R7 | removed and added text listed in the evidence |

### Risks

- Pressing back on the emulator signs the account out if the handling is wrong, so it is proven by tests and not by
  pressing it there.
- The pictures use made-up data: behaviour against the server is not exercised.
