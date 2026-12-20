# FEAT-120 — Canva-style free-form slides for Teachers (react-konva)

## 1. Owner's request (2026-12-20, in chat)

Block slides (FEAT-118) and the inline block editor (FEAT-119) are still hard for teachers. They want an editor like Canva:
drag, resize and rotate text, pictures, shapes and videos on a 16:9 page, many pages, templates to start from.
Owner's choices: build it with **react-konva**; plan the **full** work; the phone shows the slide scaled to fit and may
also be turned sideways.

## 2. Findings that shape the design

- A slide today = `layout` + `blocks[]` (max 8) + `notes`. Operations `ADD_SLIDE` and `SET_SLIDE_CONTENT` already carry them,
  content hashing is generic, old slides stay readable.
- Pictures uploaded by a teacher are only servable when a revision references them
  (`infrastructure/lesson_occurrences/presentations.py` `get_image`, `_collect_image_uploads`).
- FEAT-118 §3C states that a teacher's saved presentation is **not** shown to parents. The Parent app builds its slides from
  the lesson and the drawing-guide pack. Showing teacher canvas slides on the phone therefore needs a new, explicit owner decision (Phase 3).
- Web is React 19 (react-konva 19 matches). Mobile is React 18 + react-native-svg: it will not use Konva.
- Konva runs on a `<canvas>`; jsdom has none, so component tests mock `react-konva` and the geometry lives in pure, fully tested functions.
- Vietnamese (Telex) input: text is edited in a real `<textarea>` laid over the canvas, as FEAT-119 already does, never in a canvas text engine.

## 3. Design

### 3.1 Data (one new block type, no new slide field)

A free slide is `layout: "FREE"` with exactly one block `{type:"CANVAS"}`:

```
CanvasBlock   { type:"CANVAS", background:"#RRGGBB", elements: CanvasElement[]  (max 60) }
CanvasElement { id, x, y, w, h, rotation }  on a 1280×720 stage; array order = stacking order (last on top)
  TEXT   { text(≤600), font_size 8..200, color, bold, italic, align left|center|right, font SANS|ROUNDED|SERIF }
  SHAPE  { shape RECT|ELLIPSE|TRIANGLE|STAR|LINE|ARROW, fill, stroke, stroke_width 0..24, radius 0..200 }
  IMAGE  { asset_ref "upl_…" | photo_id (drawing-guide photo), alt }   exactly one of the two
  VIDEO  { url }   YouTube or Vimeo, same rules as slide video media
  WIDGET { block }  one of DRAW_STEPS | QUESTIONS | VOCAB | CLIP | PHOTO (existing block payloads, rendered by the existing views)
```
Colours `#RRGGBB` or `none` for fill/stroke. Slides without `CANVAS` read and save exactly as before.

**Known deviation (v1, accepted for v1 pending the owner's confirmation, see status/STATUS.md open question; found at the T13 web check 2026-12-21):** VIDEO and WIDGET elements are HTML overlays above the
Konva stage, so they always draw above other elements; array order applies among TEXT, SHAPE and IMAGE elements (and
among the overlays themselves). The editor's selection bar tells the teacher. Follow-up is an owner question (STATUS.md).

### 3.2 Web editor (teacher)

Left tool rail (Chữ, Ảnh, Hình, Video, Học liệu), the stage in the middle, a floating bar over the selection
(size, colour, bold, align, layer, duplicate, delete), thumbnails of every slide on the left with drag to reorder,
"Thêm slide" opens a gallery of templates with previews. Selection, drag, resize, rotate (react-konva `Transformer`),
snap guides to the stage centre/edges and other elements, arrow keys nudge, Delete, Ctrl+D, Ctrl+Z / Ctrl+Shift+Z (the FEAT-119
history), double-click a text to type. Presenter, ready preview and thumbnails use the same read-only stage.
Block slides keep the FEAT-119 editor; a teacher picks per slide (template gallery offers both kinds). No conversion between kinds.

### 3.3 Server

Contract `CanvasBlockV1` (strict, bounded); domain accepts `CANVAS` / `FREE`; image elements are resolved against uploads exactly like
slide image media and become servable; video URLs normalised; payload stays under the existing 1 MiB presentation cap.

### 3.4 Phone (view only)

`CanvasSlide` draws the elements scaled to the card width (letterboxed 16:9), widgets reuse the existing block components.
"Xoay ngang" opens a full-screen modal with the stage rotated 90° so no native orientation change is needed.
Phase 3 (gated): how a parent receives a teacher's canvas slides — see implementation plan, last task.

## 4. Acceptance

1. A teacher can build a slide from a template, move, resize, rotate, recolour and delete elements, add a picture, a shape and a video, undo all of it, and save.
2. Reopening shows the same slide; thumbnails, preview, ready version and full-screen presenter match the editor.
3. Typing Vietnamese with Telex in a text element works; text never clips in the editor.
4. An uploaded picture inside a canvas is served only after a revision references it; a foreign or unfinished upload is refused.
5. Old block slides, the FEAT-119 editor, undo and local autosave still work; a deck can mix both kinds.
6. Parent app draws a canvas slide scaled to fit and in the rotated full-screen view (Phase 3 for the data source).
7. Backend, web and mobile tests pass; `tsc` clean; repository security validator passes; the editor is checked in a real browser with screenshots.

## 5. Non-goals

Animations and transitions, real-time collaboration, converting a block slide to a canvas slide (or back), PPTX import/export,
free drawing with a pen, text on a curve, grouping of elements, custom fonts upload.

## 6. Risks

- Konva text metrics differ slightly between browsers: the stage uses fixed font stacks and the editor overlay is sized from the same metrics.
- Pointer and touch dragging on a tablet: Konva supports touch; no mobile editing is promised (phone is view only).
- Bundle size: react-konva + konva add roughly 150 kB gzip; load the editor lazily (`React.lazy`) so other teacher pages do not pay for it.
