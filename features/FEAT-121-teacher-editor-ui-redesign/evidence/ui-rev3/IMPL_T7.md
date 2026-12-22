# IMPL T7 — last fix round (BUG-28..32, delete key, three additions)

Status: XONG NHƯNG CÒN LO. No browser check was made (as instructed). `apps/ui-mobile` not touched. No commit.

Paths are under `apps/web/src/`.

## Changes
- BUG-29: notices lie over the bottom of the workspace (`modules/teacher/canvas/EditorShell.tsx`, `.ed-shell-msgslot` in `editor-chrome.css`). In-panel status and error lines float with no height (`.ed-float-note`: GuideTab, ActivityShelf, LessonLibrary, GuideSetShelf); the sentence above "Dùng cả bài" keeps its room. `event.detail > 1` ignored in `useLibraryDrag.ts` and `HoverPreview.tsx`.
- BUG-30: `WidgetLayer.tsx` `ListWidget` / `useFitText`: 24 down to 16, then scroll with a visible scrollbar.
- BUG-28: messages say "Lưu" (`pages/TeacherSlidesPage.tsx`).
- BUG-31: drawn chevrons `.sb-chev` (`shared/slides/SlideBlocksView.tsx`, `slide-blocks.css`). Cause: `font: inherit` in the button rule overrode `font-size: 32px`.
- BUG-32: `TextOverlay.tsx` `onLimit`, notice `TEXT_LIMIT_NOTICE` (`canvasTypes.ts`), also on paste onto the canvas.
- Delete on the strip: `Filmstrip.tsx` `onTileKey`; `CanvasSlideEditor.tsx` `onSelectionCount` tells the page.
- Item 7: `CanvasSlideEditor.tsx` `addAtPoint` opens the new text box with `selectAll`.
- Item 8: `TeacherSlidesPage.tsx` `onAddSlideCard` uses `isEmptyFree` from `useGuideDrawing.ts`.
- Item 9: `useGuideDrawing.ts` `place` names a blank unnamed slide.

## Checks
- `npx tsc --noEmit -p tsconfig.app.json`: only the 4 old errors.
- `npx vitest run src/modules/teacher src/shared --no-file-parallelism`: `Test Files  1 failed | 206 passed (207)`, `Tests  1 failed | 2084 passed (2085)`. The failure asserted the old "Lưu bản nháp mới" message; assertion updated.
- After the update, `TeacherSlidesPage.test.tsx`: `Tests  47 passed (47)`.
- `npx vite build`: `✓ built`.
- New tests: `canvas/__tests__/fixRound2.test.tsx` (5), one in `TeacherSlidesPage.canvas.test.tsx`.

## Differences from plan
- Tests were written after the code, so they were not seen failing first.
- Item 8 fills only when the layout has elements (the blank layout still adds a slide) and not after an explicit "add after this slide".

## To check in the browser
- Editor: widgets take no pointer events, so a list still too long at 16 shows a scrollbar but cannot be scrolled while editing; enlarge the widget. The slideshow scrolls.
- Message overlay position against the zoom controls and the floating toolbar.
- Panel status lines floating over the top cards.
- Chevron look; scrollbar visibility.
- Delete on the strip while an element is selected does nothing: click empty canvas first.

## Follow-up round (BUG-32, BUG-33, save button name)
Tests written first and seen failing: `canvas/__tests__/fixRound3.test.tsx` (BUG-32 and BUG-33), `TopBar.test.tsx` (new name).

- BUG-32: cause, the write of the same text (and the growth after it) cleared the message. `setCanvas` in `CanvasSlideEditor.tsx` now keeps `TEXT_LIMIT_NOTICE`; it still closes by itself after 5 s.
- BUG-33: cause, the overlay's first measure grew the new box in a second write. `addAtPoint` now sizes the box with the text (`fitNewText`, `textFit.ts`), and `onGrow` writes nothing while a new box still holds its placeholder.
- Save button: tooltip "Lưu" with its shortcut, `aria-label` "Lưu (Ctrl+S)" (`TopBar.tsx`). Tests that searched the old name updated.

Checks: `npx tsc` only the 4 old errors; `npx vitest run src/modules/teacher src/shared --no-file-parallelism`: `Test Files  208 passed (208)`, `Tests  2088 passed (2088)`.
