# FEAT-120 Phase 6 progress (Tasks 28-34)

Updated 2026-12-22. "Done" means implemented, unit and page tested, tsc clean against the four known baseline errors. No row below claims a browser check: every manual check is pending Task 35.

| Task | Status | Tests (what proves it) | Gaps |
|---|---|---|---|
| 28 Tokens, one chrome stylesheet, stable hooks | Done (code) | `tokens.test.ts` (tokens, radius scale, portal restating, focus, reduced motion), `chromeHooks.test.tsx` (12 hooks, no class selectors in tests), `chromeCss.test.tsx` (computed light tokens under a dark portal) | Browser comparison at 1440/1280/1024; touch-board 40px targets |
| 29 Side panel "Thêm vào slide" | Done (code) | `AddPanel.test.tsx` (tabs, search, label table, kid words, names), `panel/__tests__/*`, page tests, `konvaFree.test.tsx` | Old `ToolRail`, popover wrappers and dialog modes removed (WP1). Browser pass pending |
| 30 Drag and drop of library items | Done (code) | `dropMath.test.ts`, `libraryDrag.test.ts`, `useLibraryDrag.test.tsx` (click vs drag, Esc, blur, touch hold and touchmove cancel), `CanvasSlideEditor.libraryDropGeometry.test.tsx` (10%, fit, 100%, 400% with pan, refusals, one undo), `Filmstrip.cardDrop.test.tsx`, page deck tests | Real touch board and zoom feel; `PHASE6_T30_DRAG.md` still a stub |
| 31 Drawing guide as draggable steps | Done (code) | `guideStepItems.test.ts`, `panel/__tests__/GuideTab.test.tsx`, geometry tests for STEP_GROUP and PICTURE-on-slot | Authenticated cat-guide and presenter comparison |
| 32 Uploads, desktop drop, clipboard | Done (code) | `useImageIntake.test.tsx`, `CanvasSlideEditor.intake.test.tsx` (17), `panel/__tests__/UploadsTab.test.tsx`, `DropOverlay.test.tsx`, `elementClipboard.test.ts`, `canvasCommands.test.ts` | Real upload throughput and success thumbnails with the owner login; `PHASE6_T32_INTAKE.md` stub |
| 33 Toolbar redesign | Done (code) | `ContextBar.test.tsx`, `CanvasSlideEditor.density.test.tsx`, `.menus.test.tsx`, `MiniBar.test.tsx`, `OverflowMenu.test.tsx`, `TopBar.test.tsx`, `useBarDensity.test.ts` | Manual 1440/1280/1024 check; no underline, spacing, flip or opacity controls exist, so none are in the bars |
| 34 Polish, a11y, cleanup | Done (code) | `shortcutCoverage.test.tsx` (every binding resolves to its id once, hook-owned ids fire exactly one handler, every other id has a consumer, popover lists the map), `chromePolish.test.tsx` (first-open hint, popover, tooltips with shortcuts and no native `title`, kid-classroom words, names, live region), `AddPanel.test.tsx` additions, `Filmstrip.test.tsx` empty state, `chromeCss.test.tsx` (focus ring, motion, portal computed colours), `TemplateGallery.test.tsx` label table, `konvaFree.test.tsx` (40 modules), `TeacherSlidesPage.polish.test.tsx` (tab order, `/`, kid words, announcement), `tokens.test.ts` (touch-action) | Tab-only pass, screen reader (NVDA or Narrator) smoke, OS reduced-motion toggle: manual, pending Task 35. `TemplateGallery.tsx` is no longer mounted by the page (its type is still imported); removal needs an owner decision |
| 35 Real-app browser check and final review | Not started | n/a | Everything under "Gaps" above |

## Work packages from the audit

| Package | Status | Notes |
|---|---|---|
| WP1 Remove old surfaces, dead code, mojibake | Done | `ToolRail`, `useReducedMotion` and the dialog modes removed; Vietnamese restored in `ImagePicker`, `StudioLayouts`, `WidgetPicker`; forbidden-label scan over every tab and the page |
| WP2 Drag-and-drop proof and touch | Done | 18 geometry tests plus hook, filmstrip and page tests; no drop-maths defect found. The earlier `touch-action: none` trade-off is replaced in WP5 |
| WP3 T32 intake and clipboard completeness | Done | Success announcement, thumbnails, stage placeholder, duplicate repeat-offset memory |
| WP4 T33 toolbar completion | Done | One density function, ContextBar fold at minimum width, shared `itemActions`, MiniBar and menu tests |
| WP5 T34 polish and accessibility | Done | Tooltips with map shortcuts on bars, mini bar, zoom row, top bar and panel tabs; `EmptyState` in panels and filmstrip, first-open slide hint; CSS reduced-motion with `!important`; portal restating gap fixed (`.ed-filmstrip-gap-add` lost its colour to the portal `color: inherit`); finger scroll kept on panel items; Shift+F10 reads the map |
| WP6 Docs | Done | This file, `status/STATUS.md`, `DECISIONS.md`, plan progress block |

## Verification (2026-12-22, `apps/web`)

- `npx vitest run src/modules/teacher src/shared`: 186 files, 1,892 tests; 1,891 passed on the combined run. One load-sensitive page test (`TeacherSlidesPage.test.tsx` unload warning; earlier run: `T05ClassesScreen.test.tsx`) failed under load and passed alone (40 of 40, and 43 of 43). The known GuideGallery unhandled error still sets exit 1.
- `npx tsc --noEmit -p tsconfig.app.json`: only the 4 baseline errors (`teacherHttp.ts`, `guideDrawingLogic.ts`, `GuideStudio.tsx`, `GuideTopics.tsx`).
- `npx vite build`: passed.
- Mutation checks, all killed: touchmove hold threshold, a duplicate key binding, a missing `paste` case in `useCanvasKeys`, `!important` removed from the reduced-motion block, the portal rule for the filmstrip gap button, `touch-action: none` back on library items, a native `title` back on `Btn`, the empty-slide hint condition, the filmstrip empty state, the gallery label table.
- Not run: `python tools/validate_repository_security.py` (run before the commit), browser checks (Task 35).
