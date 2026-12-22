# FEAT-120 status

## Phase 6 — editor rebuild, status 2026-12-22 (Tasks 28–34 implemented, Task 35 not started)

Detail per task: [PHASE6_PROGRESS.md](../evidence/PHASE6_PROGRESS.md). Audit: [PHASE6_AUDIT.md](../evidence/PHASE6_AUDIT.md).

What exists:
- One token layer (`editorTokens.css`/`.ts`) and one chrome stylesheet (`editor-chrome.css`); the three old sheets are gone. The editor stays light inside the dark portal, with every colour restated under `html[data-portal]`.
- One left panel "Thêm vào slide" with five tabs (Phần tử, Tải lên, Chữ, Bài mẫu & bố cục, Hướng dẫn vẽ). Items can be clicked, dragged (4px or 150ms hold, Esc cancels, one undo entry) or added with the keyboard. Lessons, layouts and templates drag onto the filmstrip.
- Drawing-guide steps are draggable as editable elements, picture on an image slot, and the whole set.
- Image intake: paste, desktop drop with overlay, per-file progress, retry, a placeholder frame at the drop point, and a persistent element clipboard that refuses `asset_ref` images across lessons.
- Toolbars: top bar, context bar (fixed 44px, folds at minimum width), mini bar, ⋯ and right-click menus from one action list, filmstrip "+" between slides.
- Polish: tooltips with shortcuts from `shortcutMap.ts` on bars, mini bar, zoom row, top bar and panel tabs; empty states in panels and the filmstrip and a dismissible first-open hint on an empty slide; reduced motion in CSS; polite live regions; a visible focus ring on every chrome control; panel items keep vertical finger scrolling and start a touch drag after a 150ms hold.

Known limits:
- Hiding layers does not exist (no `hidden` field in the contract); lock is session-only. Underline, letter spacing, flip and opacity controls do not exist.
- Upload limits stay at the server contract (JPEG, PNG, WebP; 20 MiB; 5 per drop). No pasted image URLs.
- `TemplateGallery.tsx` is no longer mounted by the page; only its `TemplateChoice` type is imported. Removal waits for an owner decision.
- The WIDGET and VIDEO stacking question above still stands.

Not verified (all pending Task 35): every browser check (1440/1280/1024 and 1366×768 layouts, portal dark against light, Tab-only pass, NVDA or Narrator smoke, OS reduced-motion), touch and zoom feel of drag on a real touch board, real uploads and Telex/IME in the panel search with the owner's login, authenticated cat-guide and presenter comparison, `PHASE6_T28..T33` evidence stubs. Automated results (2026-12-22): Teacher and shared Vitest 186 files, 1,892 tests, one load flake that passes alone, plus the known GuideGallery exception; app `tsc` shows only the 4 baseline errors; Vite build passed. The security validator has not been run yet.

- 2026-12-22: Tasks 28–33 implemented; evidence stubs [28](../evidence/PHASE6_T28_CHROME.md), [29](../evidence/PHASE6_T29_PANEL.md), [30](../evidence/PHASE6_T30_DRAG.md), [31](../evidence/PHASE6_T31_GUIDE.md), [32](../evidence/PHASE6_T32_INTAKE.md), [33](../evidence/PHASE6_T33_TOOLBARS.md). Browser checks pending.
- 2026-12-22: Task 34 polish and accessibility implemented (tooltips with shortcuts, empty states, reduced motion, portal restating fix, touch scrolling on panel items, kid-classroom scan, label table in the gallery).

- 2026-12-20: plan revision 1 APPROVED (Tasks 1-14, 16). Executing subagent-driven. Task 15 gated.
- 2026-12-21: Task 13 web check done in a real browser (harness, fake APIs): 4 defects fixed (abdbcf52, c4b38dc1, 5b30a272, 0647faf4); open items in evidence/WEB_CHECK.md.
- 2026-12-21: Task 13 review follow-up: transform-end node reset + no drag/resize while saving (558a86e1); selection-bar hint for widgets/video (7f498bc2). Known deviation recorded in PLAN.md 3.1 and IMPLEMENTATION_PLAN.md Global Constraints.
- Open question for the owner (stacking, both platforms): the web draws VIDEO and WIDGET elements above all other elements (HTML overlay above the Konva stage), while the phone draws every element in array order (CanvasSlide.tsx `readableElements`). So a text placed above a video in the editor is hidden under the video on the web but visible on the phone. Options: (1) accept for v1; (2) a z-ordered widget layer on the web; (3) make the phone also draw widgets and video on top, for consistency.
- 2026-12-21: Task 14 (mobile CanvasSlide, 796dad6c) done. Task 16 final suites (run on the branch at 796dad6c):
  - Backend (canvas + block slides unit and contract tests): 59 passed, 0 failed.
  - Web: `npx vitest run` covered 180 files with 1,884 passing tests and one known unhandled GuideGallery error. The historical root TypeScript invocation did not check the app sources.
  - Mobile: `npx vitest run tests` 51 files, 495 tests passed. `validate-ui-copy` valid. `tsc` 111 errors (known art-renderer baseline), none in FEAT-120 files.
  - `validate_repository_security.py`: only the untracked `compose.override.yaml` finding (known, never committed).
- Emulator check NOT done: see `evidence/MOBILE_CHECK.md` (no canvas slide reachable before Task 15; no fixture route for slides; no emulator running).
- Not verified: real device rendering and "Xoay ngang"; real Telex/IME; real backend save; web items in `evidence/WEB_CHECK.md`. The :5173 dev server shows a blank page until the owner runs `npx vite --force` in `apps/web`.
- Task 15 (parents see a teacher's presentation) is NOT done and NOT approved. Owner questions: (1) only READY revisions? (2) which parents: the class of the occurrence, or recipients of the shared lesson? (3) do teacher notes stay hidden?
- Deferred minors: `allowFontScaling=false` ignores the system font size; Modal lacks `statusBarTranslucent`; Linking.openURL has no `.catch`; Task 10 gallery focus pull-back from outside the dialog.
- 2026-12-21 final-review fixes: phone text uses line height 1x and is not clipped by its own box; web uses one `CANVAS_FULL_NOTICE`.

## Open items from the final review (not fixed, owner/next task)

- Real-Postgres canvas path never run live. Deploy gate: save a canvas image, serve it via the nested JSONB contains query, and hit an ownership error.
- `shared/slides/slideBlocks.ts` imports from `modules/teacher/canvas/canvasTypes` (inverted layering); move `canvasTypes` to `shared/slides`.
- The API guard rejects the whole presentation if one element fails; mobile filters the bad element instead.
- The server accepts SET_MEDIA on a FREE slide (stores invisible data).
- Canvas text is invisible to screen readers in preview/presenter (drawn on a `<canvas>`); mobile is fine.
- Web and mobile usually wrap by word. Web retains character wrapping for a fixed-height text box when that avoids clipping. Authenticated verification against the saved revision remains open.
- Task 14 polish, to fix together with Task 15: `Linking.openURL` without `.catch`, Modal lacks `statusBarTranslucent`, `allowFontScaling=false`, negative `stroke_width`.

## Phase 5 local continuation — 2026-12-21

- Tasks 24–25 were present in the running editor. Verified the full-screen shell and filmstrip, preset range and fit. Updated the narrower layout so its primary actions remain visible. Retained the current worktree's wheel batching and fixed view persistence between slides.
- Tasks 26–27 are implemented locally. The library has six editable lessons and supports whole-deck and per-slide insertion. Canvas text and image clipboard input, file drops, style copy/paste and the shortcut search use the existing canvas, upload and revision paths. Filmstrip clipboard validation keeps occurrence-scoped uploaded images in their source occurrence.
- Task 23 now has authenticated save, reload and presenter evidence. The sample `Vẽ con mèo` is draft revision 11 in the seeded occurrence, slides 18–24, with a guide photo on slide 20. A separate private lesson draft `Vẽ chú cá nhỏ — kiểm thử slide FEAT-120` was used to verify the Giáo án preview.
- The final live run exposed an autosave edge case: undoing back to the saved state left a draft written by the same tab. The draft cleanup now compares the stored value before removing it, and a page regression test covers the undo path.
- The earlier Vite production build passed. The independent audit immediately before this follow-up found 1,699 passing tests and one failing lesson-deck rail test. It also found the remaining Task 25 workspace interactions, gaps in Task 26–27 coverage, stage-scoped paste and drop, a remount on reload, and a stale-save local-draft loss.
- Reproduction, observed outcomes and remaining live coverage are in [the Phase 5 browser record](../evidence/PHASE5_LIVE_CHECK.md).

## Unified studio and photo markings — 2026-12-21

- Existing presentations always open in the full-screen studio. The side inspector handles notes, media, drawing-guide insertion, SVG AI and revision actions while the bottom filmstrip stays available.
- PHOTO markings use source-image dimensions and the same centered contain geometry as the displayed photo. Existing slide revisions and guide assets remain intact.
- Verified the fish deck and the seeded READY cat deck on localhost. 545 slide tests and the Vite build passed. See [the runtime check](../evidence/UNIFIED_STUDIO_CHECK.md).

## Phase 5 audit follow-up — 2026-12-21

- Restored the lesson-deck rail entry and closed the audited Task 25 workspace interactions. The canvas editor shell accepts paste and drop across its workspace and controls. Added regression coverage for input and composition guards, Escape order, image upload and undo, and clipboard and library limits.
- Reload preserves the open editor and selected slide. A stale save keeps a local snapshot and offers recovery with a version warning. Image batches finish on their original slide across slide switches and enter history once.
- The six ready lessons now have distinct slide layouts, editable illustrations and per-slide teacher notes. The observation slides include an editable photo slot.
- Checked the prior cat lesson reconstructed from the original builder, Phase 4 templates with the recorded topic, and the updated lessons offline. Saved-deck verification in the authenticated workspace remains open. [Phase 5 live check](../evidence/PHASE5_LIVE_CHECK.md)
- Final Teacher/shared Vitest run had 1,713 passing tests and zero failing assertions in 154 files. The baseline unhandled GuideGallery exception still sets exit 1. The app TypeScript command found the same four shared-code errors as the audit and zero slide diagnostics.
