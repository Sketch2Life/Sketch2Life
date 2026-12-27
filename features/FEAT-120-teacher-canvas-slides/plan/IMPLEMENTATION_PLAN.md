# Canva-style Free-form Slides Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A teacher builds a slide on a Canva-like 16:9 canvas (text, pictures, shapes, video, learning widgets; drag, resize, rotate, templates, thumbnails), and the Parent app can draw it scaled to fit or turned sideways.

**Architecture:** A free slide is `layout:"FREE"` with one `CANVAS` block holding positioned elements on a 1280×720 stage, so operations, revisions, hashing and autosave stay as they are. The web editor is react-konva with pure geometry functions; text is typed in a textarea laid over the canvas. The phone draws the same elements with react-native-svg and RN views.

**Tech Stack:** FastAPI/Pydantic/SQLAlchemy (backend), React 19 + Vite + vitest + react-konva/konva (web), Expo React Native 18.3 + react-native-svg (mobile).

**Spec:** `features/FEAT-120-teacher-canvas-slides/plan/PLAN.md`

## Global Constraints

- Stage is **1280×720** units; array order is stacking order (last element on top); at most **60** elements per canvas; one `CANVAS` block per FREE slide.
  - Known deviation (v1, accepted after T13): VIDEO and WIDGET are HTML overlays above the Konva stage, so they always draw above other elements; array order applies among TEXT/SHAPE/IMAGE elements.
- Colours are `#RRGGBB`; `fill` and `stroke` may also be `"none"`.
- Text limits: `text` ≤ 600 chars, `font_size` 8..200, `font` ∈ `SANS|ROUNDED|SERIF`, `align` ∈ `left|center|right`.
- Shapes: `RECT|ELLIPSE|TRIANGLE|STAR|LINE|ARROW`, `stroke_width` 0..24, `radius` 0..200.
- IMAGE has exactly one of `asset_ref` (`upl_…`) or `photo_id`; VIDEO is YouTube or Vimeo only; WIDGET wraps one of `DRAW_STEPS|QUESTIONS|VOCAB|CLIP|PHOTO`.
- Old slides (no `CANVAS`) read, hash and save exactly as before; at most 50 operations and 1 MiB per presentation (existing caps).
- Vietnamese UI copy, sentence case, no jargon. Web: no new dependency except `react-konva` and `konva`. Mobile: no new dependency.
- Every task: tests first; `cd apps/web && npx tsc --noEmit -p .` clean; run `python tools/validate_repository_security.py` before the commit step of the last task of a phase (`compose.override.yaml` is a known, never-committed finding).
- Backend suite baseline is partly red: compare a failing test with a `git stash`/HEAD copy before blaming a change.
- Commands: backend `cd backend && python -m pytest <path> -q`; web `cd apps/web && npx vitest run <path>`; mobile `cd apps/ui-mobile && npx vitest run tests` and `node scripts/validate-ui-copy.mjs`.

## Review Focus

1. A text element whose text is empty, only spaces, or 600 characters of one unbroken word: editor does not crash, stage does not overflow the page, save is accepted.
2. Element dragged or resized to a negative size, far off the stage, or rotated past 360°: model clamps (min 8×8 units, bounds −1280..2560) and saves.
3. A canvas with 60 elements: adding the 61st is refused with a visible message, nothing is lost.
4. An image `asset_ref` that belongs to another occurrence, is unfinished, or is not an image: refused with the same errors as slide image media; never served.
5. Two slides in one deck, one block slide and one free slide, with undo, reorder, delete and local-draft restore across both kinds.

---

## Phase 1 — Backend contract and images

### Task 1: Accept `CANVAS` blocks and the `FREE` layout

**Files:**
- Modify: `backend/src/sketch2life/contracts/schemas/lesson_presentations.py` (add models, extend `SlideLayout`, `SlideBlockV1`)
- Modify: `backend/src/sketch2life/domain/lesson_occurrences/presentation.py` (`SLIDE_LAYOUTS`, `BLOCK_TYPES`, `checked_content`)
- Test: `backend/tests/unit/test_teacher_canvas_slides.py`
- Modify if a snapshot test fails: the OpenAPI snapshot referenced by `interfaces/http/openapi_contract.py` tests (regenerate, review the diff is only the new models)

**Interfaces:**
- Produces: Pydantic `CanvasBlockV1(type="CANVAS", background: HexColor, elements: list[CanvasElementV1] (max 60))`; `CanvasElementV1` is a discriminated union on `type` of `CanvasTextV1 | CanvasShapeV1 | CanvasImageV1 | CanvasVideoV1 | CanvasWidgetV1`, each with `id: SlideRef`, `x,y: float [-1280,2560]`, `w,h: float (0,2560]`, `rotation: float [-360,360]`. `CanvasWidgetV1.block` is the union of the existing `DrawStepsBlockV1 | QuestionsBlockV1 | VocabBlockV1 | ClipBlockV1 | PhotoBlockV1`. Domain: `"CANVAS" in BLOCK_TYPES`, `"FREE" in SLIDE_LAYOUTS`; `checked_content` additionally refuses `FREE` unless exactly one `CANVAS` block is present, and refuses `CANVAS` on a non-FREE layout.

- [ ] **Step 1: Write failing tests** in `test_teacher_canvas_slides.py`: `test_free_slide_with_one_canvas_is_accepted`, `test_old_slide_hash_is_unchanged` (a TEXT slide's `content_hash` equals its pre-change value from `test_teacher_block_slides.py` fixtures), `test_canvas_needs_free_layout`, `test_free_layout_needs_exactly_one_canvas`, `test_sixty_first_element_is_refused`, `test_image_needs_exactly_one_source`, `test_bad_colour_and_out_of_range_box_are_refused`, `test_widget_wraps_only_the_five_block_types`, `test_video_must_be_youtube_or_vimeo`. Use `UpdateSlide`/`SetSlideContentOperationV1.model_validate` for schema cases and `apply_operations` for the domain cases; assert the `PresentationRuleError.field` (e.g. `slides[0].blocks[0].elements`) for refusals.
- [ ] **Step 2: Run** `python -m pytest tests/unit/test_teacher_canvas_slides.py -q` → FAIL (unknown block type).
- [ ] **Step 3: Implement** the models and domain rules above. Video URL goes through the existing `parse_video_url(raw, field=...)` and is stored as the normalised URL it returns.
- [ ] **Step 4: Run** the new tests plus `tests/unit/test_teacher_block_slides.py` and `tests/contract/test_teacher_block_slides_routes.py` → PASS.
- [ ] **Step 5: Commit** `feat(slides): free-form CANVAS block and FREE layout contract (FEAT-120)`.

### Task 2: Canvas images are validated and served

**Files:**
- Modify: `backend/src/sketch2life/infrastructure/lesson_occurrences/presentations.py` (`_collect_image_uploads`, `_validate_image_metadata` call sites, `get_image`)
- Test: `backend/tests/unit/test_teacher_canvas_slides.py` (extend) and `backend/tests/contract/test_teacher_canvas_slides_routes.py`

**Interfaces:**
- Consumes: Task 1 models; `_resolve_presentation_upload(occurrence, asset_ref) -> CompletedUpload`.
- Produces: `_collect_image_uploads` also returns uploads referenced by `IMAGE` elements (and by `WIDGET` photo blocks are NOT uploads) in `ADD_SLIDE` and `SET_SLIDE_CONTENT`; a refused upload raises the same `LessonOccurrenceError` codes as media (404 `RESOURCE_NOT_FOUND`, 413 `MEDIA_TOO_LARGE`, 415 `UNSUPPORTED_MEDIA_TYPE`). `get_image` serves an `upl_…` ref when the slides JSON contains it either as `media` or as `{"blocks":[{"elements":[{"asset_ref": ref}]}]}` (use the same JSONB `contains` approach as the existing query).

- [ ] **Step 1: Failing tests:** `test_canvas_image_with_completed_upload_is_saved_and_served`, `test_canvas_image_of_another_occurrence_is_refused`, `test_canvas_image_unfinished_upload_is_refused`, `test_canvas_image_not_an_image_is_refused`, `test_unreferenced_upload_is_still_404` (copy the fixtures of the existing media-image tests in `test_teacher_block_slides_routes.py` / presentation route tests).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** by iterating `operation["blocks"]` of the two ops for `CANVAS` blocks and treating each `IMAGE` element with `asset_ref` like a `SET_MEDIA` image (resolve + size/type checks; normalisation metadata is not needed). Extend the `get_image` containment query with an `or_` of the two shapes.
- [ ] **Step 4: Run** the new tests and the existing presentation image tests → PASS.
- [ ] **Step 5: Commit** `feat(slides): canvas pictures are validated and served (FEAT-120)`.

---

## Phase 2 — Web editor

### Task 3: Types, guards and API parsing

**Files:**
- Modify: `apps/web/package.json` (add `react-konva`, `konva`, version matching React 19)
- Modify: `apps/web/src/shared/slides/slideBlocks.ts`, `apps/web/src/shared/api/teacherPresentationApi.ts` (lines ~115 and ~302 block validation)
- Create: `apps/web/src/modules/teacher/canvas/canvasTypes.ts`
- Test: `apps/web/src/modules/teacher/canvas/__tests__/canvasTypes.test.ts`

**Interfaces:**
- Produces in `canvasTypes.ts`: `STAGE_W = 1280`, `STAGE_H = 720`, `MAX_ELEMENTS = 60`, types `CanvasBase`, `CanvasText`, `CanvasShape`, `CanvasImage`, `CanvasVideo`, `CanvasWidget`, `CanvasElement`, `CanvasBlock` (as in PLAN §3.1); `isCanvasBlock(block: SlideBlock): block is CanvasBlock`; `canvasOf(slide: { blocks?: SlideBlock[] }): CanvasBlock | null`; `isCanvasElement(value: unknown): value is CanvasElement` (structural: known `type`, finite numbers, string `id`). `slideBlocks.ts`: `SlideLayout` gains `"FREE"` (label "Tự do"), `SlideBlock` gains `CanvasBlock`, `isSlideBlock` accepts `CANVAS`; `ADDABLE_BLOCKS` is unchanged (CANVAS is never added from the block editor).

- [ ] **Step 1: Failing tests:** `isCanvasElement` accepts one of each type and rejects NaN, unknown type, missing id; `canvasOf` returns the CANVAS block or `null`; `isSlideBlock({type:"CANVAS",...})` is true; the API parser accepts a presentation whose slide holds a FREE/CANVAS block and rejects an element with a non-finite number.
- [ ] **Step 2: Run** `npx vitest run src/modules/teacher/canvas/__tests__/canvasTypes.test.ts` → FAIL.
- [ ] **Step 3: Implement**; `npm install react-konva konva` in `apps/web`; keep the parser's existing `blocks.length <= 8` rule.
- [ ] **Step 4: Run** the new test, `src/shared`, and `tsc` → PASS / clean.
- [ ] **Step 5: Commit** `feat(web): canvas slide types and parsing (FEAT-120)`.

### Task 4: Pure canvas model (geometry and edits)

**Files:**
- Create: `apps/web/src/modules/teacher/canvas/canvasModel.ts`
- Test: `apps/web/src/modules/teacher/canvas/__tests__/canvasModel.test.ts`

**Interfaces:**
- Consumes: Task 3 types.
- Produces (all pure, return new objects):
  `newId(): string` (≤36 chars, `[A-Za-z0-9-]`), `newText(at?: {x:number;y:number}): CanvasText` (default "Gõ nội dung", 48 pt, `#1F2937`, SANS, 480×96 centred), `newShape(shape: CanvasShape["shape"]): CanvasShape`, `newImage(source: {asset_ref: string} | {photo_id: string}, alt: string, aspect: number): CanvasImage`, `newVideo(url: string): CanvasVideo`, `newWidget(block: CanvasWidget["block"]): CanvasWidget`;
  `addElement(canvas: CanvasBlock, element: CanvasElement): CanvasBlock` (throws `Error("CANVAS_FULL")` at 60); `updateElement(canvas, id, patch: Partial<CanvasElement>): CanvasBlock`; `removeElement(canvas, id)`; `duplicateElement(canvas, id): { canvas: CanvasBlock; id: string }` (offset +24,+24); `reorder(canvas, id, to: "FRONT"|"BACK"|"FORWARD"|"BACKWARD"): CanvasBlock`; `clampBox(box: {x,y,w,h,rotation}): {x,y,w,h,rotation}` (min 8×8, x,y in −1280..2560, rotation normalised to −180..180); `snapBox(box, others: Box[], threshold = 8): { x: number; y: number; guides: { vertical: number[]; horizontal: number[] } }` (snaps edges/centres to stage edges/centre and to `others`); `fitStage(container: {w:number;h:number}): { scale: number; offsetX: number; offsetY: number }` (letterbox 16:9).

- [ ] **Step 1: Failing tests** with these names: `addElement refuses the 61st element`, `duplicate offsets and appends on top`, `reorder FRONT then BACK`, `clampBox keeps a minimum size and bounds`, `rotation wraps to -180..180`, `snapBox snaps to the stage centre within the threshold and not beyond`, `snapBox snaps to another element's edge and reports the guide`, `fitStage letterboxes a tall container`, `fitStage fills a 16:9 container`, `newText has an id and fits the stage`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(web): pure canvas model (FEAT-120)`.

### Task 5: Read-only stage renderer

**Files:**
- Create: `apps/web/src/modules/teacher/canvas/CanvasStage.tsx`, `apps/web/src/modules/teacher/canvas/canvasFonts.ts`, `apps/web/src/modules/teacher/canvas/useCanvasImage.ts`, `apps/web/src/modules/teacher/canvas/__mocks__/react-konva.tsx` (test double that renders each Konva node as a `div[data-konva]` with its props as `data-*`)
- Test: `apps/web/src/modules/teacher/canvas/__tests__/CanvasStage.test.tsx`

**Interfaces:**
- Produces: `canvasFonts.ts` → `FONT_STACK: Record<CanvasText["font"], string>` (`SANS` system sans, `ROUNDED` "Nunito/ui-rounded" stack, `SERIF` Georgia stack). `useCanvasImage(src: {asset_ref?: string; photo_id?: string}, occurrenceId: string): HTMLImageElement | null` (asset via `teacherPresentationApi.image(occurrenceId, ref, signal)` as an object URL, photo via `usePhotoUrls`). `CanvasStage` props: `{ canvas: CanvasBlock; occurrenceId: string; width: number; selectedId?: string; children?: ReactNode; renderWidget?: (el: CanvasWidget, box: {x:number;y:number;w:number;h:number;scale:number}) => ReactNode }`. It renders a `Stage` sized to `width × width*9/16`, scale = `width/1280`, background rect, then elements in order; VIDEO draws a dark tile with a play glyph and its provider name; WIDGET elements are not drawn in Konva — they are reported through `renderWidget` and absolutely positioned HTML over the stage (so the existing block views work unchanged).

- [ ] **Step 1: Failing tests** (with `vi.mock("react-konva")` pointing at the double): renders one node per element in order; background colour applied; stage height is 9/16 of width; rotation and box props reach the node; `renderWidget` is called for a WIDGET with the scaled box and nothing is drawn for it in Konva.
- [ ] **Step 2–4:** run → FAIL; implement; run → PASS.
- [ ] **Step 5: Commit** `feat(web): read-only canvas stage (FEAT-120)`.

### Task 6: Selection, drag, resize, rotate, snap

**Files:**
- Create: `apps/web/src/modules/teacher/canvas/CanvasEditor.tsx`, `apps/web/src/modules/teacher/canvas/useCanvasKeys.ts`
- Test: `apps/web/src/modules/teacher/canvas/__tests__/CanvasEditor.test.tsx`, `.../useCanvasKeys.test.ts`

**Interfaces:**
- Consumes: Tasks 4 and 5.
- Produces: `CanvasEditor` props `{ canvas: CanvasBlock; occurrenceId: string; width: number; onChange: (next: CanvasBlock, mergeKey?: string) => void; selectedId: string | null; onSelect: (id: string | null) => void; renderWidget: CanvasStageProps["renderWidget"]; onEditText: (id: string) => void }`. Behaviour: click selects, click on the background clears; dragging calls `onChange(updateElement(...clampBox(snapBox(...))), "move:"+id)` and draws guide lines from `snapBox`; a Konva `Transformer` handles resize/rotate (keep ratio for IMAGE, WIDGET, VIDEO) and writes back `{x,y,w,h,rotation}` (scale folded into w/h, scale reset to 1); double-click on TEXT calls `onEditText(id)`. `useCanvasKeys(handlers)` binds on the stage container: `Delete|Backspace` remove, arrows nudge 1 (Shift = 10), `Ctrl+D` duplicate, `Escape` deselect; it ignores keys while a textarea/input has focus. Undo/redo stay with the page (Ctrl+Z handler of FEAT-119 widened to `.sce, .cvs`).

- [ ] **Step 1: Failing tests** (mock Konva; fire `onDragEnd`/`onTransformEnd` props captured by the double): drag end writes the snapped, clamped box with merge key `move:<id>`; transform end folds scale into size and resets scale; ratio kept for IMAGE; click on background deselects; keys: Delete removes the selected element, Shift+Arrow moves 10, Ctrl+D selects the copy, keys are ignored when a textarea is focused.
- [ ] **Step 2–4:** run → FAIL; implement; run → PASS.
- [ ] **Step 5: Commit** `feat(web): canvas selection, drag, resize, rotate, snap (FEAT-120)`.

### Task 7: Text editing overlay and floating toolbar

**Files:**
- Create: `apps/web/src/modules/teacher/canvas/TextOverlay.tsx`, `apps/web/src/modules/teacher/canvas/SelectionBar.tsx`, `apps/web/src/modules/teacher/canvas/canvas-editor.css`
- Test: `apps/web/src/modules/teacher/canvas/__tests__/TextOverlay.test.tsx`, `.../SelectionBar.test.tsx`

**Interfaces:**
- Produces: `TextOverlay({ element: CanvasText; scale: number; stageOrigin: {left:number;top:number}; onChange: (text: string) => void; onDone: () => void })` — a transparent `<textarea aria-label="Nội dung chữ">` placed over the element's box with the element's font, size×scale, colour, align and rotation; grows with text; `Escape` or blur calls `onDone`; ignores Enter while `isComposing`. `SelectionBar({ element: CanvasElement; onPatch: (patch: Partial<CanvasElement>) => void; onReorder: (to: Parameters<typeof reorder>[2]) => void; onDuplicate: () => void; onDelete: () => void })` shows, for TEXT: size − / +, colour swatches (8 preset + custom `input[type=color]`), Đậm, Nghiêng, three align buttons, font select; for SHAPE: fill and stroke swatches, stroke width; for all: lên lớp trên, xuống lớp dưới, nhân bản, xóa. Every control has a Vietnamese `aria-label`.

- [ ] **Step 1: Failing tests:** overlay value follows `element.text`; typing calls `onChange`; `Escape` calls `onDone`; Enter during composition does not call `onDone`; bar shows text controls only for TEXT; size + increases `font_size` by 2 and never exceeds 200; colour swatch calls `onPatch({color})`; delete/duplicate/reorder call their handlers.
- [ ] **Step 2–4:** run → FAIL; implement; run → PASS.
- [ ] **Step 5: Commit** `feat(web): canvas text overlay and selection bar (FEAT-120)`.

### Task 8: Insert tools (text, picture, shape, video, learning parts)

**Files:**
- Create: `apps/web/src/modules/teacher/canvas/ToolRail.tsx`, `apps/web/src/modules/teacher/canvas/ImagePicker.tsx`, `apps/web/src/modules/teacher/canvas/WidgetPicker.tsx`
- Test: `apps/web/src/modules/teacher/canvas/__tests__/ToolRail.test.tsx`

**Interfaces:**
- Produces: `ToolRail({ onAdd: (element: CanvasElement) => void; occurrenceId: string; full: boolean })` with five buttons (Chữ, Ảnh, Hình, Video, Học liệu). Chữ adds `newText`. Hình opens a six-shape menu → `newShape`. Video asks for a YouTube/Vimeo link, validates with the same regex rules as the slide video media (`parseVideoUrl` already used by the page; extract it to `shared/slides/videoUrl.ts` if it is local to the page) and adds `newVideo`. `ImagePicker` has two tabs: "Tải ảnh lên" (reuses `teacherPresentationApi.uploadImage(file, occurrenceId, keys, onProgress)` → `asset_ref`, reads natural size for `aspect`, alt text field required) and "Ảnh trong thư viện hướng dẫn" (lists guide photos through `guideApi`, picks `photo_id`). `WidgetPicker` lists the drawing-guide parts: building a widget from a guide subject reuses `teacherPresentationApi.guideSlides(occurrenceId, subjectId, age)` and offers each DRAW_STEPS / QUESTIONS / VOCAB / CLIP / PHOTO block found; choosing one adds `newWidget(block)`. When `full` is true every button is disabled with the title "Slide đã đủ 60 phần tử".

- [ ] **Step 1: Failing tests:** each tool button calls `onAdd` with the right `type`; invalid video link shows "Chỉ nhận liên kết YouTube hoặc Vimeo." and adds nothing; picture upload without alt text keeps the add button disabled; `full` disables all five.
- [ ] **Step 2–4:** run → FAIL; implement; run → PASS.
- [ ] **Step 5: Commit** `feat(web): canvas insert tools (FEAT-120)`.

### Task 9: Widget rendering (HTML over the stage)

**Files:**
- Create: `apps/web/src/modules/teacher/canvas/WidgetLayer.tsx`
- Modify: `apps/web/src/shared/slides/SlideBlocksView.tsx` only to export `BlockView` (currently module-private) as `export function BlockView`
- Test: `apps/web/src/modules/teacher/canvas/__tests__/WidgetLayer.test.tsx`

**Interfaces:**
- Produces: `WidgetLayer({ elements: CanvasWidget[]; scale: number; interactive: boolean; referencePhotoId?: string })` — each widget in an absolutely positioned, rotated, `overflow:hidden` div whose font size scales with the stage (`calc(1em * scale)` via CSS var `--sb-scale`), body = `<BlockView block=… />`. In the editor (`interactive=false`) pointer events are off so dragging still works through Konva's transparent hit rectangle; presenter and preview use `interactive=true` (answers can be revealed, drawing replays).

- [ ] **Step 1: Failing tests:** one box per widget with the right `left/top/width/height/transform`; QUESTIONS widget reveals an answer on click when interactive and not when `interactive=false`.
- [ ] **Step 2–4:** run → FAIL; implement; run → PASS.
- [ ] **Step 5: Commit** `feat(web): canvas learning-part widgets (FEAT-120)`.

### Task 10: Templates and the "Thêm slide" gallery

**Files:**
- Create: `apps/web/src/modules/teacher/canvas/canvasTemplates.ts`, `apps/web/src/modules/teacher/canvas/TemplateGallery.tsx`
- Test: `apps/web/src/modules/teacher/canvas/__tests__/canvasTemplates.test.ts`, `.../TemplateGallery.test.tsx`

**Interfaces:**
- Produces: `CANVAS_TEMPLATES: ReadonlyArray<{ id: string; name: string; build: () => CanvasBlock }>` with at least these ten: `blank` (Trống), `title` (Mở đầu), `title-photo` (Tiêu đề và ảnh), `two-columns` (Hai cột), `big-picture` (Ảnh lớn), `observe` (Quan sát: photo left, three notes right), `steps` (Các bước), `vocab-cards` (Thẻ từ mới), `question` (Câu hỏi), `safety` (Lưu ý an toàn). Every template builds fresh ids, uses only stage-bounded boxes and ≤ 60 elements. `TemplateGallery({ onPick: (choice: { kind: "FREE"; canvas: CanvasBlock } | { kind: "BLOCKS" }) => void; onClose: () => void })` shows a grid with a live `CanvasStage` thumbnail per template plus one extra card "Slide chữ cổ điển" (`BLOCKS`).

- [ ] **Step 1: Failing tests:** every template builds in-bounds elements, unique ids, valid colours, ≤ 60 elements, and each build call returns different ids; gallery renders `CANVAS_TEMPLATES.length + 1` cards; picking one calls `onPick` and closes with Escape.
- [ ] **Step 2–4:** run → FAIL; implement; run → PASS.
- [ ] **Step 5: Commit** `feat(web): canvas templates and gallery (FEAT-120)`.

### Task 11: Slide rail with thumbnails and drag reorder

**Files:**
- Create: `apps/web/src/modules/teacher/canvas/SlideRail.tsx`
- Modify: `apps/web/src/modules/teacher/pages/TeacherSlidesPage.tsx` (replace the inline rail; keep the `tsl-rail*` class names used by `teacher-workspace.css`)
- Test: `apps/web/src/modules/teacher/canvas/__tests__/SlideRail.test.tsx`

**Interfaces:**
- Produces: `SlideRail({ slides: PresentationRevision["slides"]; selectedId: string; occurrenceId: string; onSelect: (id: string) => void; onMove: (id: string, toIndex: number) => void; onAdd: () => void; onDuplicate: (id: string) => void; onDelete: (id: string) => void; disabled?: boolean })`. Each item shows a 16:9 thumbnail (FREE: `CanvasStage` at 160 px; block slides: title and layout label as today) and its number; HTML5 drag-and-drop reorders and calls `onMove`; each item has a menu (nhân bản, xóa) and the existing up/down buttons stay as keyboard alternative (`aria-label`s as today).

- [ ] **Step 1: Failing tests:** items in order with numbers; dropping item 3 on position 1 calls `onMove("<id>", 0)`; keyboard up/down buttons still call `onMove` with ±1; selected item has `aria-current`.
- [ ] **Step 2–4:** run → FAIL; implement; run → PASS (+ existing `TeacherSlidesPage.test.tsx` still passes).
- [ ] **Step 5: Commit** `feat(web): slide rail with thumbnails and drag reorder (FEAT-120)`.

### Task 12: Wire the canvas editor into the page

**Files:**
- Modify: `apps/web/src/modules/teacher/pages/TeacherSlidesPage.tsx`
- Create: `apps/web/src/modules/teacher/canvas/CanvasSlideEditor.tsx` (composition: ToolRail + CanvasEditor + TextOverlay + SelectionBar + WidgetLayer; loaded with `React.lazy`)
- Test: `apps/web/src/modules/teacher/pages/__tests__/TeacherSlidesPage.canvas.test.tsx`

**Interfaces:**
- Consumes: Tasks 4–11, `useSlideHistory` (`set(next, { merge })`), `editOnSlide`, `buildOperations`.
- Produces: in the page, a slide whose `layout === "FREE"` renders `CanvasSlideEditor` (editable draft) or `CanvasStage` + `WidgetLayer` (ready preview, presenter, thumbnails) instead of the block editor; "Thêm slide" opens `TemplateGallery` (picking `FREE` creates a local slide `{ layout:"FREE", blocks:[canvas], title:"", body_text:"" }`, picking `BLOCKS` keeps today's behaviour); `buildOperations` needs no change because a FREE slide's content is `layout` + `blocks` (add a test that proves it emits `SET_SLIDE_CONTENT`/`ADD_SLIDE` with the canvas); the title input of a free slide is the slide's `title` field shown in the rail and notes keep their textarea; the Ctrl+Z listener accepts targets inside `.cvs` too.

- [ ] **Step 1: Failing page tests** (mock react-konva): choosing a template from the gallery adds a FREE slide with that template's elements and enables Save; adding a text element then Ctrl+Z removes it; saving calls `createRevision` with an `ADD_SLIDE` whose `blocks[0].type === "CANVAS"`; presenter and ready preview render the stage read-only (no tool rail); a deck with one block slide and one free slide shows the right editor for each when selected; unsaved free slide is restored from the local draft.
- [ ] **Step 2–4:** run → FAIL; implement; run the whole `src/modules/teacher` and `src/shared` suites → PASS; `tsc` clean.
- [ ] **Step 5: Commit** `feat(web): Canva-style canvas editor in the slides page (FEAT-120)`.

### Task 13: Real-browser check of the editor

**Files:**
- Create: `features/FEAT-120-teacher-canvas-slides/evidence/WEB_CHECK.md` and screenshots under `evidence/web/`

- [ ] **Step 1:** Start nothing new: the dev server on `http://localhost:5173` already serves this worktree (log in as the Teacher, open `occurrence=seed118-occ`; do not type credentials: the owner signs in).
- [ ] **Step 2:** With the browser tools: add a slide from three different templates; add text, a shape, an uploaded picture and a YouTube link; drag, resize, rotate; type "Con mèo có râu dài" with the Vietnamese keyboard; undo ×3 and redo; save; reload and reopen; present full screen. Screenshot each state.
- [ ] **Step 3:** Record in `WEB_CHECK.md` what worked, what did not, with the screenshot names; fix anything found (new failing test first), repeat.
- [ ] **Step 4: Commit** `docs(slides): FEAT-120 web check evidence`.

---

## Phase 3 — Phone

### Task 14: `CanvasSlide` for the Parent app

**Files:**
- Modify: `apps/ui-mobile/src/parent/domain/lessonBlocks.ts` (add `FREE` layout and `CANVAS` block types mirroring the web types, plus `isCanvasBlock`), `apps/ui-mobile/src/parent/presentation/components/BlockSlide.tsx` (route a FREE slide to `CanvasSlide`)
- Create: `apps/ui-mobile/src/parent/presentation/components/CanvasSlide.tsx`, `apps/ui-mobile/src/parent/domain/canvasLayout.ts`
- Test: `apps/ui-mobile/tests/canvasLayout.test.ts`, `apps/ui-mobile/tests/CanvasSlide.test.tsx` (follow the style of the existing `tests/` suites)

**Interfaces:**
- Produces: `fitCanvas(container: {w: number; h: number}): { scale: number; offsetX: number; offsetY: number }` (same maths as web `fitStage`, 1280×720); `CanvasSlide({ block: CanvasBlock; photoSource; videoSource; tone })` draws a 16:9 card the width of the screen: TEXT as `Text` with `fontSize = font_size*scale`, SHAPE as `react-native-svg` shapes (RECT/ELLIPSE/TRIANGLE/STAR/LINE/ARROW), IMAGE through the existing `photoSource` (guide photos); uploaded teacher images need Task 15's endpoint, so until then an IMAGE with `asset_ref` shows a neutral placeholder tile, VIDEO as a tile that opens the link with `Linking.openURL`, WIDGET with the existing `Block` component inside a clipped, scaled box (reuse `QuestionCard`, `DrawBlock`). Elements rotate with `transform: [{ rotate: `${rotation}deg` }]`. A button "Xoay ngang" opens a full-screen `Modal` containing the same card rotated 90° and sized to the screen's long edge, with a "Đóng" button; copy is checked by `node scripts/validate-ui-copy.mjs`.

- [ ] **Step 1: Failing tests:** `fitCanvas` letterboxes a portrait container and fills a landscape one; `CanvasSlide` renders one view per element in order with the scaled font size; a rotated element carries the rotate transform; "Xoay ngang" shows the modal and "Đóng" hides it; an IMAGE with `asset_ref` shows the placeholder.
- [ ] **Step 2–4:** run `npx vitest run tests` → FAIL; implement; run → PASS; `node scripts/validate-ui-copy.mjs` → OK.
- [ ] **Step 5: Commit** `feat(app): free-form canvas slide, scaled and turned sideways (FEAT-120)`.

### Task 15 (GATED — do not start without the owner's written yes in chat): Parent receives a teacher's canvas slides

**Why gated:** FEAT-118 §3C records, as a stated choice, that a teacher's saved presentation is not shown to parents. Doing this task reverses that choice; the owner must confirm which presentations (only READY ones), who sees them (parents of the occurrence's class, or parents of a shared lesson), and that teacher `notes` stay hidden.

**Files (after approval):**
- Modify: the lesson-library router that serves `/me/lessons/{id}/slides` and a new service method returning the READY revision's slides for a lesson linked to an occurrence; `apps/ui-mobile/src/parent/infrastructure/http/ParentApi.ts` (map `FREE` slides), `apps/ui-mobile/src/parent/presentation/screens/LessonSlidesScreen.tsx`
- Add a read-only image route for parents (`…/me/lessons/{id}/slides/images/{asset_ref}`) that serves an `upl_` ref only if the READY revision references it, and use it in `CanvasSlide` instead of the placeholder.
- Tests: backend unit + contract (parent without grant gets 403/404, DRAFT revision never served, `notes` stripped, image served only when referenced), mobile mapping test.

- [ ] **Step 1:** Ask the owner the three questions above; record the answers in `approvals/TASK_APPROVAL.md` as plan revision 2.
- [ ] **Step 2–5:** write the failing tests listed, implement, run backend, mobile and web suites, commit `feat(app): parents see a teacher's ready canvas slides (FEAT-120)`.

### Task 16: Emulator check, evidence, records

**Files:**
- Create: `features/FEAT-120-teacher-canvas-slides/evidence/MOBILE_CHECK.md` (+ screenshots)
- Modify: `features/FEAT-120-teacher-canvas-slides/status/STATUS.md`, `approvals/TASK_APPROVAL.md`, `features/FEAT-118-teacher-block-slides/status/STATUS.md` (one line pointing to FEAT-120)

- [ ] **Step 1:** Run the backend, web and mobile suites, `tsc`, `validate-ui-copy`, and `python tools/validate_repository_security.py`; paste the pass counts into `STATUS.md`.
- [ ] **Step 2:** On the emulator (Metro and TTS worker are already running; do not restart them): open a lesson whose slides include a canvas slide (needs Task 15, otherwise use the app's debug fixture route if one exists, else skip and say so in the record); check scaled view, "Xoay ngang", widgets. Screenshot each.
- [ ] **Step 3:** Write `MOBILE_CHECK.md` and `STATUS.md` honestly (what was verified, what was not).
- [ ] **Step 4: Commit** `docs(slides): FEAT-120 status and evidence`.

---

## Self-review notes

- Spec coverage: data model (T1–3), images (T2, T8), editor behaviours (T4–T9), templates (T10), rail/thumbnails/reorder (T11), page integration, undo and autosave (T12), browser proof (T13), phone scaled and sideways (T14), parent data source (T15, gated), records (T16).
- Names used across tasks: `CanvasBlock`, `CanvasElement`, `STAGE_W/STAGE_H`, `MAX_ELEMENTS`, `fitStage`/`fitCanvas`, `newText…newWidget`, `addElement…reorder`, `snapBox`, `clampBox`, `BlockView` export, `SlideRail`, `TemplateGallery`.
- Open item for the executor: if `teacherPresentationApi.image` needs a `signal` argument shape different from the plan, follow the existing `ProtectedSlideImage` call in `TeacherSlidesPage.tsx`.
