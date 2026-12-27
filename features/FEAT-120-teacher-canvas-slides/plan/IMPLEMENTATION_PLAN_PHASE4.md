# FEAT-120 Phase 4: ready-made lesson decks and a calmer, freer editor — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A teacher clicks one ready-made lesson ("Vẽ theo từng bước", "Quan sát và gọi tên", "Ôn tập vui"), types only the topic ("con mèo"), and gets a whole editable deck of free slides; the editor feels like minimal Canva (contextual top bar, calm canvas, free editing) and stays fast.

**Architecture:** Decks are JSON-like recipes built in code (`canvasDecks.ts`) from the existing element schema; a small dialog fills `{topic}` and a theme, then the page inserts all slides as ONE history step. Editing power (multi-select, clipboard, lock, arrange, align, opacity, nudge) extends `CanvasEditor`/`canvasModel` without changing the backend contract (backend ranges already cover everything; an `opacity` field is NOT added server-side: see T19 ruling note). Thumbnails become cached snapshots instead of one live Konva stage each.

**Tech Stack:** React 19 + react-konva/konva (existing), vitest. Fonts: reuse what the app already bundles; only if no Vietnamese-capable rounded font is bundled, add self-hosted `@fontsource/be-vietnam-pro` and `@fontsource/baloo-2` (Ruling recorded: allowed because fonts must work offline and the app has no CDN).

**Spec:** `features/FEAT-120-teacher-canvas-slides/research/CANVA_MINIMAL_RESEARCH.md` (the brief) and `plan/PLAN.md` (FEAT-120 spec). Approval: `approvals/TASK_APPROVAL.md`, "Plan revision 2".

## Global Constraints

- All FEAT-120 Global Constraints still hold (stage 1280×720, ≤60 elements per canvas, colours `#RRGGBB`, `font` ∈ `SANS|ROUNDED|SERIF`, font_size 8..200, ≤600 chars, rotation −360..360 stored, x,y −1280..2560, w,h ≤2560, 50 ops and 1 MiB per save, ≤100 slides). **No backend change in this phase** (no new fields; anything not in the schema is a non-goal).
- Generated decks use only existing element types. Image slots are dashed rounded RECT + text "Bấm để chọn ảnh" (the click-to-fill flow may reuse the picture picker only if trivial; otherwise the teacher uses the existing Ảnh tool). No locked placeholders: every element is an ordinary editable element.
- Text sizes on slides ≥ 24 (projection); heading 64, subheading 40, body 28, caption 24. Vietnamese copy, sentence case. Test string for diacritics: "Hôm nay chúng ta vẽ con mèo ấ ệ ữ ở Ợ Ắ Ằ Ẳ Ẵ Ặ".
- A deck insertion is ONE undo step (one `useSlideHistory` commit) and ≤100 slides total; refuse with a visible notice if it would exceed 100 slides or 50 pending operations after save (existing page logic must surface the existing message).
- Editor surface stays light inside the dark teacher portal; every control colour restated under `html[data-portal]` (the portal sets `color: inherit` at specificity (0,1,2), see WEB_CHECK D6).
- Tokens (editor chrome): workspace `#F4F5F7`, panel `#FFFFFF`, line `#E5E7EB`, text `#1F2937`/muted `#6B7280`, accent `#7C3AED` (hover `#6D28D9`, subtle `#EEE8FD`), selection `#00A1FF`; radii controls 8, cards 12, pills 999; targets ≥36px; focus ring 2px accent.
- Web only (the phone draws any canvas slide already; if a task changes text line height it must change `apps/ui-mobile/src/parent/presentation/components/CanvasSlide.tsx` to match and keep its tests green).
- Commands: web `cd apps/web && npx vitest run src/modules/teacher src/shared` and `npx tsc --noEmit -p .`; mobile `cd apps/ui-mobile && npx vitest run tests`. Run `python tools/validate_repository_security.py` before the commit of the last task (only the untracked `compose.override.yaml` finding is acceptable). Commit trailers: `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` (Opus 5.5 when an Opus agent writes it).

## Review Focus

1. Topic "con mèo" with diacritics, a 60-character topic, an empty topic, and a topic with `{topic}` or HTML in it: deck builds, no crash, no token left in text, text length stays ≤600 and fits its box.
2. Inserting a deck into a deck that already has 95 slides, or a deck whose save would exceed 50 operations: refused or handled with a visible message; nothing lost; one undo removes the whole insertion.
3. Replace mode on a deck with unsaved changes: undoable, and never silently drops server-saved slides without the teacher seeing the "Thay thế" choice.
4. Multi-select of 60 elements then align/delete/paste: stays ≤60 elements, ids unique, one undo entry per action.
5. Paste across slides of different kinds (block slide ↔ free slide): never creates a CANVAS inside a non-FREE slide.

---

## Phase 4A — Ready-made lessons

### Task 17: Lesson deck recipes

**Files:**
- Create: `apps/web/src/modules/teacher/canvas/canvasDecks.ts`
- Test: `apps/web/src/modules/teacher/canvas/__tests__/canvasDecks.test.ts`

**Interfaces:**
- Produces: `type DeckThemeId = "sun" | "sky" | "mint" | "berry" | "sand"`; `interface DeckTheme { id: DeckThemeId; name: string; bg: string; surface: string; primary: string; accent: string; ink: string }`; `const DECK_THEMES: ReadonlyArray<DeckTheme>` (5 themes; every colour `#RRGGBB`; ink on bg and on surface contrast ≥ 4.5:1, asserted in a test); `interface DeckOptions { topic: string; themeId: DeckThemeId }`; `interface LessonDeck { id: string; name: string; description: string; slideCount: number; build: (options: DeckOptions) => CanvasBlock[] }`; `const LESSON_DECKS: ReadonlyArray<LessonDeck>` with exactly the three decks below; `cleanTopic(raw: string): string` (trim, collapse whitespace, strip control chars and `<>`, max 40 chars, empty → "bài vẽ"); `topicInTitle(topic)` etc. are private.
- Consumes: `newId` and `CanvasBlock/CanvasElement` types from `canvasModel`/`canvasTypes`, helpers style of `canvasTemplates.ts` (reuse `text`, `rect`, `photoSpot` by exporting them from `canvasTemplates.ts` if needed; do not duplicate).

Decks (1280×720, margins 64, safe area 1152×592, title at x64,y48; slide order and content are binding):
- **A "Vẽ theo từng bước" (8 slides):** 1 Tiêu đề ("Hôm nay chúng ta vẽ {topic}", 72, themed background, image slot right 480×360, subtitle); 2 Quan sát (title, image slot left 560×420, 3 bullets: hình dạng, màu sắc, bộ phận); 3 Các bộ phận (2×2 rounded cards with label: Đầu, Thân, Đuôi, Chân + small slot); 4–6 Bước 1/2/3 (numbered circle 64, title "Bước n", 2-line instruction placeholder, image slot 640×440 right); 7 Tô màu (6 colour circles along the bottom, slot centre); 8 Hoàn thành ("Giỏi lắm!", star shapes, "{Topic} của con rất đẹp", 3 square slots).
- **B "Quan sát và gọi tên" (7 slides):** Tiêu đề; Nhìn xem (slot 720×440 + "Con thấy gì?"); Hình và màu (3 columns: circle/triangle/square + label); Bộ phận (slot + 4 callout label boxes with LINE shapes); Từ mới (3 vocabulary cards: slot, word 48, caption); Câu hỏi (3 large question bubbles mentioning {topic}); An toàn khi vẽ (3 rows: cầm bút đúng cách, ngồi thẳng, nhặt bút).
- **C "Ôn tập vui" (6 slides):** Tiêu đề "Ôn tập: {topic}"; Nhớ lại (4 numbered chips with short prompts); Ai nhanh hơn? (2 big question cards); Vẽ lại (dashed frame 1000×480 "Con hãy vẽ {topic}"); Từ mới nhớ lại (word cards); Khen thưởng (big star, "Con làm rất tốt!", 3 sticker shapes).
- Each built element is valid under the Global Constraints (a test runs `isCanvasElement` on every element of every deck/theme), ≤60 per slide, ids unique per slide, text ≤600, text sized so it fits its box (test: estimated lines × size × 1.3 ≤ box height using a simple width estimate of 0.55×size per character).

- [ ] **Step 1: Failing tests** (names): `all decks have the stated slide counts`; `every element validates for every deck and theme`; `topic fills titles, step titles and questions with diacritics intact`; `cleanTopic trims collapses strips and truncates, empty becomes the default`; `topic containing {topic} or tags leaves no token or markup`; `no text overflows its box by the estimate`; `ink contrast is at least 4.5 on every theme`; `ids are unique within a slide and fresh on every build`.
- [ ] **Step 2: Implement** the recipes; **Step 3: run** tests and tsc; **Step 4: Commit** `feat(web): ready-made lesson deck recipes (FEAT-120)`.

### Task 18: "Bài học có sẵn" dialog and one-step insertion

**Files:**
- Create: `apps/web/src/modules/teacher/canvas/DeckDialog.tsx`
- Modify: `apps/web/src/modules/teacher/canvas/TemplateGallery.tsx` (entry point: first card "Bài học có sẵn" before single slides), `apps/web/src/modules/teacher/pages/TeacherSlidesPage.tsx` (insert N slides as one history step; empty-deck state shows the three deck cards), `canvas-editor.css`
- Test: `canvas/__tests__/DeckDialog.test.tsx`, `pages/__tests__/TeacherSlidesPage.decks.test.tsx`

**Interfaces:**
- Consumes: `LESSON_DECKS`, `DECK_THEMES`, `cleanTopic`, `CanvasStage` (thumbnails at width ~200, rendered once per build).
- Produces: `interface DeckPick { deckId: string; slides: CanvasBlock[]; mode: "append" | "replace" }`; `DeckDialog({ onPick(pick: DeckPick), onClose(), canReplace: boolean, slideCount: number })`; `TemplateChoice` gains `{ kind: "DECK"; pick: DeckPick }`. The page's `addSlide`/handler inserts all slides with fresh local ids, names them "<topic> – <slide title>"? (name = the deck slide's heading text, max 80), selects the first inserted slide, and writes ONE history entry (merge key none).
- Dialog behaviour: left column three deck cards (name, description, slide count, a 3-thumbnail filmstrip); right column form: "Tên bài vẽ" (required, placeholder "con mèo", Enter submits, default focus), "Màu chủ đề" five swatches (radio group, default sun), "Thêm vào" radio "Cuối bài" (default) / "Thay thế bài hiện tại" (only when `canReplace`), live preview of the slides (debounced 250 ms, same `CanvasStage`, small), primary button "Thêm {n} slide" (disabled while topic empty after `cleanTopic`? NO: empty topic is allowed and becomes "bài vẽ"; the button is always enabled), "Đóng". Focus trap + Escape like `TemplateGallery`. Replace: confirm inline text "Các slide hiện có sẽ bị thay thế. Bạn có thể hoàn tác." and is undoable via the existing history.
- Page rules: if append would exceed 100 slides → notice "Bài đã có đủ 100 slide. Hãy xóa bớt trước khi thêm." and nothing inserted; replace works from any size; empty deck (0 slides) hides the replace choice. After a successful insert show the existing notice style "Đã thêm 8 slide".

- [ ] **Step 1: Failing tests:** dialog renders three decks, focus lands on the topic field, Enter submits, theme choice changes the built colours, replace option absent when `canReplace` false, preview shows the topic; page: picking deck A appends 8 FREE slides after the last slide, selects slide 1 of the insertion, one Ctrl+Z removes all 8, replace swaps the whole deck and one Ctrl+Z restores it, 95-slide deck refuses append with the notice (nothing changes), save sends one ADD_SLIDE per new slide and stays ≤50 ops (for a 8-slide insertion), empty topic builds "bài vẽ".
- [ ] **Step 2–4:** run → FAIL; implement; run → PASS (web teacher+shared, tsc); **Step 5: Commit** `feat(web): one-click lesson decks with a topic form (FEAT-120)`.

---

## Phase 4B — Fonts, text and free editing

### Task 19: Vietnamese fonts and text presets

**Files:** Modify `canvas/canvasFonts.ts`, `canvas/CanvasStage.tsx`, `canvas/TextOverlay.tsx`, `canvas/SelectionBar.tsx`, `canvas/WidgetLayer.tsx` (only if it renders text), `package.json`/lockfile only if fonts must be added; Create `canvas/useFontsReady.ts`; Tests alongside; mobile `CanvasSlide.tsx` only if line height changes.

**Interfaces:** Produces `useFontsReady(): number` (increments when `document.fonts` finishes loading the editor families, so `CanvasStage` redraws); `CANVAS_FONT_FAMILIES` mapping `SANS|ROUNDED|SERIF` to a stack whose first family has the Vietnamese subset (rounded = "Baloo 2", sans = "Be Vietnam Pro", serif = a bundled/serif system stack with Vietnamese glyphs such as "Noto Serif", "Georgia"); `TEXT_PRESETS` = `{ heading: {font_size:64,bold:true}, subheading:{font_size:40,bold:true}, body:{font_size:28,bold:false} }`. The stage and overlay use `lineHeight` 1.25 (single shared constant `CANVAS_LINE_HEIGHT`; the growing text box already uses the overlay's measured height, so the boxes keep fitting). The text tool adds a text element from a preset (three buttons "Tiêu đề", "Tiêu đề phụ", "Nội dung" inside the Chữ popover; the old single "Chữ" click adds body).

- [ ] Tests: `canvas redraws once after fonts are ready` (mock `document.fonts`), `the presets create text with the stated size and weight`, `all three font families resolve to a stack whose first family has a Vietnamese face` (check against the list of bundled families), the phone constant equals the web constant (import the number from a shared place or assert both are 1.25 in their tests), `the diacritic string measures taller than 1 line with the new line height without clipping in the overlay`.
- [ ] Implement; verify in the browser that "ấ ệ ữ Ắ Ằ Ẳ Ẵ Ặ" draw in the editor and in a thumbnail; **Commit** `feat(web): Vietnamese-safe fonts and text presets for slides (FEAT-120)`.

### Task 20: Free editing: multi-select, clipboard, lock, arrange, align, opacity

**Files:** Modify `canvas/canvasModel.ts` (pure helpers), `canvas/CanvasEditor.tsx`, `canvas/useCanvasKeys.ts`, `canvas/SelectionBar.tsx`, `canvas/CanvasSlideEditor.tsx`, `canvas/canvasTypes.ts` ONLY for editor-only state (never serialised): selection is `string[]`; Tests alongside and in the page tests.

**Interfaces:**
- Produces (pure, in `canvasModel.ts`): `alignElements(elements, ids, mode: "left"|"centerX"|"right"|"top"|"centerY"|"bottom", target: "page"|"selection"): CanvasElement[]`; `distributeElements(elements, ids, axis: "x"|"y")`; `arrangeElements(elements, ids, move: "forward"|"backward"|"front"|"back")` (array order = stacking order); `pasteElements(existing: CanvasElement[], clipboard: CanvasElement[], offset: number): { elements: CanvasElement[]; ids: string[] }` (fresh ids, +16 offset per repeat clamped, refuses at 60 with `Error("CANVAS_FULL")` like `addElement`); `copyElements(elements, ids): CanvasElement[]` (deep clone); `removeElements(elements, ids)`; `moveElementsBy(elements, ids, dx, dy)` (clamped).
- Locking: editor-only. Because the backend schema has no `locked` field and this phase makes no backend change, lock is stored ONLY in editor memory per slide id (`Set<string>` ref, lost on reload; the padlock badge says so in its tooltip "Khóa trong lần chỉnh sửa này"). Opacity likewise needs a schema field: **opacity is NOT implemented** (non-goal); the SelectionBar keeps fill/stroke/radius only. (Ruling: avoids a backend change; note in STATUS open items.)
- Clipboard: module-level in-memory `ClipboardState` (`copyElements` result) shared across slides; paste into a non-FREE slide is a no-op with a notice "Hãy chọn một slide tự do để dán."
- Editor: selection becomes a set; shift-click toggles; marquee on empty stage area (drag a Rect on the overlay layer, uses `Konva.Util.haveIntersection`); Transformer attaches to all selected nodes (`nodes([...])`), multi transform scales each element's box and font_size rounds (reuse single-element logic per node); Ctrl+A selects all; Delete removes all selected (one history entry, key `delete`); Ctrl+C/Ctrl+X/Ctrl+V; Ctrl+D duplicates the selection; arrows nudge 1, Shift+arrows 10 (merge key `nudge:<ids>`); `Ctrl+]`/`Ctrl+[` forward/back, `Ctrl+Alt+]`/`[` front/back; Alt-drag duplicates (copy stays at the origin) only if it fits ≤60; right-click opens a small context menu with Sao chép, Dán, Nhân đôi, Xóa, Lên trên, Xuống dưới, Căn giữa trang, Khóa; one popover "Phím tắt" (≤10 rows).
- Alignment: in the contextual bar for ≥2 selected (align to selection) and for 1 selected (align to page): six align buttons + two distribute buttons for ≥3.

- [ ] **Step 1: Failing tests** for every pure helper (boundaries: align on rotated elements uses the unrotated box; distribute with 2 elements is a no-op; arrange at the ends; paste respects 60; paste ids fresh and unique; offsets clamp to ranges), plus editor tests with the react-konva mock: shift-click toggles, marquee selects only intersecting, Ctrl+A, Delete of 3 elements is one undo, Ctrl+C then paste on another slide keeps size and offsets position, paste on a block slide is refused with the notice, locked element cannot drag and is skipped by marquee/delete? (locked elements are still selectable and deletable; only drag/transform disabled), nudge bursts merge into one undo.
- [ ] **Step 2–4:** run → FAIL; implement; PASS (web teacher+shared, tsc). **Step 5: Commit** `feat(web): multi-select, copy and paste, lock, arrange and align for slides (FEAT-120)`.

### Task 21: Minimal restyle: contextual top bar and calm layout

**Files:** Modify `canvas/SelectionBar.tsx` (becomes the contextual bar), `canvas/ToolRail.tsx`, `canvas/CanvasSlideEditor.tsx`, `canvas/SlideRail.tsx` (look only), `canvas/canvas-editor.css`, `pages/TeacherSlidesPage.tsx` (layout wrapper only); Tests alongside.

**Spec:** Layout per the research wireframe inside the existing page: a light rounded container (radius 12, 1px line) with: left narrow rail (icons + 11px labels, Lucide-style outline SVG icons written inline; no new dependency): "Bài có sẵn" (opens `DeckDialog`), "Chữ", "Ảnh", "Hình", "Video", "Học liệu"; ONE contextual top bar of fixed height 48 that changes with the selection (none: background colour + "Áp dụng cho mọi slide" checkbox; text: font (3), size − / +, colour, B, I, align, arrange; image: thay ảnh, flip? (no: flip is not in the schema, skip), radius not applicable; shape: fill, border, radius, arrange; multi: align/distribute/arrange) without layout shift (same height, controls swap in place); a floating mini bar above the selection with Nhân đôi, Khóa, Xóa; zoom controls bottom right (− / % / + / "Vừa khung", Ctrl+wheel zoom 50–200%, "fit" default; snap threshold stays 5 screen px, i.e. 5/zoom units); canvas centred on a `#F4F5F7` workspace with a soft shadow on the slide. The old per-kind popover panels (shape/picture pickers) remain but are restyled as a 280px panel that closes after an insert. Slide background colour applies to the current slide; "Áp dụng cho mọi slide" sets the same colour on every FREE slide in one history entry.
- Accessibility: every icon button has `aria-label` in Vietnamese and a visible focus ring; toolbar role="toolbar"; tab order rail → top bar → stage; targets ≥36px.
- All control colours restated under `html[data-portal]` (see Global Constraints).

- [ ] **Step 1: Failing tests:** the bar shows only controls of the selection kind (none/text/shape/image/multi) and keeps the same root height class; background colour change updates only the current slide, with the checkbox it updates all FREE slides in one undo step; zoom buttons change the stage scale, "Vừa khung" resets, and the snap threshold passed to `snapBox` equals 5/zoom; icon buttons have names; the rail's "Bài có sẵn" opens the deck dialog.
- [ ] **Step 2–4:** run → FAIL; implement; PASS; **Step 5: Commit** `feat(web): minimal contextual toolbar, zoom and calmer layout for slides (FEAT-120)`.

---

## Phase 4C — Speed

### Task 22: Snapshot thumbnails, layers and image cache

**Files:** Modify `canvas/SlideRail.tsx`, `canvas/CanvasStage.tsx`, `canvas/CanvasEditor.tsx`, `canvas/useCanvasImage.ts`; Create `canvas/useSlideThumbnail.ts` and `canvas/thumbnailQueue.ts`; Tests alongside.

**Interfaces:** `useSlideThumbnail(canvas: CanvasBlock, occurrenceId: string, revisionKey: string): string | null` (object URL of a JPEG snapshot ~200×112; returns null until ready; revokes the previous URL; invalidates only when `revisionKey` changes, which the rail derives from the committed canvas object identity, never during a drag); `thumbnailQueue.enqueue(task)` runs one render at a time on `requestIdleCallback` (fallback `setTimeout`) and serves the active slide first; `useCanvasImage` gets a module-level `Map<string, Promise<HTMLImageElement>>` keyed by source so the editor, thumbnails and gallery share one decode, and uploaded images are drawn at most 2048 px on the long side (use `createImageBitmap` with resize when available, else the image as is). Stage: ≤3 layers (static background `listening(false)`, content, overlay for Transformer/guides/marquee); `perfectDrawEnabled(false)` on shapes with fill+stroke; `listening(false)` on guides and decorative nodes; no React state update inside `dragmove` (guides and node positions mutate imperatively; commit on dragend/transformend only).

- [ ] Tests: the rail mounts no `Stage` per slide (mock react-konva counts Stage instances: ≤ 2 while the rail shows 30 slides), a thumbnail appears via the snapshot URL, editing slide 3 re-renders only thumbnail 3 (spy on the queue), a drag does not enqueue anything until dragend, two consumers of the same image URL trigger one network load, objects URLs are revoked on unmount, the deck dialog previews still render (they may keep live stages: at most 3 on screen).
- [ ] Browser performance check (Task 23) measures drag frame time with 60 elements; record numbers honestly. **Commit** `perf(web): snapshot thumbnails, shared image cache and fewer layers (FEAT-120)`.

---

## Phase 4D — Prove it and make the lesson

### Task 23: Browser check, then build a real lesson with the dialog

**Files:** Create `evidence/web/p4-*.jpg`, append to `evidence/WEB_CHECK.md` and `status/STATUS.md`.

- [ ] **Step 1:** Local stack is up (API `http://127.0.0.1:58100`, Vite `http://localhost:5173`, owner already signed in the Browser pane tab; do not type credentials; never use the Back key to leave the app). Open the occurrence `seed118-occ`.
- [ ] **Step 2:** Through the real UI: open "Bài có sẵn", pick "Vẽ theo từng bước", topic "con mèo", theme sun, append; check all 8 slides render with diacritics; open each, edit a text by double-click, drag, resize, rotate, shift-select, copy, paste into another slide, lock, arrange, align, zoom; undo ×3 and redo; reorder slides; save ("Lưu bản nháp mới"); reload and reopen the revision; "Trình chiếu" at least slides 1, 4 and 8; ready preview; record FPS during a drag (use `requestAnimationFrame` sampling via the javascript tool) with a 60-element slide; record thumbnail refresh behaviour.
- [ ] **Step 3:** Build the lesson the owner asked for: a deck "Vẽ con mèo" from deck A, then edit the instruction texts of steps 1–3 into real drawing instructions in Vietnamese (e.g. Bước 1 "Vẽ hình tròn lớn làm đầu mèo"), add the guide photos via the existing Ảnh tool where the app offers them (photo library "Con mèo"), save as a draft revision; do NOT mark it ready or publish unless the owner says so. Screenshot the result.
- [ ] **Step 4:** Fix defects found (failing test first), record in `WEB_CHECK.md` with screenshot names, what was NOT verified, and update `STATUS.md`. **Commit** `docs(slides): FEAT-120 phase 4 web check and lesson deck`.
