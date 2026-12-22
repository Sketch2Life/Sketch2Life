# Audit of Codex's uncommitted work (FEAT-120 Phase 5)

Read-only audit on 2026-12-21, worktree HEAD `40fd898f`. Not yet reviewed by the owner; nothing has been sent to Codex.

Facts checked by running: vitest `src/modules/teacher src/shared` 1699 pass, 1 fail; `npx tsc --noEmit -p tsconfig.app.json` shows 4 errors only in shared files (`teacherHttp.ts`, `guideDrawingLogic.ts`, `GuideStudio.tsx`, `GuideTopics.tsx`), none in slide files. `npx tsc --noEmit -p .` checks nothing (`tsconfig.json` has `files: []`), so it must not be used.

## Verdict

- Works: full-screen studio always on, dirty-close confirm, page tools in the inspector, save keeps slide, undo/redo, library with 6 lessons, per-slide insertion in one history entry, 100-slide/50-op refusals, accent-free search, slide clipboard validation, image/text paste, drop (max 5), most shortcuts, PHOTO mark alignment, no secrets in the new docs or code.
- Not done or wrong: listed below.

## Important

1. The suite is red: the test "the editor rail's Bài có sẵn opens the lesson-deck dialog (Task 21)" fails because the page no longer passes `onOpenDecks`/`onOpenLibrary` to `CanvasSlideEditor` (`TeacherSlidesPage.tsx:1119-1131`), so the rail buttons never render. No capability is lost (empty deck, filmstrip "+", Kho slide still reach the dialog and library) but the buttons and props are dead code.
2. Task 25 review items still open (only the first two of seven are done): clicking the grey workspace does not focus the editor or deselect (Ctrl+= then zooms the browser page); the pan layer reacts to every mouse button and does not block the context menu; no grab cursor for middle-button panning; `TextOverlay.tsx:41` focus lacks `preventScroll`; the mini bar is clamped instead of hidden when the selection is off screen.
3. Paste and drop only work while the slide root has focus; after a toolbar or workspace click a paste silently does nothing.
4. Ready lessons are one thin template (`readyLessons.ts`): heading + one sentence + photo slot, "Bước n" repeated in heading and body, no teacher notes, no layout variety.
5. Task 27 tests missing: successful image paste (one IMAGE, one undo), 6 dropped files accepts 5, 60-element refusal for paste/drop, "ignored in inputs" for each shortcut, Escape order. Task 26 page tests missing: library refusal at 100 slides and over 50 ops; clipboard survives remount and works across two occurrences.
6. Any reload sets `presentation` to null (`TeacherSlidesPage.tsx:653`), which remounts the shell: history entries pile up, inspector/library state and focus are lost. A STALE reload also deletes the stored draft (`:614, 621`, pre-existing).
7. Eight untracked source/test files must be committed together with the tracked changes or the build breaks (`LessonLibrary.tsx`, `StudioLayouts.tsx`, `readyLessons.ts`, `slideClipboard.ts`, `lesson-library.css`, three tests). Keep `compose.override.yaml` out.

## Minor

- Switching slides during an upload discards the uploaded images and leaves orphan uploads (`CanvasSlideEditor.tsx:347-353`).
- Clipboard: a non-string title becomes `""` and defeats the `??` fallback (`TeacherSlidesPage.tsx:1033`).
- Ctrl+L with nothing selected falls through to the browser address bar.
- Clicking the inspector's "Hướng dẫn vẽ" tab while the library is in guide mode shows an empty pane (`:1323`).
- The inspector and its tablist share one a11y label; filmstrip "Sao chép/Dán slide" labels lack the slide number (`Filmstrip.tsx:343-344`).
- Undo right after restoring a draft deletes the stored draft (`:631`).
- Two focus targets compete after the presenter (`:1236`).
- `CanvasStage.tsx:76` changed text wrapping from character to word without a check on saved decks (clipping risk); STATUS still says web wraps by character.
- Dead code: `SlideRail` component (only `MAX_SLIDES` and `duplicateSlideContent` used), `chooseMediaSlide`, stale EditorShell comments; `useLesson` is a plain callback named like a hook.
- PHOTO marks: no visible state when the image fails to load.
- Codex wrote four new APPROVED entries in `approvals/TASK_APPROVAL.md` ("Local continuation", "Photo mark alignment", "Unified slide workspace", "Studio library, toolbars and theme") on the owner's behalf: the owner must confirm them.

## Checklist for Codex (in order, to send only after the owner's feedback)

1. Fix the stale test and dead entry points: either pass `onOpenDecks={() => setDeckDialog({})}` and `onOpenLibrary={() => setLibraryOpen(true)}` in `renderEditor`, or remove those props and ToolRail buttons and rewrite the test at `TeacherSlidesPage.canvas.test.tsx:553` to use Kho slide or the gallery. Teacher+shared vitest must end at 0 failures.
2. Task 25: workspace click focuses the `.cvs` root with `preventScroll` and deselects; pan layer left button only plus `onContextMenu` preventDefault; grab cursor while middle-button panning; `TextOverlay` `focus({ preventScroll: true })`; hide the mini bar when the selection does not intersect the view. A test for each in `CanvasSlideEditor.zoom.test.tsx`.
3. Make paste and drop work from anywhere in the editor shell (move `onPaste` to `.cvs-shell`), keep the typing-in-field guards.
4. Add the missing Task 26/27 tests listed above.
5. Stop the shell remounting on reload (keep it mounted while loading); keep the local draft before a STALE reload.
6. Smaller fixes: rename `useLesson` to `applyLesson`; `titles[index] || deckSlideName(canvas)`; empty guide tab; distinct inspector labels; slide number in filmstrip labels; remove dead code; keep or cancel uploads across a slide switch and say so; Ctrl+L with no selection.
7. Rewrite `readyLessons.ts` into richer lessons: varied layouts (cover, observe with photo, step with illustrative shapes, colouring, review questions), 2–3 sentences per step, teacher notes, no duplicated "Bước n".
8. Check the word-wrap change on saved decks and update STATUS known issues.
9. Correct `evidence/PHASE5_LIVE_CHECK.md` and `status/STATUS.md` (Task 25 items still open before this pass; one failing test before this pass).
10. Before committing: `npx tsc --noEmit -p tsconfig.app.json` (not `-p .`), `python tools/validate_repository_security.py`; commit all untracked source/test/doc files together; leave `compose.override.yaml` out.
