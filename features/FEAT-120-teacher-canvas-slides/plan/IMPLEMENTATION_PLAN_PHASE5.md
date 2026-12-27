# FEAT-120 Phase 5: full-screen Canva-style editor, wider zoom, ready lessons to copy — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Editing a FREE slide happens in a full-screen, Canva-like workspace: slide filmstrip along the bottom, contextual top bar, left tool rail, zoom 10–400% with panning, Canva shortcuts; and a teacher can pull in a complete, already-written lesson (or copy slides from another lesson) with one click instead of building by hand.

**Architecture:** A full-viewport editor shell (`EditorShell`) wraps the existing `CanvasSlideEditor`/`CanvasEditor` (no backend change); the current vertical `SlideRail` is replaced in that mode by a horizontal `Filmstrip` that reuses snapshot thumbnails (`useSlideThumbnail`). Zoom/pan state lives in `CanvasSlideEditor` (stage stays 1280×720 logical; the Stage is scaled). Ready lessons extend `canvasDecks.ts` with fully written lessons (real step texts for concrete topics) shown in a "Thư viện bài mẫu" gallery with previews; slide copy/paste across lessons uses a versioned clipboard payload kept in `localStorage` (same-origin, validated on paste).

**Tech Stack:** React 19 + react-konva (existing), vitest. No new dependencies, no backend change.

**Spec:** `research/CANVA_MINIMAL_RESEARCH.md`, `plan/PLAN.md`, `plan/IMPLEMENTATION_PLAN_PHASE4.md` (Phase 4 behaviour must keep working). Approval: `approvals/TASK_APPROVAL.md`, "Plan revision 3".

## Global Constraints

- All FEAT-120 and Phase 4 Global Constraints still hold (stage 1280×720, ≤60 elements, `#RRGGBB`, font ranges, 50 ops / 1 MiB per save, ≤100 slides, one history entry per user action, editor light inside the dark portal with colours restated under `html[data-portal]`, tokens from Phase 4, targets ≥36px, Vietnamese labels). No backend change.
- The full-screen editor must not lose unsaved work: leaving (back button, Esc from full screen, browser back) with unsaved changes asks first; Save/Present stay reachable; existing save, busy, and error behaviour of `TeacherSlidesPage` is reused, not re-implemented.
- Block (non-FREE) slides keep their existing editor; the filmstrip lists ALL slides (block and free) and selecting a block slide shows the block editor as today.
- Zoom range 10–400%; "fit" is the default and is recomputed on container resize; zoom steps follow Canva-like presets (10, 25, 50, 75, 100, 125, 150, 200, 300, 400). Stage hit-testing, text overlay, mini bar, marquee, context menu, widget overlays and snap threshold (5/zoom) must follow zoom and pan correctly at every level.
- Shortcuts must never fire while typing in an input/textarea/select/contentEditable, and must not hijack browser shortcuts the page needs (Ctrl+S saves the slides draft instead of the browser dialog only inside the full-screen editor; Ctrl+P untouched).
- Commands: web `cd apps/web && npx vitest run src/modules/teacher src/shared` and `npx tsc --noEmit -p .`; security `python tools/validate_repository_security.py` before the last commit (only untracked `compose.override.yaml` acceptable). Commit trailers: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. Full-screen open/close with unsaved changes, with a save in flight, on a deck of 100 slides, and on a narrow window (1024×640): nothing lost, focus returns, no page scroll behind the overlay.
2. Zoom at 10% and 400% with 60 elements: click-select, drag, marquee, rotate, text editing caret, context menu and mini bar all land on the element; the slide never leaves the reachable area (pan clamps).
3. Filmstrip with a block slide mixed in, with 100 slides (virtualised thumbnails, no per-slide live Stage), reorder by drag, duplicate, delete the selected slide (selection moves sensibly), add a slide at a position.
4. Pasting a slide payload that is corrupt, from a newer version, too large, or would exceed 100 slides/50 ops: refused with a visible message, nothing changed.
5. Pasting an image from the clipboard / dropping files: oversize (>10 MB?) or wrong type refused with a message; a 60-element slide refuses another element with the existing notice.

---

### Task 24: Full-screen editor shell with bottom filmstrip

**Files:**
- Create: `apps/web/src/modules/teacher/canvas/EditorShell.tsx`, `canvas/Filmstrip.tsx`
- Modify: `pages/TeacherSlidesPage.tsx` (mount the shell for the slide editing view; "Chỉnh sửa toàn màn hình" is the default for FREE slides, a visible close/back control leaves it), `canvas/SlideRail.tsx` (reused logic or retired in full-screen), `canvas/canvas-editor.css`
- Test: `canvas/__tests__/EditorShell.test.tsx`, `canvas/__tests__/Filmstrip.test.tsx`, page-level tests in `pages/__tests__/TeacherSlidesPage.canvas.test.tsx`

**Interfaces:**
- Consumes: `useSlideThumbnail`, `thumbnailQueue`, existing `slides`/`selectedSlideId`/`setSlides`/history/save callbacks of the page, `CanvasSlideEditor` props.
- Produces: `EditorShell` (props: `title`, `onClose`, `saving`, `dirty`, `onSave`, `onPresent`, children = workspace, `filmstrip` node); `Filmstrip` (props: `slides`, `selectedId`, `onSelect(id)`, `onAdd(afterId|null)`, `onDuplicate(id)`, `onDelete(id)`, `onMove(id, toIndex)`, `disabled`) — horizontal, ~120px tall, 16:9 snapshot thumbnails, slide numbers, current slide highlighted with accent, "+" tile at the end, right-click/⋯ menu (Nhân đôi, Xóa, Thêm slide sau), drag reorder, arrow-key navigation, auto-scrolls the selected thumbnail into view, can be collapsed to a thin bar ("Ẩn/Hiện danh sách slide").

Layout (like Canva): top app bar (back/close, lesson + slide name, undo/redo, Lưu, Trình chiếu) → contextual bar (48px, existing) → [left tool rail | workspace] → bottom filmstrip; whole thing `position: fixed; inset: 0` with focus trap-free but Escape-to-leave confirmation when dirty; body scroll locked while open.

- [ ] **Step 1: Failing tests**: `shell covers the viewport, locks body scroll and restores it on close`; `close asks to confirm when dirty and closes without asking when clean`; `filmstrip lists block and free slides and selecting one calls onSelect`; `filmstrip + adds after the selected slide`; `duplicate and delete via the menu call the callbacks and keep a sensible selection`; `drag reorder calls onMove with the target index and arrow keys move selection`; `filmstrip mounts no live Stage per slide`; `page: opening a FREE slide shows the shell with the filmstrip at the bottom, Save still works and one undo reverts the last edit`.
- [ ] **Step 2: Implement**; **Step 3: run** vitest+tsc; **Step 4: Commit** `feat(web): full-screen slide editor with bottom filmstrip (FEAT-120)`.

### Task 25: Zoom 10–400%, panning and hand tool

**Files:**
- Modify: `canvas/CanvasSlideEditor.tsx` (zoom model, pan), `canvas/CanvasStage.tsx`/`CanvasEditor.tsx` only where coordinate conversion needs the pan offset, `canvas-editor.css`
- Test: `canvas/__tests__/CanvasSlideEditor.zoom.test.tsx` (+ pure helpers in `canvas/canvasZoom.ts` with `canvasZoom.test.ts`)

**Interfaces:**
- Produces (`canvasZoom.ts`): `ZOOM_PRESETS = [10,25,50,75,100,125,150,200,300,400]`; `zoomIn(pct)`, `zoomOut(pct)` → next/previous preset (clamped 10..400); `fitZoom(boxW, boxH, pad)`; `clampPan(pan, viewport, content)` keeps at least 64px of the slide inside the viewport; `zoomAt(pct, next, anchor, pan)` returns the new pan so the point under the cursor stays fixed.
- Behaviour: Ctrl+wheel and pinch zoom to the cursor; plain wheel / trackpad scroll pans (vertical; Shift+wheel horizontal); Space+drag and a Hand tool (key `H`) pan; middle-button drag pans; Ctrl+0 fit, Ctrl+1 100%, Ctrl+= / Ctrl+- presets, `Shift+1` fit; zoom control shows a percentage menu with the presets and "Vừa khung"; pan resets on slide change only when zoom is "fit".

- [ ] **Step 1: Failing tests**: `zoomIn/zoomOut walk the presets and clamp at 10 and 400`; `zoomAt keeps the anchor point fixed`; `clampPan never leaves less than 64px of the slide visible`; `ctrl+wheel zooms toward the cursor`; `plain wheel pans, shift+wheel pans horizontally`; `space+drag and the hand tool pan and never move elements`; `pointer-to-stage conversion is correct at 10% 100% 400% with a pan offset (click selects the element under the cursor)`; `snap threshold stays 5 screen px at 10% and 400%`; `Ctrl+0 and Ctrl+1 and Shift+1`.
- [ ] **Step 2: Implement**; **Step 3: run**; **Step 4: Commit** `feat(web): zoom 10-400 percent with cursor zoom, pan and hand tool (FEAT-120)`.

### Task 26: Ready lesson library and slide copy/paste between lessons

**Files:**
- Create: `canvas/readyLessons.ts` (fully written lessons), `canvas/LessonLibrary.tsx` (gallery with live-snapshot previews of the first slides, search by name), `canvas/slideClipboard.ts` (versioned payload `{v:1, kind:"sketch2life-slides", slides:[…canvas blocks…]}`, `localStorage` key, size cap 512 KiB, validation by `isCanvasElement`)
- Modify: `DeckDialog.tsx`/`TemplateGallery.tsx` (entry "Thư viện bài mẫu" is the first thing a teacher sees in an empty deck and a permanent rail item), `Filmstrip.tsx` (Ctrl+C/Ctrl+V/menu "Sao chép slide", "Dán slide"), page insertion path (reuse `insertDeck` rules: one history entry, 100-slide/50-op refusal)
- Test: `canvas/__tests__/readyLessons.test.ts`, `LessonLibrary.test.tsx`, `slideClipboard.test.ts`, page tests

**Interfaces:**
- Produces: `READY_LESSONS: ReadonlyArray<{ id; title; topic; ageHint; summary; slides: CanvasBlock[] builder }>` — at least 6 complete lessons for concrete topics (Vẽ con mèo, Vẽ con cá, Vẽ ngôi nhà, Vẽ cái cây, Vẽ ông mặt trời, Vẽ quả táo), each 6–8 slides with REAL written step texts and colours (not `{topic}` placeholders), image slots kept as dashed "Bấm để chọn ảnh" frames, all elements valid; `buildReadyLesson(id): CanvasBlock[]` (fresh ids each call); `copySlides(slides): void`, `readSlides(): {ok:true;slides}|{ok:false;reason}` (reasons: EMPTY, CORRUPT, NEWER_VERSION, TOO_LARGE); pasting remaps slide/element ids and keeps FREE layout.
- UI: the gallery shows lesson cards (name, age hint, slide count, first-slide preview); "Dùng bài này" inserts all slides at the end or after the selected slide in ONE undo step; "Thêm từng slide" lets the teacher pick individual slides of a lesson.

- [ ] **Step 1: Failing tests**: `every ready lesson validates, has 6-8 slides, unique ids, no {topic} token, diacritics intact`; `buildReadyLesson returns fresh ids each call`; `slide clipboard round-trips and remaps ids`; `readSlides refuses corrupt, newer-version and oversize payloads with the reason`; `page: using a lesson inserts all slides in one undo step`; `page: refuses when it would exceed 100 slides or 50 pending ops with the existing notice`; `empty deck shows the library first`; `Ctrl+C then Ctrl+V on the filmstrip duplicates slides across occurrences (clipboard survives remount)`.
- [ ] **Step 2: Implement**; **Step 3: run**; **Step 4: Commit** `feat(web): ready lesson library and slide copy-paste between lessons (FEAT-120)`.

### Task 27: Clipboard images/text, drag-drop and Canva-style shortcuts

**Files:**
- Modify: `canvas/useCanvasKeys.ts`, `canvas/CanvasEditor.tsx`, `canvas/CanvasSlideEditor.tsx`, `canvas/ImagePicker.tsx` (reuse its upload path), shortcuts popover content
- Test: `canvas/__tests__/useCanvasKeys.test.tsx`, `CanvasEditor.paste.test.tsx`

**Behaviour (all inside the editor, never while typing in a field):** paste an image from the clipboard (screenshot/copied picture) → uploads via the existing picture path and adds an IMAGE element centred (refuses wrong type / over the existing size limit with a visible message); paste plain text → new text box (font size by length, ≤600 chars, longer is truncated with a notice); drag-and-drop image files onto the stage → one IMAGE each (≤5 at once). Shortcuts (listed in the popover, searchable by `?`): `T` text, `R` rectangle, `O` ellipse, `L` line, `I` image, `H` hand, `V` select; `Ctrl+D` duplicate; `Ctrl+A` select all; `Ctrl+Shift+Z`/`Ctrl+Y` redo; `Ctrl+[` / `Ctrl+]` send backward/forward, `Ctrl+Shift+[`/`]` to back/front; `Ctrl+Alt+C`/`Ctrl+Alt+V` copy/paste style (copy fill/colour/font/size/align to the other element(s)); `Ctrl+L` lock/unlock; `Shift+arrows` nudge 10; `Ctrl+S` save (only inside the full-screen editor); `Delete`/`Backspace`; `Enter` edit text of the selected text element; `Esc` deselect, then leave tool, then ask to close; `?` opens the shortcuts popover. Tooltips show the shortcut.

- [ ] **Step 1: Failing tests** for each group (image paste adds one IMAGE and is one undo step; wrong type refused; text paste creates a text box; drop of 6 files accepts 5 with a notice; each shortcut calls the right command and is ignored inside inputs; copy/paste style).
- [ ] **Step 2: Implement**; **Step 3: run** vitest+tsc and the security validator; **Step 4: Commit** `feat(web): clipboard paste and drop, Canva-style shortcuts (FEAT-120)`.
