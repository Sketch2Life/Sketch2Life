# FEAT-120 live web check — Phase 5

2026-12-21, localhost Vite and the already-running Docker backend. Worktree `feature/feat113-on-deploy`, baseline `40fd898f` plus local FEAT-120 changes. The owner authorized authenticated local testing in chat. No sign-in details were recorded.

| Check | Observed result |
| --- | --- |
| Teacher entry | Signed in through the Teacher portal. Created the separate private lesson `Vẽ chú cá nhỏ — kiểm thử slide FEAT-120` and opened its generated four-slide preview from Giáo án. This preview is separate from the occurrence-based editor. |
| Phase 4 form | In the seeded occurrence, appended 8 slides with the topic `Chú cá nhỏ`. One undo returned the draft from 25 to the original 17 slides. |
| Library | Searched without accents for `con ca`, opened `Vẽ con cá`, selected steps 1 and 2 and inserted only those slides. Confirmed insertion and filmstrip counts. |
| Slide clipboard | Copied the first inserted slide using its filmstrip menu, pasted after it and observed the new slide in the requested position. Filmstrip Ctrl+C/V also passed in the page integration test. |
| Canvas input | R inserted a rectangle. Pasting Vietnamese text made an editable text box. Enter opened the overlay with the complete string. `?` opened the shortcut search. Pasting a generated test PNG used the actual upload API and selected the image on the slide, then the edit was undone. |
| Zoom and layout | Checked the 10% and 400% options and selected 400%. Ctrl+0 reset to fit. At 1024×640 the canvas workspace and 120 px bottom filmstrip fit the viewport. At 320×640 the top-bar close, save and present buttons had bounds inside the viewport after the responsive changes. |
| Save, reload and present | Appended all 7 slides of `Vẽ con mèo` to `seed118-occ`, added the existing guide's head illustration to step 1 and dragged it into the illustration area. Ctrl+S saved revision 11 (24 slides). Reload reopened the same draft. Draft presentation started at slide 18 and advanced to slide 20. The saved deck remains a draft. |

The browser run captured the selected slide and full workspace in the session. Real OS Telex composition, sustained 60-element drag frame timing, live copy/paste between two distinct occurrences, and fetching a saved uploaded PNG after reload remain unverified. The page integration test covers both a successful clipboard paste into a second occurrence and the expected refusal for an occurrence-scoped upload. The latter can still be pasted into its original occurrence after a remount.

The 320 px check covered control visibility. Tablet touch editing and mobile viewing remain outside this browser run. Project-wide findings are recorded in [status](../status/STATUS.md).

## Follow-up after the independent audit

Before this pass the audit reproduced 1,699 passes and one failing lesson-deck rail test. The workspace missed focus and deselection, mouse-button filtering, the middle-pan cursor, scroll-safe text focus and hiding the mini bar for offscreen selections. Paste and drop were limited to the stage area. The reload remounted the studio and could remove the local draft after a stale save.

Focused regressions now cover each workspace behavior, clipboard and drag/drop across the canvas editor shell, the five-file and 60-element limits, input guards and Escape order. Page tests cover whole-slide clipboard remounts, the library insertion limits, a single image paste with one undo, and completion on the original slide after switching slides. Reload tests assert the studio DOM, panel, focus and selection stay in place. A stale save stores the current slide draft immediately and offers explicit recovery against the newer revision.

All six seven-slide lessons have editable illustrations, a photo slot on the observation slide, two Vietnamese sentences per drawing step, a colouring page, review questions and separate teacher notes. A page test selects a single library slide and verifies the matching note is included in the saved operation. The photo slots use the teacher's existing image sources.

## Text wrapping

The prior cat lesson's seven slides were reconstructed from their pre-follow-up text and box geometry. The Phase 4 generators were also run with the recorded `Chú cá nhỏ` topic. Offline Konva measurement used the bundled fonts through Pillow. No last-line clipping was found in 21 reconstructed cat text boxes, 110 Phase 4 text boxes, or 96 boxes from the six updated lessons. A separate 240 px wide box needed 250 px with word wrapping and 200 px with character wrapping. The renderer now retains character wrapping when that makes the full text fit in its saved height, with a regression for both outcomes.

The local API and Vite ports were unreachable during this follow-up. Direct verification of the saved revision and the wrap fallback in the signed-in workspace remains open. The earlier browser observations above still describe the original run.

## Final automated verification

| Command | Result |
| --- | --- |
| `npx vitest run src/modules/teacher src/shared` | 154 files passed, 1,713 tests passed, zero failed tests. Exit 1 from the baseline unhandled `GuideGallery.tsx:148` exception in `sampleRunRoute.test.tsx` (reading `filter` of undefined). |
| `npx tsc --noEmit -p tsconfig.app.json` | Exit 2. `teacherHttp.ts:48` TS1117, `guideDrawingLogic.ts:10` TS6133, `GuideStudio.tsx:8` TS6133, `GuideTopics.tsx:71` TS2538. No slide diagnostics. |
| `python tools/validate_repository_security.py` | Existing local `compose.override.yaml` absolute Windows machine path. |
