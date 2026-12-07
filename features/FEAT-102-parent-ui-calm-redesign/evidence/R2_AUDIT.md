# Audit of every parent screen (round 2, 2026-11-29)

Pictures: `r2-before/`. Taken on the emulator with the real screen components and made-up data laid over the
running app by a temporary file. They show layout, not behaviour.

## Faults that stop or mislead a parent

| # | Where | Fault |
|---|---|---|
| F1 | drawing guide from a topic (`SketchGuideScreen`) | "Bước trước" and "Bước tiếp" collapse into two blank pills: no label can be read |
| F2 | whole app | no handling of the Android back button: it leaves the app, and leaving signs the parent out |
| F3 | topic, subject, idea, understanding, activity, story, profile form | the main button is below the fold and has to be scrolled to |
| F4 | lesson picker | a chosen lesson cannot be removed: the action exists in the app but no control calls it |
| F5 | drawing from a lesson | the main button is "skip", also while there are steps left |
| F6 | capture | no warning that text in a drawing may identify the child before it is sent (SRS §10.1) |
| F7 | library | a tapped lesson opens under the whole list, easy to miss |

## Clutter and inconsistency

| Screen | Found |
|---|---|
| sign-in | its own purple gradient and beige borders, unlike the rest |
| profile form | a preview card and a section heading that repeat the fields; own gradient button; "Quay lại danh sách" repeats the back arrow |
| profile sharing | an introduction card, then icon headings on each block |
| learning path | two cards, each with an icon heading and a button |
| topic | introduction card under the title; third picture card takes the whole width |
| idea | three large cards; "Tùy chọn" three times |
| understanding | confidence shown twice (badge and bar) |
| transcript | three headings above one field |
| activity | every choice shows every detail: two choices need three screens |
| video | text glyphs as step marks |
| session history | a heading block that counts rows; delete and cancel as large stacked red text; two main buttons |
| session history, unavailable | a card rounded into an oval |
| quota | a card inside a card; refresh drawn as the main action |
| notifications | its own header and back button |

## Not reachable, left alone

- `HandoffScreen`: no code sets the step `handoff`.
- `VideoCandidateScreen`: no screen renders it.

## Looked at, left as they are

Home, family and the bottom bar (round 1), settings, account, capture layout.
