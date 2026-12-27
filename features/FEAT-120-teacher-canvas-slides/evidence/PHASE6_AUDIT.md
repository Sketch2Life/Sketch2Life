# FEAT-120 Phase 6 audit (Tasks 28-34) - 2026-12-22

Read-only audit of the uncommitted work on `feature/feat113-on-deploy` against `plan/IMPLEMENTATION_PLAN_PHASE6.md`. Method: `git status`, then reading the code and tests on disk. Nothing was executed. The pass/fail numbers in `PHASE6_PROGRESS.md` were not re-run.

Verdicts:
- DONE: code is present and a test would fail if it were removed.
- PARTIAL: code is present but its test is missing or weak, or part of the behaviour is missing.
- MISSING: absent.

All paths are relative to `apps/web/src/modules/teacher/` unless noted.

Global findings, which apply to every task:
- Nothing is committed. The plan requires one commit per task. All of Tasks 28-34 sit in the working tree.
- `status/STATUS.md` has no Phase 6 entry and `DECISIONS.md` has no D1-D9 rulings.
- `evidence/PHASE6_T28..T33` are 450-720 byte stubs that say "browser check pending". There is no `PHASE6_T34_*` file.
- Mojibake (lost Vietnamese diacritics, shown as `?`):
  - `canvas/ImagePicker.tsx:171` renders the heading `?nh h??ng d?n v?`.
  - `canvas/StudioLayouts.tsx:32` uses the search keyword `"Slide ch? c? ?i?n"`, which can never match.
  - `canvas/WidgetPicker.tsx:70` builds the label `${type} ? ${slideTitle}`.
- Dead in production (the page always passes `panelAddRef`, so `ToolRail` never renders):
  - `canvas/ToolRail.tsx` (popover pickers, "Thư viện" and "Bài có sẵn" labels).
  - Props `onOpenDecks` and `onOpenLibrary` in `CanvasSlideEditor.tsx:132-133`, plus `imageButtonRef` and the `!panelAddRef` branch at `:704`.
  - The non-embedded dialog mode of `canvas/LessonLibrary.tsx:88-136` ("Thư viện bài mẫu").
  - `ImagePicker`'s non-inline tab mode and `WidgetPicker`'s `onPick` mode (used only by `ToolRail` and `ImageBar`).
  - `canvas/useReducedMotion.ts` (zero importers).
  - Dead CSS in `canvas/editor-chrome.css`: `.ed-studio-library*`, `.ed-studio-guide`, `.ed-studio-import-steps`, `.ed-shell-library-toggle`, `.ed-shell-sep`, `.ed-tool-preset--*`.
  - `.sce-addbar` rules (`:692-709`) target the block editor's class.
- `useBarDensity` and the bars' `barDensity` are two separate systems with different breakpoints (1280/1024 vs 660).

---

## Task 28: tokens, one chrome stylesheet, test hooks - DONE 5 / PARTIAL 5 / MISSING 2

| # | Item | Verdict | Evidence |
|---|---|---|---|
| 1 | `editorTokens.css` with all colour, radius, shadow, spacing, type, size and motion tokens, restated under `html[data-portal] .ed-root` | DONE | `canvas/editorTokens.css`; `__tests__/tokens.test.ts:10-23` |
| 2 | `EDITOR_SELECTION_COLOR` exported from `editorTokens.ts` and used by `CanvasEditor` | DONE | `canvas/editorTokens.ts:1`; `CanvasEditor.tsx:521-522` |
| 3 | `data-testid` contract (12 ids) | PARTIAL | All exist in code. `chromeHooks.test.tsx:12-31` asserts only 9 ids. `leftpanel`, `leftpanel-tab-*` and `inspector` are covered indirectly by page tests. |
| 4 | Lint test that fails on class-name selectors in tests | PARTIAL | `chromeHooks.test.tsx:34-44` scans only lines containing `querySelector`, `.closest` or `toHaveClass`, and only under `src/modules/teacher`. It misses `[class*=…]`, `shared/` tests, and multi-line selectors. The repo-wide grep of test files for `esh/sce/cvs/fst/studio-` is clean. |
| 5 | Token tests: scales, no raw hex, focus ring, reduced motion | PARTIAL | Hex, radius and reduced-motion checks are real (`tokens.test.ts:20-30`). The `:focus-visible` test only checks that one rule exists, not that every interactive selector has one. |
| 6 | The 11 test files migrated off class names | DONE | The grep is clean. Tests use `getByTestId` and `getByRole`. |
| 7 | Old sheets (`canvas-editor.css`, `editor-shell.css`, `lesson-library.css`) deleted and folded into `editor-chrome.css`; classes renamed to `ed-*`; `TemplateGallery` inline styles moved to classes | DONE | The old sheets are gone. The only `.css` imports are `editor-chrome.css` and `slide-canvas-editor.css` (the block editor, a different component). `TemplateGallery.tsx` has no `style=`. |
| 8 | "One file, no override ordering dependency, no `!important` except portal restating" | PARTIAL | There is no `!important`. The file is 1064 lines and was appended to rather than merged. `.ed-canvas-ctx` is defined at `:73` (height 48) and again at `:1019` (height 44). `.ed-shell-top` is 56px (`:408`) where the plan says 48. 113 `html[data-portal]` rule lines remain instead of token restating only. The dead rules listed above are still there. `CanvasStage.tsx:43` has inline hex colours. |
| 9 | Portal test: computed colour tokens resolve to light values inside the portal wrapper (Review Focus 6) | MISSING | The tests only grep the CSS text. |
| 10 | Browser check, `evidence/PHASE6_T28_CHROME.md` | MISSING | The file is a stub saying the comparison is pending. |
| 11 | Reduced motion removes transitions | DONE | `editor-chrome.css:1059-1064`; static regex in `tokens.test.ts:28`. |
| 12 | Vite build passes | PARTIAL | Reported by Codex, not re-run here. `slide-canvas-editor.css` is still a second sheet used by `SlideCanvasEditor`, which is fine. |

(The missing commit is counted in the global findings, not here.)

## Task 29: unified "Thêm vào slide" panel - DONE 10 / PARTIAL 5 / MISSING 3

| # | Item | Verdict | Evidence |
|---|---|---|---|
| 1 | Tablist with 5 tabs, roving tabindex, arrow/Home/End keys | DONE | `AddPanel.tsx:41-51,61-72`; `AddPanel.test.tsx:24-36` |
| 2 | Tab persisted in `sessionStorage` `sketch2life.editor.panelTab`; 320px open, 64px collapsed | DONE | `AddPanel.tsx:37-40`; `panelItems.ts:31-39`; `editor-chrome.css:920-924`; test `:24` |
| 3 | Interfaces `PanelTabId`, `LibraryItem`, `LibraryItemKind`, `LibraryBuild`, `StagePoint`, `usePanelSearch` (NFD, đ→d) | DONE | `panel/panelItems.ts`; `panel/usePanelSearch.ts`. Gap: `usePanelSearch` has no unit test; it is exercised only through `AddPanel.test.tsx:38`. `AddPanel` declares `referencePhotoId` but never uses it. |
| 4 | `ElementsTab`: 6 shapes, search "tròn"/"tron", click adds once, focus returns | DONE | `panel/ElementsTab.tsx:10-35`; `AddPanel.test.tsx:38-50` |
| 5 | `ElementsTab`: "Học liệu" widgets and video link | PARTIAL | `ElementsTab.tsx:36-55`. No test. The widget label is mojibake (`WidgetPicker.tsx:70`). |
| 6 | `TextTab`: 3 presets and a plain text box | DONE | `panel/TextTab.tsx`; `AddPanel.test.tsx:52-58` |
| 7 | `UploadsTab`: picker with required alt text, plus guide pictures grid | PARTIAL | `panel/UploadsTab.tsx` wraps `ImagePicker inline`. The guide-pictures heading is mojibake (`ImagePicker.tsx:171`). No `UploadsTab` test. |
| 8 | `LessonsTab`: lessons, layouts and templates inline (no modal); "Dùng bài này" is one undo step | PARTIAL | `panel/LessonsTab.tsx` embeds `LessonLibrary` and `StudioLayouts`. "Mẫu slide" is the `StudioLayouts` grid, but its classic-slide search keyword is broken (`StudioLayouts.tsx:32`). The topic-deck card opens `DeckDialog` (allowed by the plan). No `LessonsTab` test. |
| 9 | Panel inert while disabled | DONE | `AddPanel.tsx:83` (`inert`, `fieldset disabled`); `AddPanel.test.tsx:60-64` (click only) |
| 10 | Panel modules do not import konva | DONE | `AddPanel.test.tsx:7` (throwing mock) |
| 11 | Page: `studio-library` aside, `guide` ToolTab and inspector guide form removed | DONE | `pages/TeacherSlidesPage.tsx`: `TOOL_TABS` is `content/media/svg`; no `studio-library`; `canvas.test.tsx:804-813` asserts `editor-inspector` and `editor-rail-picker` are null. |
| 12 | Rail popover (`.sce-panel` pickers) removed; `ToolRail` becomes a thin tab rail | MISSING | `ToolRail.tsx:55-150` is unchanged popover code. It renders only when `!panelAddRef` (`CanvasSlideEditor.tsx:704`), so it is dead in the page. `ToolRail.test.tsx` still tests the old popovers. |
| 13 | Forbidden visible labels ("Kho slide", "Bài có sẵn", "Hướng dẫn SVG", "Thư viện") and the DOM-grep test | PARTIAL | No test exists. The labels remain in code: `ToolRail.tsx:87-93`, `LessonLibrary.tsx:90`, `TemplateGallery.tsx:68-69`. In the page's default state only the label "Thư viện hướng dẫn vẽ" (`GuideGallery`) is unrelated. |
| 14 | Page: a FREE slide opens on the Phần tử tab; Esc order unchanged | DONE | `canvas.test.tsx:339,632,890` |
| 15 | `DeckDialog` kept only for topic+theme, entered from a card | DONE | `TeacherSlidesPage.tsx:1550`; `ed-deck-card` |
| 16 | Per-tab test files (`ElementsTab`, `UploadsTab`, `TextTab`, `LessonsTab`, `usePanelSearch`) | MISSING | Only `AddPanel.test.tsx` exists. |
| 17 | Manual check at 1024×640 and 1440×900, evidence | MISSING | `PHASE6_T29_PANEL.md` is a stub. |
| 18 | `"Hướng dẫn SVG AI"` / "Tạo hình bằng AI" only inside the ⋯ menu | PARTIAL | The inspector's `svg` tab is unchanged and reached through ⋯ Thêm. No test. |

## Task 30: drag-and-drop engine - DONE 7 / PARTIAL 11 / MISSING 2

| # | Item | Verdict | Evidence |
|---|---|---|---|
| 1 | `pointerToStage` (zoom, pan, null outside) | DONE | `dropMath.ts:9-13`; `dropMath.test.ts:9-17` (0.1/1/4× with pan). Both the drop and the file drop use it (`CanvasSlideEditor.tsx:498`), but the plan's regression test is absent. |
| 2 | `placeOnDrop`: centre, clamp, snap threshold `5/zoom` | DONE | `dropMath.ts:33-48`; `dropMath.test.ts:27-32` (4px snaps, 6px does not, at 0.1 and 4×) |
| 3 | `defaultDropSize` caps images at 50% and never upscales | DONE | `dropMath.ts:20-31`; `dropMath.test.ts:34-39` |
| 4 | `findImageSlot` | DONE | `canvasTemplates.ts:45-52`; `dropMath.test.ts:19-25` |
| 5 | Session store: `beginLibraryDrag`, `endLibraryDrag`, `getDragSession`, `subscribeDrag`, `LIBRARY_DRAG_MIME` | DONE | `libraryDrag.ts:6-51`; `libraryDrag.test.ts:10`. `DragSession` has extra fields (`point`, `elements`, `phase`, `zoom`). |
| 6 | `canvasModel` `new*` take `at?` and centre on it | DONE | `canvasModel.ts` diff. No other caller passed `at` as a top-left, so there is no regression. |
| 7 | Engine modules do not import konva | DONE | `dropMath.test.ts:7`, `libraryDrag.test.ts:7`. `useLibraryDrag`, `useStageDropTarget` and `DragGhost` are covered only transitively via `AddPanel.test.tsx`. |
| 8 | `useLibraryDrag`: ≥4px starts a drag, a click otherwise; Esc and `pointercancel` cancel; 150ms for touch | PARTIAL | Code at `useLibraryDrag.ts:13-66` is correct. The only test is `CanvasSlideEditor.libraryDrop.test.tsx:12-37` (drag, Esc, release outside). Not tested: the 3px click, `pointercancel`, touch 150ms, no ghost on click. |
| 9 | `useStageDropTarget`: 60-element refusal, block-slide refusal, outside-stage no-op, hint | PARTIAL | Code at `useStageDropTarget.ts:35-57` is correct. No test for the 60 refusal, the block refusal or the locked-element drop. |
| 10 | Drop lands under the pointer (±1px) at 400% with pan | PARTIAL | The maths is tested. `libraryDrop.test.tsx` does not assert coordinates and does not use zoom or pan. |
| 11 | One non-merged history entry per drop; undo and redo | PARTIAL | `CanvasSlideEditor.tsx:454` makes a single `setCanvas`. The test asserts one `onChange` with an undefined merge key. There is no undo/redo test. |
| 12 | Image-slot fill: highlight, contain-fit, one entry, D5 removes the placeholder | PARTIAL | `CanvasSlideEditor.tsx:432-439` and `useStageDropTarget.ts:42,49`. No test. The dashed-frame highlight (`data-slot`) is untested. |
| 13 | `DragGhost` at on-slide size and zoom; portal; `aria-hidden` | PARTIAL | `DragGhost.tsx`. No test. The ghost uses `zoom` 1 until the pointer first enters the stage. |
| 14 | Snap guides and drop rect during drag | PARTIAL | The React-free SVG layer at `CanvasSlideEditor.tsx:458-482,754-758`; CSS `:973-976`. This replaces the plan's `CanvasEditor dropHint` prop (a deviation, acceptable). No test. |
| 15 | Click fallback: viewport centre, +24px stack when occupied | PARTIAL | `CanvasSlideEditor.tsx:414-447`. No test. |
| 16 | Keyboard Enter/Space adds, announces "Đã thêm …", focus returns | PARTIAL | `useLibraryDrag.ts:60-67`; `AddPanel.tsx:52-55`. The test asserts focus only (`AddPanel.test.tsx:49`), not the live-region text. A pointer drop does not announce success. |
| 17 | Filmstrip: a slide card dropped between tiles inserts there in one undo | PARTIAL | `Filmstrip.tsx:234-263`; `TeacherSlidesPage.tsx:1185-1196,1555` (`dropSlideCard`). Lesson, layout and template cards use `slideCardDragProps` (HTML5 drag). No test. |
| 18 | Disabled or saving makes the engine inert | PARTIAL | `useLibraryDrag.ts:14`; `useStageDropTarget.ts:34`. No test. |
| 19 | Touch: `touch-action: none` on the drag handle so a long press drags and the panel still scrolls | MISSING | There is no `touch-action` on `.ed-library-item` (only on `.ed-canvas-panlayer`). Touch drags will likely be cancelled by browser scrolling. |
| 20 | Manual check and `PHASE6_T30_DRAG.md` | MISSING | The file is a stub that says zoom, pan, touch, slot undo and filmstrip are unchecked. |

Missing files from the plan: `useLibraryDrag.test.tsx`, a real `CanvasSlideEditor.libraryDrop` suite, and the filmstrip slide-card drop test.

## Task 31: drawing guide as draggable steps - DONE 10 / PARTIAL 2 / MISSING 1

| # | Item | Verdict | Evidence |
|---|---|---|---|
| 1 | `ringsToShapes` uses centred contain geometry with source aspect | DONE | `guideStepItems.ts:13-29`; `guideStepItems.test.ts:11-16` (4:3 and 3:4, two box sizes). There is no "after a resize" case. |
| 2 | `buildGuideStepItems` returns `PICTURE`, `RINGS`, `TEXT`, `STEP_GROUP`; fewer parts without rings; nothing for an empty step | DONE | `guideStepItems.ts:40-66`; `guideStepItems.test.ts:18-29` |
| 3 | `STEP_GROUP` has fresh ids on each build, `isCanvasElement` passes, images use `photo_id` | DONE | Same test: 6 unique ids over two builds. |
| 4 | Whole set "Cả bộ N bước" in a grid; refused above 60 elements with `CANVAS_FULL_NOTICE`; count shown | DONE | `guideStepItems.ts:68-103`; `guideStepItems.test.ts:31-38`. A refusal at drop time flows through `addAtPoint`, which shows the notice (`CanvasSlideEditor.tsx:428`). |
| 5 | `GuideTab`: subject select, step grid with `usePhotoUrls` thumbnails, diacritic-insensitive search | DONE | `panel/GuideTab.tsx`; `GuideTab.test.tsx:18-30` |
| 6 | Whole-guide import ("Thêm cả hướng dẫn vào bài") calls `addGuideSlides`; stale banner kept | DONE | `GuideTab.tsx:93-102`; page tests `TeacherSlidesPage.test.tsx:195,217` |
| 7 | Error and empty states with retry | DONE | `GuideTab.tsx:55,66-71`; `GuideTab.test.tsx:32-38` |
| 8 | Age select kept for the whole-guide import | DONE | `GuideTab.tsx:93-98` |
| 9 | PHOTO mark alignment preserved in the shared block view | DONE | `shared/slides/SlideBlocksView.tsx` uses source dimensions with `xMidYMid meet`; test in `shared/slides/__tests__/slideBlocks.test.tsx`. |
| 10 | Dropping the same step twice produces no duplicate ids | DONE | `guideStepItems.test.ts:18-29` |
| 11 | `STEP_GROUP` drop is centred and is one history entry | PARTIAL | `positionGroup` (`:31-38`) is correct. There is no drop-level test. |
| 12 | `PICTURE` dropped on an image slot fills it | PARTIAL | The path is shared with Task 30 row 12, which is untested. |
| 13 | Authenticated check against the cat guide and presenter; `PHASE6_T31_GUIDE.md` | MISSING | The file is a stub saying the comparison is pending. |

## Task 32: uploads, desktop drop and clipboard - DONE 15 / PARTIAL 9 / MISSING 2

| # | Item | Verdict | Evidence |
|---|---|---|---|
| 1 | `useImageIntake`: independent per-file validation and upload; named per-file errors; one failure never cancels the rest | DONE | `useImageIntake.ts:111-144,52-109`; `useImageIntake.test.tsx:13-33` (7 files: 4 succeed, 3 named errors, one batch) |
| 2 | One `onImportImages` call per batch (one history entry) | DONE | Same test; `canvas.test.tsx:772-784` asserts one undo reverts the whole paste. |
| 3 | Per-file progress shown independently | PARTIAL | `useImageIntake.ts:68-70`. The test does not compare two items at different progress values. |
| 4 | `retry` reuses the idempotency key and retries only the failed file | PARTIAL | `useImageIntake.ts:95,146-151`. No test. |
| 5 | Cap by free slots with a notice for the remainder | PARTIAL | `useImageIntake.ts:127`. No "58 + 5 adds 2" test. |
| 6 | Cascade +24px, ≤60% of the stage, never upscaled | PARTIAL | `useImageIntake.ts:72-91`. No assertion. |
| 7 | Desktop drop at 400% with pan lands under the pointer | PARTIAL | `CanvasSlideEditor.tsx:496-499,517-522`. No test. |
| 8 | Paste of an image: renamed `anh-da-dan.<ext>`, alt "Ảnh đã dán", placed at the last pointer position or the centre | DONE | `useImageIntake.ts:121,134`; `canvas.test.tsx:772-784` |
| 9 | Slide switched mid-upload lands on the original slide once | DONE | `canvas.test.tsx:786-802` |
| 10 | `MAX_DROPPED_IMAGES = 5` kept; unsupported files refused | DONE | `CanvasSlideEditor.test.tsx` ("drops five of six files", "refuses unsupported dropped files") |
| 11 | `DropOverlay`: shown on `dragenter` with Files only, hides on leave/drop/Esc, "Thả ảnh vào đây" | DONE | `DropOverlay.tsx`; `CanvasSlideEditor.tsx:523-564`; `DropOverlay.test.tsx` |
| 12 | `UploadProgress` rows with progress, thumbnail on success and "Thử lại" | PARTIAL | `UploadProgress.tsx` shows a progress bar, then "Đã thêm" text, with a retry button. It has no thumbnail and no stage placeholder frame. No test. |
| 13 | `elementClipboard`: round-trip, `localStorage`, ≤256 KiB, corrupt / newer / oversize / `FOREIGN_ASSET` | DONE | `elementClipboard.ts`; `elementClipboard.test.ts:10-31`. Cross-lesson `photo_id` images paste; `asset_ref` is refused. |
| 14 | Paste refusal message shown; whole paste refused (D7) | PARTIAL | `canvasCommands.ts:96-101` shows `ELEMENT_CLIPBOARD_MESSAGES`. No test at command or page level. |
| 15 | Paste respects 60 | DONE | `canvasCommands.test.ts:20` |
| 16 | Offsets: same slide +20 then +40, other slide same coordinates | DONE | `canvasEditorMemory.test.ts:10-60`. The test title still says "16 further" while the code and assertions use 20. |
| 17 | Ctrl+D +20 with repeat-offset memory | PARTIAL | `canvasCommands.ts:135` uses a fixed `DUPLICATE_OFFSET` of 20 with no repeat memory. |
| 18 | "Dán tại vị trí con trỏ" | PARTIAL | `canvasCommands.ts:94-107`; `CanvasSlideEditor.tsx:586`; Konva menu `CanvasEditor.tsx:416`. No test. |
| 19 | Block slide shows `PASTE_NEEDS_FREE_NOTICE` | DONE | `canvas.test.tsx:466-496` |
| 20 | Shortcuts ignored in inputs and during IME composition | DONE | `CanvasSlideEditor.test.tsx` ("leaves paste to the title field and ignores paste during composition") |
| 21 | Intake and clipboard modules do not import konva | DONE | `useImageIntake.test.tsx:7`, `elementClipboard.test.ts:5` |
| 22 | Persistence across reload | DONE | `localStorage` in `elementClipboard.ts:34-37`. The test covers the round-trip, not a remount. |
| 23 | Plain-text paste truncates at 600 characters with a notice | DONE | `CanvasSlideEditor.tsx:572-573`; test "creates one text element from native paste…" |
| 24 | Image paste on a full slide is refused without uploading | DONE | `CanvasSlideEditor.test.tsx` ("refuses image paste and drop on a full slide…") |
| 25 | Real upload manual check; `PHASE6_T32_INTAKE.md` | MISSING | The file is a stub. |
| 26 | `CanvasSlideEditor.intake.test.tsx` and an `UploadsTab` rows test | MISSING | The files do not exist. |

## Task 33: toolbar system - DONE 7 / PARTIAL 7 / MISSING 3

| # | Item | Verdict | Evidence |
|---|---|---|---|
| a | `TopBar` split from the shell; primary actions plus ⋯ Thêm | DONE | `TopBar.tsx`; `TopBar.test.tsx:6-19`. The bar is 56px where the plan says 48px. |
| b | At 1024×640 Lưu, Trình chiếu, Hoàn tác and Làm lại stay visible | PARTIAL | A wrap rule at `editor-chrome.css:436`. The test does not set a viewport. |
| c | `ContextBar` frame; bars re-homed to `bars/{Text,Image,Shape,Widget,Multi,Background}Bar` with the same props | DONE | `ContextBar.tsx`; `bars/*`; `SelectionBar.test.tsx:254+` still passes unchanged. |
| d | `ContextBar` height constant across selection types | PARTIAL | `editor-chrome.css:1019` fixes it at 44px. No test. |
| e | Background bar with "Áp màu cho mọi slide" | DONE | `bars/BackgroundBar.tsx`; `canvas.test.tsx:560-611` |
| f | `PositionPanel`: Sắp xếp and Lớp tabs, layers top-first, lock toggle, reorder; wired | DONE | `PositionPanel.tsx`; `PositionPanel.test.tsx:7`; wired at `CanvasSlideEditor.tsx:708-712`. |
| g | ⋯ item menu (`OverflowMenu`) with Sao chép … Căn giữa trang, keyboard reachable, Esc closes first | PARTIAL | `OverflowMenu.tsx`; `CanvasSlideEditor.tsx:582-592`. Only its use in the `TopBar` is tested. The Konva context menu (`CanvasEditor.tsx:410-425`) duplicates the same action list. |
| h | Right-click selects first then opens the menu; Shift+F10 opens it | DONE | `CanvasEditor.tsx:386-395,461` (pre-existing, kept). |
| i | `MiniBar` flips below near the top edge and stays clamped at 10% and 400% | PARTIAL | `CanvasSlideEditor.tsx:650-670`. Only "hides when offscreen" is tested (`CanvasSlideEditor.zoom.test.tsx`). |
| j | `MiniBar` duplicate, lock and delete each make one history entry | PARTIAL | `SelectionBar.test.tsx:305` checks the buttons exist. It does not check history. |
| k | `useBarDensity(width)` full/compact/min at 1280/1024 | PARTIAL | `useBarDensity.ts` and its test exist. `ContextBar` only writes `data-density`, and no CSS reads it. The bars use `barDensity` (`bars/barParts.tsx:21`), a separate system with a 660 breakpoint. |
| l | `min` density: only the MiniBar plus ⋯ below 1024 | MISSING | No behaviour. |
| m | Filmstrip: "+" between tiles on hover | MISSING | Only the trailing "+" tile exists (`Filmstrip.tsx:342`). |
| n | Filmstrip 112px tiles, "…" menu, insertion marker `data-drop` | DONE | `Filmstrip.tsx:31,286,354-361`; `Filmstrip.test.tsx:120-170` |
| o | Slide name moved to the top bar, same merge key | DONE | `TeacherSlidesPage.tsx:1512-1517`; `canvas.test.tsx:178` |
| p | Footer split: notice to a toast area, zoom stays | PARTIAL | `CanvasSlideEditor.tsx:819-893` still holds the notice, shortcuts and zoom in `.ed-canvas-foot`. |
| q | Manual check at 1440/1280/1024, keyboard-only, touch; `PHASE6_T33_TOOLBARS.md` | MISSING | The file is a stub. |

Missing test files named by the plan: `ContextBar.test.tsx`, `MiniBar.test.tsx`.

## Task 34: polish and accessibility - DONE 3 / PARTIAL 6 / MISSING 5 (started, not complete)

| # | Item | Verdict | Evidence |
|---|---|---|---|
| a | `shortcutMap.ts` as the single map (`SHORTCUTS`, `shortcutLabel`, `shortcutId`); `useCanvasKeys`, the shortcuts popover and tooltips read it | DONE | `shortcutMap.ts`; `useCanvasKeys.ts:46`; `CanvasSlideEditor.tsx:844`; `shortcutMap.test.ts:4` |
| b | Test: every shortcut is handled by `useCanvasKeys` exactly once and listed in the popover | MISSING | The existing test checks only unique ids and a few mappings. `contextMenu` is not handled by `useCanvasKeys`. |
| c | `/` focuses the panel search | PARTIAL | `TeacherSlidesPage.tsx:910-913`. No test. |
| d | `Tooltip` (name and shortcut, 500ms, focus-visible, Esc, `role="tooltip"`) | DONE | `Tooltip.tsx`; `Tooltip.test.tsx` |
| e | Tooltips applied across the panel and bars | PARTIAL | Used only on the `AddPanel` tabs and the `TopBar` undo/redo. The bars and `MiniBar` still use `title=`. |
| f | `EmptyState` component and empty states (search, uploads, guide); first-open slide hint | PARTIAL | Component, `EmptyState.test.tsx`; used in `ElementsTab`, `TextTab`, `UploadsTab`, `GuideTab`. The first-open slide hint ("Kéo hình từ bên trái vào đây…", dismissible) does not exist. There is no test that the empty states render. |
| g | `useReducedMotion` hook, shimmer, and a matchMedia test | PARTIAL | The hook is unused. There is no shimmer. Reduced motion is only the static CSS rule (`editor-chrome.css:1059`). No matchMedia test. |
| h | Forbidden-words scan (`Pro|Premium|Nâng cấp|Chia sẻ|Bình luận|AI tạo ảnh`) over panel and bars | MISSING | No test. |
| i | Live region announces add, drop, paste and refusal | PARTIAL | `AddPanel.tsx:91` announces click-adds only. `editor-notice` has `role="status"` for refusals. No test, and a pointer drop does not announce success. |
| j | Tab-order test: top bar → panel → stage → context bar → filmstrip | MISSING | |
| k | Final class-name lint | DONE | `chromeHooks.test.tsx:34` (see Task 28 row 4 for its limits). |
| l | Delete dead code after `rg` proves zero references | MISSING | See the global findings. |
| m | konva-free import tests for every new non-stage module | PARTIAL | Covered: `dropMath`, `libraryDrag`, `useImageIntake`, `elementClipboard`, `guideStepItems` and `AddPanel` (transitively). Not covered: `TopBar`, `ContextBar`, `PositionPanel`, `OverflowMenu`, `Tooltip`, `useStageDropTarget`. |
| n | Docs: `STATUS.md`, `DECISIONS.md` (D1-D9), `PHASE6_T34_*.md` | MISSING | `STATUS.md` has no Phase 6 entry and `DECISIONS.md` has no D-rulings. |

---

## Review Focus coverage

| Focus | State |
|---|---|
| 1. Drag at 10/100/400% with pan, slot, refusals, Esc, one undo | Maths is tested; the editor-level behaviour is largely untested (Task 30 rows 9-12, 17-18). |
| 2. Click vs drag; touch; keyboard | Code present, one drag test; touch missing (Task 30 row 19). |
| 3. Guide step PHOTO alignment | Done; the drop is untested. |
| 4. Upload: mixed batch, slide switch mid-upload, abort | Mixed batch and slide switch tested; the abort case and a real-upload check are not. |
| 5. Clipboard across lessons | Module tested; the page-level refusal message is untested. |
| 6. Chrome migration: portal tokens resolve, no layout shift, reduced motion, 1024/1366 | Only static CSS greps. |
| 7. Accessibility: roving tabs, live region, Esc order | Tabs and Esc order tested; announcements and tab order are not. |

---

## Remaining work (prioritised, six independent packages)

### WP1 - Remove the old surfaces, dead code and mojibake (Tasks 28, 29, 34 cleanup)
- Do first: it is cheap and removes false "done" signals.
- Fix the mojibake at `canvas/ImagePicker.tsx:171` ("Ảnh hướng dẫn vẽ"), `canvas/StudioLayouts.tsx:32` ("Slide chữ cổ điển") and `canvas/WidgetPicker.tsx:70` ("·").
- Delete `canvas/ToolRail.tsx` and `__tests__/ToolRail.test.tsx`. Drop the `!panelAddRef` branch and the `onOpenDecks`, `onOpenLibrary`, `imageButtonRef` props from `CanvasSlideEditor.tsx`.
- Remove the non-embedded dialog mode of `LessonLibrary.tsx` and the non-inline tab mode and `onPick` mode of `ImagePicker`/`WidgetPicker`. Rewrite or delete the tests that exercise them (`LessonLibrary.test.tsx`, `CanvasSlideEditor.test.tsx:181`, `canvas.test.tsx:613`).
- Delete `canvas/useReducedMotion.ts`, or use it.
- CSS: remove the dead selectors, merge the duplicate blocks (`.ed-canvas-ctx` at `:73` and `:1019`), set the top bar to 48px, and delete the `.sce-addbar` rules.
- Tests to add: the forbidden-label DOM test over the page in both states ("Kho slide", "Bài có sẵn", "Hướng dẫn SVG", "Thư viện"), and a no-reference guard for the removed modules. Also add the portal computed-token test and extend `tokens.test.ts` so every interactive selector has `:focus-visible`.

### WP2 - Drag-and-drop proof and touch support (Tasks 30, 31)
- Files: `__tests__/CanvasSlideEditor.libraryDrop.test.tsx` (extend), new `__tests__/useLibraryDrag.test.tsx`, `__tests__/Filmstrip.cardDrop.test.tsx`; code `canvas/editor-chrome.css` (`touch-action: none` on `.ed-library-item`), `AddPanel.tsx` (announce pointer drops).
- Tests to add:
  - Editor level: drop at 400% with pan lands within ±1 stage px.
  - Refusals: a 60-element slide, a block slide, outside the stage.
  - One history entry, with undo and redo.
  - A locked element does not block a drop.
  - Slot fill with one undo restoring the placeholder.
  - Hint and guides clear after a drop.
  - Disabled engine.
  - `useLibraryDrag`: a 3px move is a click; `pointercancel`; touch under 150ms; Enter/Space add and the "Đã thêm …" announcement.
  - Filmstrip: a lesson, layout or template card dropped between tiles inserts at that index in one undo.
  - Guide: a `STEP_GROUP` drop is centred and one entry; a `PICTURE` drop on a slot fills it.
  - The `pointerToStage` regression against the file-drop path.

### WP3 - Intake and clipboard completeness (Task 32)
- Files: `useImageIntake.ts`, `UploadProgress.tsx`, `canvasCommands.ts`, new `__tests__/CanvasSlideEditor.intake.test.tsx`, `panel/__tests__/UploadsTab.test.tsx`, extend `useImageIntake.test.tsx`.
- Code gaps: a success thumbnail or row in `UploadProgress`; Ctrl+D repeat-offset memory (`canvasCommands.ts:135`).
- Tests to add:
  - Two items at different progress values.
  - `retry` reuses the keys and retries only the failed file.
  - 58 elements + 5 images adds 2 with a notice naming the 3 left over.
  - Cascade +24px, ≤60% scale, no upscaling.
  - Desktop drop at 400% with pan.
  - A cross-lesson paste of an `asset_ref` element shows the `FOREIGN_ASSET` message while a `photo_id` paste works (page level).
  - Paste at the pointer.
  - Clipboard survives a remount.
  - An aborted or offline upload leaves no half row.

### WP4 - Toolbar completion (Task 33)
- Files: `useBarDensity.ts`, `ContextBar.tsx`, `bars/barParts.tsx`, `CanvasSlideEditor.tsx` (footer split), `Filmstrip.tsx` (hover "+"), `editor-chrome.css`; new `__tests__/ContextBar.test.tsx`, `MiniBar.test.tsx`, `OverflowMenu.test.tsx`.
- Code:
  - Merge `barDensity` and `useBarDensity` into one function.
  - Implement `min` density (MiniBar plus ⋯ only) in CSS or markup.
  - Add the between-tiles hover "+" to the filmstrip.
  - Move the notice out of `.ed-canvas-foot` into a toast area.
  - Remove the duplicate Konva-menu action list by sharing `itemActions`.
- Tests to add:
  - `TopBar` primary actions at a 1024px width.
  - `ContextBar` height equal across text, image, shape, widget, multi and background.
  - `MiniBar` flips and clamps at 10% and 400%.
  - `MiniBar` actions each make one history entry.
  - `⋯` keyboard and Esc order; Shift+F10; right-click selects first.
  - Density at 1400/1100/900 changes the rendered controls.
  - Filmstrip hover "+" inserts at that index.

### WP5 - Polish and accessibility (Task 34)
- Files: new `panel/__tests__/{ElementsTab,UploadsTab,TextTab,LessonsTab,usePanelSearch}.test.tsx`; new `canvas/__tests__/a11y.test.tsx`; `canvas/EmptyState.tsx` usage; `canvas/Tooltip.tsx` usage in `bars/*`, `SelectionBar.tsx` (`MiniBar`) and `AddPanel`; `CanvasSlideEditor.tsx` (first-open hint).
- Code:
  - First-open empty-slide hint, dismissible and session-scoped.
  - Roll `Tooltip` out to the bars and the MiniBar with `shortcutLabel`.
  - Matching reduced-motion behaviour for any JS-driven animation.
- Tests to add:
  - Every `SHORTCUTS` entry is handled exactly once and listed in the popover.
  - `/` focuses the panel search.
  - Empty states for search, uploads, guide and the first-open slide.
  - Forbidden-words scan over rendered panel and bars.
  - `matchMedia` reduced-motion test.
  - Live region announces add, drop, paste and refusal.
  - Tab order: top bar → panel → stage → context bar → filmstrip.
  - konva-free import tests for `TopBar`, `ContextBar`, `PositionPanel`, `OverflowMenu`, `Tooltip` and `useStageDropTarget`.
  - Extend `chromeHooks.test.tsx` to all 12 testids and to multi-line and `[class*=]` selectors.

### WP6 - Evidence, docs, manual checks and commits (Tasks 28-34, prerequisite for Task 35)
- Files: `status/STATUS.md` (dated Phase 6 entries), `DECISIONS.md` (D1-D9 rulings), `evidence/PHASE6_T28..T33` (replace the stubs with real results), new `evidence/PHASE6_T34_POLISH.md`.
- Run `npx vitest run src/modules/teacher src/shared`, `npx tsc --noEmit -p tsconfig.app.json`, `npx vite build` and `python tools/validate_repository_security.py`.
- Add a build check that `konva` appears only in lazy chunks, because no test enforces it.
- Manual browser pass after WP1-WP5: portal dark vs light; 1024×640 and 1366×768; Tab-only run; reduced-motion; touch emulation for drag; a real upload with the owner's login.
- Commit one task per commit with the Task 28-34 messages from the plan and the Co-Authored-By trailer. The `compose.override.yaml` finding is the only acceptable security-validator hit.
