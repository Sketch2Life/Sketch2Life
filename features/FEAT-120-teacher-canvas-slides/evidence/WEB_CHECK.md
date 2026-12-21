# FEAT-120 web check: the canvas slide editor in a real browser (Task 13)

Date: 2026-12-21. Branch `feature/feat113-on-deploy`. Browser: the Claude desktop browser pane (Chromium), viewport
emulated at 1280x800. Screenshots are in `web/` (names below).

## How the page was opened

- The teacher sign-in is real Firebase and the backend (port 8000) was not running, so the page could not be opened
  as a teacher. As in FEAT-118, a **temporary harness** (deleted before commit, never committed) mounted the real
  `TeacherSlidesPage` inside a `MemoryRouter` at `/teacher/t02-presentation?occurrence=seed118-occ`, with the
  teacher stylesheets and `data-portal="teacher"` on `<html>`.
- Faked in the harness: `teacherOccurrenceApi.get/getPlan` (an APPROVED occurrence), `teacherPresentationApi.get,
  getRevision, create, createRevision, ready, guideSlideSubjects, guideSlides, uploadImage, image` and
  `teacherSvgCatalogApi.listAssets`. `createRevision` recorded every payload and applied the operations to an
  in-memory deck (kept in `localStorage`, so a reload reopened the last recorded revision). `uploadImage` returned an
  `upl_harness…` ref; `image` returned a small generated PNG. The guide set had one subject with QUESTIONS, VOCAB and
  DRAW_STEPS blocks so the "Học liệu" picker had something to add.
- **The dev server on :5173 could not render any page** (also the normal app at `/`): its Vite dependency cache had
  been copied from the main checkout, so `react.js` bundled one copy of React from the main checkout's `node_modules` and
  `react-dom` another one ("Invalid hook call", blank page). It was left running untouched. The check ran on a second
  Vite server on :5174 (same worktree and config, `--force`, its cache in a temp folder). The owner should restart
  :5173 with `--force` (or delete `apps/web/node_modules/.vite`).
- Mouse drags were real browser drags (`left_click_drag`) on the Konva canvas. Two things were driven with dispatched
  pointer events instead, because the tool cannot pause in the middle of a drag: the snap-guide screenshot (13) and
  the drag-preview check of the video frame. The picture file was put into the file input with a `DataTransfer`
  (the OS file dialog cannot be driven). The custom colour was set through the colour input's value (the OS colour
  dialog cannot be driven).

## Results

| Step | Result | Screenshot |
|---|---|---|
| Konva loads lazily | Before a free slide or the gallery was shown, no konva module was requested; opening the gallery loaded `react-konva`. (Dev-server check; the production chunk split was checked by `vite build` in T12.) | - |
| Template gallery, keyboard | Focus moves into the dialog; Tab x12 and Shift+Tab wrap inside it (12 buttons); Enter on "Mở đầu" adds the slide, closes the gallery and returns focus to "Thêm slide". | 01, 02 |
| Three templates | "Mở đầu", "Hai cột" and "Câu hỏi" added as slides 2-4; rail thumbnails draw each one. | 03 |
| Select | Click selects; Transformer handles, rotate handle and the selection bar appear. | 04 |
| Drag | Real drag moved the text by the mouse distance (143, 81 px), thumbnail updated. | 05 |
| Resize | Real drag of the corner handle grew the box (293x51 -> 406x105 px). | 06 |
| Rotate | Real drag of the rotate handle turned the text to about 89 degrees about its centre. | 07 |
| Snap guides | Pink guides at the stage centre lines appear during a drag and disappear on drop; the drop lands on the snapped place (after fix D1). | 13 |
| Colour | Swatch "Màu chữ đỏ" -> `#DC2626`; custom colour -> `#00AA55`. | - |
| Number field | Font size field: select, Backspace, type "64", Tab -> 64; Backspace in the field did not delete the element. | - |
| Text | "Chữ" adds a text box; double-click opens the textarea exactly over it, focused, caret at the end. | 08 |
| Vietnamese | "Con mèo có râu dài" typed into the overlay and committed. **Telex keystrokes could not be driven**: the browser tool sends characters/keys, not an OS input method, so the final characters were typed. IME handling was checked with dispatched `compositionstart` + Enter/Escape (`isComposing`) + `compositionend`: editing stayed open. | 09, 10 |
| Ctrl+Z inside the overlay | Ctrl+Z took the typing back to the previous text; Ctrl+Shift+Z restored it; the element was not removed. | - |
| Ending text editing | Pointer-down on the empty stage ends editing, deselects, Konva shows the text. | 10 |
| Shape | "Hình" -> "Ngôi sao" adds a star with the shape bar (fill, stroke, width). | 11, 12 |
| Picture | Upload panel: file + description "Mèo con" -> "Thêm ảnh"; the fake upload returned `upl_harness1000`, the picture was drawn on the canvas. | 14, 15 |
| YouTube | `https://www.youtube.com/watch?v=dQw4w9WgXcQ` -> video element; iframe `youtube-nocookie.com/embed/…`, sandboxed, `pointer-events: none` in the editor; the embed loaded. | 16 |
| Pointer fall-through | A real click on top of the video iframe reached Konva and selected the video (`.cvs [data-widget]{pointer-events:none}` works); a real drag moved it; the HTML frame followed during the drag (preview) and after the drop; a real corner drag resized it (ratio kept) and the frame followed. | 17, 18 |
| Learning material | "Học liệu" -> subject -> "Câu hỏi" adds a QUESTIONS widget, buttons `pointer-events: none` in the editor, laid out at stage size and scaled (cqh units look right). | 21 |
| 61st element | With 60 elements, a real click on "Chữ" was refused: "Slide đã đủ 60 phần tử. Hãy xóa bớt trước khi thêm." Nothing was lost; the add buttons look disabled. | 22 |
| Undo x3, redo | With focus on the canvas: Ctrl+Z x3 -> 60 to 57 elements; Ctrl+Shift+Z -> 58. Then Ctrl+Z x49 back to the 9 real elements. | - |
| Local draft | A full reload offered "Có chỉnh sửa chưa lưu…"; "Khôi phục" brought back all 4 slides and the 8-9 elements. | 19 |
| Save | One `createRevision` call: 3 operations, each `ADD_SLIDE` with `layout: "FREE"`, one block `blocks[0].type: "CANVAS"` (9, 7 and 3 elements), sent in reverse after `slide-1` so the final order is right. A script checked every element: x/y in -1280..2560, w/h in 8..2560, rotation finite in -360..360, text <= 600 chars, font size 8..200, font in SANS/ROUNDED/SERIF, colours `#RRGGBB`. No violations. Payload 4.6 KB. | 23 |
| Reload and reopen | After a reload the page opened revision 2 ("Phiên bản 2", no draft banner); slide 4 had all 9 elements, the picture reloaded through `image()`, both HTML widgets present. | 24 |
| Present | "Trình chiếu" opened the presenter; the browser pane refused real full screen (`document.fullscreenElement` stayed null, an emulated viewport), so the presenter's in-page full-window mode was used: the stage fitted 1146x645 px in 1280x800 with header and footer. Widgets and the iframe are interactive there (`pointer-events: auto`); "Xem đáp án" showed "Đáp án: Bốn chân". ArrowLeft went to slide 3; Escape closed and returned focus to "Trình chiếu". | 25, 26, 27 |
| Ready preview | "Đánh dấu sẵn sàng" -> ready preview, slide 4/4 "Sẵn sàng" drawn read-only at 935x525 (scale 0.73), widgets interactive. | 28 |
| Block slide + free slides | Deck: 1 block slide + 3 free slides. Rail menu "Đưa xuống" on slide 1, then "Xóa" on slide 4, then "Hoàn tác" twice: the delete and then the move were undone in order. | - |
| 600-character word | `maxLength` stops at 600; page width did not grow (scrollWidth 1265 < 1280); save accepted by the fake API. After fix D4 the element grows to fit (1543 units tall at 48 px, 32 lines). | 29, 31 |
| Console | Only one warning seen during the run: "Allow attribute will take precedence over 'allowfullscreen'" from the video iframe (fixed, D3). No errors from the editor. | - |

## Defects found and fixed

| # | Defect | Fix commit |
|---|---|---|
| D1 | After a drag that snapped (or clamped) back to the element's old x/y, the hit rectangle and the Transformer stayed where the mouse left them, a few units away from the drawn element (React did not re-apply an unchanged prop). Seen as hit 644.1 vs drawing 640. | `abdbcf52` |
| D2 | A block slide's title and text were invisible after the page loaded (textareas `height: 0px`). `SlidePresenter` attached its portal host in its own layout effect, after the children's, so the on-slide editor's auto-growing fields measured while detached. Older than FEAT-120 (FEAT-119 + SlidePresenter), but it hits the deck with block and free slides. Screenshot 20 (before), 23 (after). | `c4b38dc1` |
| D3 | The video iframe had both `allow="fullscreen"` and `allowfullscreen`; the browser warned on every video. | `5b30a272` |
| D4 | Text longer than its box was clipped after editing ended: the overlay grew while typing but the element height stayed, so Konva drew only the lines that fit (against the plan: "text never clips in the editor"). The overlay now reports the height it needs and the element grows under the same `text:<id>` undo step, stopping at the size cap. Screenshot 30 (before), 31 (after). | `0647faf4` |
| D5 | Review follow-up. Transform end had D1's problem: a size clamped to the 8-unit minimum or a normalised rotation can equal the old props, leaving the node off the committed box. Also the editor's busy state (save in flight) did not reach the stage: elements stayed draggable and a drop then desynced from the unchanged model. Fixed with unit and page tests, not re-checked in the browser (the check server had been stopped; :5173 cannot render). | `558a86e1` |

Each fix: failing test first (RED recorded), then the code; `npx vitest run src/modules/teacher src/shared` and
`npx tsc --noEmit -p .` green; re-checked in the browser.

## Open / not verified

- **HTML widgets always paint above Konva elements.** Video and learning-material widgets are HTML laid over the
  canvas, so a text, shape or picture placed "above" a video in the stacking order is still hidden under it, and
  the Transformer's handles inside a video box sit under the frame (they still work because the frame ignores the
  pointer). Seen with the 50 rectangles hidden under the video (22). **Known deviation, accepted for v1**: recorded in
  `plan/PLAN.md` 3.1 and the plan's Global Constraints; the selection bar now says "Học liệu và video luôn nằm trên
  cùng." (`7f498bc2`); the follow-up is an open owner question in `status/STATUS.md`.
- **Telex / a real input method**: not driven (see above). Composition events were simulated.
- **Real browser full screen**: refused in the browser pane; the presenter's fallback was checked instead.
- **Video playback**: the embed loaded and is clickable in present/preview mode; play was not pressed.
- **The real backend**: save, image serving, the 1 MiB / 50-operation caps and asset_ref ownership errors were
  not exercised (fake API).
- **The OS file and colour dialogs**: values were set programmatically.
- **Rotation past 360 degrees** cannot be produced with the mouse (Konva keeps -180..180); covered by model tests.
- Observations, not changed: at 1280x800 the 16:9 stage (937x527 px) plus the page header does not fit above the
  sticky save bar, so the bottom of the slide is under the bar until the page is scrolled; a new text box is
  dark grey even on a dark-blue template; the rotate handle of an element at the very top of the stage is cut off by
  the stage edge; the 600-character text overlay, while editing, spills past the stage over the controls below.

## Live check on the real backend and real teacher sign-in, 2026-12-21

Rebuilt local API (`docker compose up -d --build api`), Vite restarted with `--force`, signed in by the owner, occurrence `seed118-occ` (16 slides, version 9).
- Template gallery opens; "Tiêu đề và ảnh" adds slide 17 as a free canvas slide. Text added, dragged, triangle added.
- "Lưu bản nháp mới": the real save returned success. Postgres (`lesson.presentation_revisions`) holds 17 slides; the FREE slide has `blocks[0].type = CANVAS` with 6 elements (TEXT, TEXT, SHAPE:RECT, TEXT, TEXT, SHAPE:TRIANGLE), floats and fields as the server model dumps them. This is the first run of the save path against real Postgres.
- Defect D6 found and fixed: in the dark theme the tool rail and pickers showed white text on light buttons. The teacher portal sets `color: inherit` on every button/input/select at specificity (0,1,2), which beat the single-class rules in `canvas-editor.css`. Fixed with `html[data-portal]`-scoped colour rules (checked live: the rail reads "Chữ / Ảnh / Hình / Video / Học liệu"). A CSS cascade has no jsdom test; the check is visual.
- Not done in this pass: uploaded-picture round trip through the real image endpoint (OS file dialog), reload and reopen of the new revision, presenting.
