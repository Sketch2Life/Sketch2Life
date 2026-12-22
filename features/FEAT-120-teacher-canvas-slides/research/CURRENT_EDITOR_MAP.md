# FEAT-120 – Current slide editor map (read-only audit)

Paths are relative to `apps/web/src/modules/teacher/` (`C/` = `canvas/`, `P/` = `pages/TeacherSlidesPage.tsx`, `S/` = `apps/web/src/shared/`). Line numbers come from the worktree on disk (uncommitted work included).

## 1. Every way to create an element, slide or image

Canvas mutation path: every element-level edit ends in `setCanvas(next, mergeKey?)` (`C/CanvasSlideEditor.tsx:~400`). It swaps the CANVAS block inside `slide.blocks`, then calls `onChange({blocks}, "<slideId>:<key>")`. That reaches `editOnSlide` (`P:988`), which calls `setSlides(..., {merge})`. The history is `components/useSlideHistory.ts` (limit 100, merge window 1200 ms, same key only).

| Source | Where | Creates | Calls |
|---|---|---|---|
| Text, "Chữ" (adds at once) and the 3 presets | `C/ToolRail.tsx:80,118` | TEXT | `newText(at?, preset)` (`canvasModel:38`) → `onAdd` → `add()` (`CanvasSlideEditor:~410`) → `addElement` (`canvasModel:78`, throws `CANVAS_FULL`) → `setCanvas` → select |
| 6 shapes | `ToolRail:122` | SHAPE | `newShape(kind)` (`canvasModel:47`) |
| Video, URL box (YouTube/Vimeo) | `ToolRail:68`, `parseVideoUrl` (`S/slides/videoUrl.ts`) | VIDEO 640×360 | `newVideo` |
| Image, upload tab (file + required alt text + button) | `C/ImagePicker.tsx:75-96` | IMAGE `asset_ref` | `checkImageFile`, `readAspect`, `teacherPresentationApi.uploadImage(file, occurrenceId, keys, onProgress)` → `newImage({asset_ref}, alt, aspect)` |
| Image, "Ảnh trong thư viện hướng dẫn" tab (guide pictures) | `ImagePicker:41-61,98-100` | IMAGE `photo_id` | `guideSlideSubjects` → `guideApi.system(subjectId)` → `builtin.steps[].closeup/photo` (deduped) → `newImage({photo_id}, term_vi, aspect)`. Thumbnails via `S/guides/usePhotoUrls`. Buttons only, no drag. |
| Widget "Học liệu" (DRAW_STEPS, QUESTIONS, VOCAB, CLIP, PHOTO blocks) | `C/WidgetPicker.tsx` | WIDGET 560×400 | `guideSlides(occ, subject, age)` → every block that passes `isWidgetBlock` → `newWidget(block)`. List of text buttons, no preview. |
| Replace image (SelectionBar) | `C/SelectionBar.tsx` → `replacedImage` (`CanvasSlideEditor:~115`) → `replaceImage` | swaps the source | reuses ImagePicker |
| **Drop a file on the stage** | `CanvasSlideEditor:~596-612` (`onDrop` on `.cvs-shell`) | IMAGE | `importImages(files, false, dropPoint)` (`~415`) |
| **Paste an image or text** | `CanvasSlideEditor:~589` `onPaste` → `pasteExternal` (`~482`) | IMAGE or TEXT | image → `importImages(files, true)` with no point, so it lands centred; text → `pastedText()` (600 chars max) → `add` |
| Keys T/R/O/L/I | `onShellKeys` (`~500`) | TEXT/SHAPE; I clicks the image button | `add(newText()/newShape())` |
| Duplicate / paste / Alt-drag | `C/canvasCommands.ts`, `CanvasEditor:~170` | copies | `pasteElements` (`canvasModel:261`) |
| MiniBar duplicate | `SelectionBar.tsx` `MiniBar` | copy | `commands.duplicate` |

Slide-level creation (all in `P`, all through `setSlides`):

- `addSlide(choice, after)` (`P:1142`): blank block slide, or FREE with a template canvas. Used by `TemplateGallery` (`C/TemplateGallery.tsx`, via `onPick`; its styling is inline `style={overlay/card}`, not CSS) and by `StudioLayouts` (`C/StudioLayouts.tsx`, `P:1575`).
- `insertDeck(pick, afterId, titles)` (`P:1081`): whole decks. Callers: `DeckDialog` (`C/DeckDialog.tsx:93`, `canvasDecks.ts`), `LessonLibrary` (`applyLesson`, `P:1136`, `readyLessons.ts`) and the slide paste `pasteSlide` (`P:1124`). It calls `freshCanvas` (`C/deckInsert.ts:19`) for new element ids and refuses past 100 slides, 50 ops or 1 MiB.
- `duplicateSlide` (`P:1030`), `moveSlideTo` (`P:1103`), `removeSlide`.
- `addGuideSlides` (`P:1041`): see §4.
- Page-level (non-canvas) image upload for a block slide: `uploadImage` (`P:913`, form at `P:1356`).

**Image upload details**
- API: `uploadPresentationImage` (`S/api/teacherPresentationApi.ts:248`). `POST /v1/upload-sessions` with `purpose: PRESENTATION_IMAGE`, `target_ref` = occurrence id, then `PUT` parts (SHA-256 each), then `/complete`. It returns an `asset_ref`.
- Limits: JPEG/PNG/WebP, 1 B to 20 MiB (`ImagePicker.tsx:9-12`, `checkImageFile`).
- Idempotency keys `{create, complete}` are reused for the same file signature.
- The canvas stores exactly one of `asset_ref` (a lesson upload, valid only in the original occurrence) or `photo_id` (a system library photo). `isCanvasElement` enforces XOR (`canvasTypes.ts:74`). `pasteSlide` refuses `asset_ref` images when `occurrenceId` differs (`P:1127`).
- Batch limit `MAX_DROPPED_IMAGES = 5`, capped again by free slots (`CanvasSlideEditor:~108,420`).
- The page guards concurrent imports with `beginImageImport` / `appendCanvasImages` (`P:992-1013`). The editor passes `onImportImages`, so a batch can finish on its original slide.
- Pasted images are renamed `anh-da-dan.<ext>` with alt "Ảnh đã dán". There is no upload progress on the stage, only the text notice "Đang tải ảnh…".

## 2. Drag and drop today

| What | Mechanism | File |
|---|---|---|
| Move, resize and rotate elements, marquee | Konva `draggable` on an invisible hit rect (`CanvasEditor:485`), a Transformer, a marquee driven by window mouse events | `C/CanvasEditor.tsx` |
| Alt-drag copy | in `dragEnd`, `e.evt.altKey` → copies are placed at the drop | `CanvasEditor:~185` |
| Reorder slides | native HTML5 DnD on filmstrip tiles (`draggable`, `onDragOver/onDrop`), with a drop bar via `data-drop` | `C/Filmstrip.tsx:273-325`, css `editor-shell.css:4-8` |
| File drop on the stage | native `onDragOver` (accepts only `types.includes("Files")`) and `onDrop` on `.cvs-shell` | `CanvasSlideEditor:~596` |
| Panel item → stage | **none.** ToolRail, ImagePicker, WidgetPicker, StudioLayouts, LessonLibrary, TemplateGallery and DeckDialog items are all `onClick` buttons. No `draggable`, no `dataTransfer.setData`, no drag preview. | – |
| Panning | pointer events on `.cvs-work`: Space, hand tool H, middle mouse | `CanvasSlideEditor:~193` |

**Where a drop handler plugs in.** The `onDrop` on `.cvs-shell` already converts to stage coordinates:

```
rect = workRef.getBoundingClientRect(); placed = current()   // {w, pan}
scale = placed.w / STAGE_W
x = (clientX - rect.left - placed.pan.x) / scale
y = (clientY - rect.top  - placed.pan.y) / scale
```

It returns `undefined` when the point is outside the work rect.
- `current()` gives the zoom-resolved width and pan (`resolve`, `~84`). This is the reliable zoom/pan-aware mapping.
- `CanvasEditor.toStage` (`~290`) uses the root rect and `/scale`, but is only used for the marquee.
- Only file drops use this. It centres the image on the point and clamps it into the stage. Nothing handles `application/x-…` payloads or `text/uri-list`.
- There is no drop highlight, drag-over ghost or insertion preview, and no drag-enter state on the stage. `onDragOver` only calls `preventDefault`.
- Element constructors take `at` only for text (`newText(at)`); the others use `centred()` internally (`canvasModel:~33`). A drop-aware version needs an `at` argument on every `newX`, or a helper that translates the new element by its bounds.
- Paste today: external image → centred. Internal element paste → `canvasCommands.paste` with stepped offsets (16 px, `canvasEditorMemory.ts` `offsetFor`), not at the cursor.

## 3. Copy / paste / duplicate / style

Present:
- Ctrl+C / X / V use native clipboard events when `nativeClipboard` is set. The marker type `application/x-sketch2life-elements` goes on the event, but the payload lives in a **module-level in-memory clipboard** (`canvasEditorMemory.ts:13-60`). It is shared by all slides on the page and lost on reload.
- Cross-slide paste works for FREE slides (`canPasteInto`, `canvasModel:328`). A block slide shows `PASTE_NEEDS_FREE_NOTICE`.
- Ctrl+D duplicates with a 24 px offset. Alt-drag copies. The context menu has Copy / Paste / Duplicate / Delete / forward / backward / centre / lock.
- Ctrl+Alt+C / V copy and paste style, for TEXT and SHAPE only (`canvasCommands.ts:~85`).
- Ctrl+] / [ reorder, Ctrl+L lock (session-only), Ctrl+A.
- Slide copy and paste: `C/slideClipboard.ts`, localStorage key `sketch2life.slides.clipboard`, 512 KiB / 100 slides, FREE slides only. Wired to the filmstrip menu and Ctrl+C/V on tiles (`Filmstrip:213`) and to `P:1112-1134`.
- Paste respects the 60-element limit (`pasteElements` throws, notice shown).

Missing vs Canva:
- Paste at the cursor or at the visible viewport centre. Paste is always offset-stacked.
- Element clipboard as real system clipboard data (JSON in `text/html` or custom MIME) for paste across tabs, windows or reloads. Copied elements cannot be pasted into the filmstrip or another lesson/tab.
- A copy that holds an `asset_ref` image into another occurrence has no guard, unlike slide paste (`P:1127`).
- Paste of `text/html`, an image URL or a link as an element. Only plain-text → TEXT and `File`s are handled.
- Alt-drag has no ghost or "+" cursor. Ctrl+Shift+V (paste without formatting), group/ungroup, and "Copy to another slide" (drag an element onto a filmstrip tile) are absent. Style copy covers only TEXT/SHAPE.
- Duplicating a slide goes through `duplicateSlideContent` (`slideDraft.ts`), but there is no drag-copy of slides.

## 4. Drawing guide: data model and insertion

Model (`S/guides/guideApi.ts:34+`):
- `LearningStep = { step_index, term_vi, callout_vi, knowledge{core,more,challenge,answer}, photo?: StepPicture, closeup?: StepPicture, voice, videos[], embeds[], tour[] }`.
- `StepPicture` is a `photo_id` with an `aspect` and rings (`S/guides/guideRings.ts`).
- `Learning = { subject_id, steps[] }`. `guideApi.system(subjectId).builtin` is the published guide.
- `GuideSlideSet` (`teacherPresentationApi.ts:31`): the server builds `slides[]`. Each has `title, body_text, layout, blocks[], notes`, and the blocks are block types `PHOTO {photo_id, aspect, marks[]}`, `DRAW_STEPS {steps[{text, strokes[][]}]}`, `QUESTIONS`, `VOCAB`, `SAFETY`, `CLIP` (`S/slides/slideBlocks.ts:7-16`). Marks are `PhotoMark {x,y,w,h,label,note,color}`; strokes are SVG polylines in a 0-100 square.
- GuideSlideSet slides are **block slides**, not FREE canvases.

How it is inserted today:
1. UI: the "Hướng dẫn vẽ" inspector (`ToolTab "guide"`, `P:1387`) or the "Hướng dẫn SVG" mode of the library (`P:1570`). Both render the same `guidePanel` (`P:1231`): numbered instructions, a subject `<select>`, an age `<select>` and one button.
2. `addGuideSlides` (`P:1041`) → `deckWithGuide` (`P:220`). It replaces the old guide range (from a TITLE slide starting "Hôm nay mình vẽ" to "Ôn lại"), else appends. One guide per lesson. Optional save-now via `commitOperations`.
3. Elements: the teacher only gets whole slides. A single step's illustration can enter a canvas only through ImagePicker's "thư viện hướng dẫn" tab (closeup/photo as `photo_id` IMAGE) or WidgetPicker (a whole `DRAW_STEPS`/`PHOTO` block as a WIDGET). Nothing lets them drag a single step (photo + rings + text) onto the slide.
4. Stale handling: `guideStale` banner (`P:549-558`, `P:1208`) compares `guideFingerprint`.

Gap: the guide is a form → bulk replace; there is no step-level browsing with thumbnails, no per-step "insert/drag onto slide" and no preview of the target position. Rings and marks are baked into the block render (`WidgetLayer`/`WidgetBody`) and are not separately placeable. The `DRAW_STEPS` widget is interactive only in view mode.

## 5. Editor chrome (component tree)

```
TeacherSlidesPage (P)  – owns slides state, history, save, deck/library dialogs
└─ EditorShell (C/EditorShell.tsx, createPortal to body, `.esh`, role=dialog, position:fixed)
   ├─ header.esh-top: [X] [Kho slide toggle] [titles] | tools menu "Ghi chú, ảnh, hướng dẫn vẽ…" | undo | redo | status | Lưu | Trình chiếu
   ├─ .esh-msgs (page alerts)
   ├─ .esh-main
   │   ├─ library = aside.studio-library (P:1556): modes Bài mẫu / Bố cục / Hướng dẫn SVG → LessonLibrary(embedded) | StudioLayouts | guidePanel
   │   ├─ .esh-body → CanvasSlideEditor (.cvs-shell, `layout="fill"`)
   │   │    ├─ ToolRail (.sce-rail, horizontal in fill) + its popover .sce-panel (text/shape/image/video/widget pickers)
   │   │    └─ .cvs-main
   │   │         ├─ .cvs-ctx: SelectionBar | MultiSelectionBar | BackgroundBar (the one contextual bar; densities via `barDensity`)
   │   │         ├─ .cvs-workwrap > .cvs-work > .cvs-stagebox (translate pan) > CanvasEditor (.cvs, Konva) + TextOverlay + MiniBar (floating)
   │   │         └─ .cvs-foot: slide name input | notice | shortcuts popover | zoom group (hand, -, %, +, fit)
   │   └─ inspector = aside.esh-inspector (P:1270): panels for notes/media/guide/SVG AI
   ├─ .esh-strip → Filmstrip (.fst; collapsible; tile menu; thumbnails queue)
   └─ .esh-confirm (unsaved-changes dialog)
Overlays outside the shell tree: TemplateGallery (inline styles), DeckDialog (.dkd-*), LessonLibrary modal (.llb-*)
```

CSS files and tokens:
- `C/canvas-editor.css` (567 lines, 200 selectors for `esh/sce/cvs/fst/studio`) holds the base shell, rail, panels, bars and filmstrip.
- `C/editor-shell.css` (224 lines, 54 selectors) loads after it, so it **overrides** it. It holds the drop gap, the tools menu, message dismiss and the inspector. It restates light colours under `html[data-portal]` (comment on line 2).
- `C/lesson-library.css` (93 lines) covers `.llb-*`. `.dkd-*` (DeckDialog) and `.studio-library` rules live in `canvas-editor.css`/`editor-shell.css`.
- `components/slide-canvas-editor.css` covers the legacy block editor.
- `TemplateGallery.tsx` uses inline JS style objects.
- Page-level theming also comes from `styles/tokens.css` (1664 lines), `teacher-cozy.css`, `-polish.css`, `-paper-crayon.css` and `-rebuild.css`.
- Tokens: local aliases `--cvs-work/panel/line/text/muted/accent/accent-hover/accent-subtle/selection` (`canvas-editor.css:6-7`) and `--esh-line/muted/text/panel` map to `--s2l-ui-*` (ink, ink-soft, paper, rule, primary, primary-ink, primary-soft, cream) with hard-coded hex fallbacks.
- Raw hex counts in `canvas-editor.css`: `#fff` ×46, `#1f2937` ×41, `#6b7280` ×35, `#7c3aed` ×23, `#6d28d9` ×18, `#e5e7eb` ×15, plus `#b91c1c`, `#9a3412` (status colours). The selection colour `#00A1FF` is hard-coded in `CanvasEditor.tsx:~39`.

Visible weaknesses (inferred):
- **Radii:** the base is 8 px (24 uses) and 12 px (13), with 999, 6, 9, 7, 16, 10 and "12px 0 0 12px" in the mix. No radius scale.
- **Colours:** hex fallbacks repeated everywhere, alongside the local `--cvs-*` and `--esh-*` aliases. Both `canvas-editor.css` and `editor-shell.css` define status/danger colours separately. TemplateGallery ignores them (inline styles).
- **Too many surfaces:** the left "Kho slide" panel (3 modes), the ToolRail popover (5 pickers), the right inspector (4 tabs), the top "tools" dropdown, and the modals (TemplateGallery, DeckDialog, LessonLibrary). The same content is reachable several ways. "Thư viện", "Bài có sẵn", "Kho slide" and "Hướng dẫn SVG" are four labels for overlapping things, and the guide panel renders in two places.
- **Cramped top bar:** 9+ controls in one `.esh-top` with only media queries at 1100/1140/760/759/600 px. The tools label disappears below 1100 px.
- The ToolRail in `fill` mode is horizontal, 36 px buttons and 10 px labels (`sce-rail__label`) with no grouping or search. The popover pickers are unstyled `.sce-picker` stacks of text buttons, with no thumbnails.
- Context bar density (`barDensity`) hides things as the width shrinks. Footer rows mix the name input, notice, shortcut button and zoom on one line.
- **A11y:** a modal `role="dialog" aria-modal` shell contains non-modal side panels. Focus management is hand-rolled in four places (menus, keys, zoom, tools). Pointer-only drag (no keyboard alternative to place an item). The inline-style gallery has weak focus rings.
- The `.esh` layer is `position: fixed; inset: 0` and body scroll is locked.

## 6. Constraints a redesign must respect

- Element limits: `MAX_ELEMENTS = 60`, `STAGE 1280×720`, element sizes 8–2560, positions −1280…2560 (`clampBox`, `canvasModel:10-14`). Font size 8–200, stroke width 0–24, radius 0–200. Colours are `#RRGGBB` (`none` allowed for fill/stroke). Server field limits are not mirrored (`canvasTypes.ts:55` comment).
- IMAGE has exactly one of `asset_ref` / `photo_id`. WIDGET blocks must pass `isWidgetBlock`. VIDEO is a YouTube/Vimeo URL only.
- Slide limits: 100 slides, 50 operations per save (`buildOperations`), deck ≤ 1 MiB (`isDeckTooLarge`), 8 blocks per block slide. Slide clipboard 512 KiB.
- History: all edits go through `setSlides` with an optional merge key `"<slideId>:<key>"` (`CanvasSlideEditor.setCanvas`). Keys in use: `nudge:*`, `move:*`, `resize:*`, `text:<id>`, per-field patches, the title. Window 1200 ms, depth 100. A drop must be a single non-merged step (like `commands.duplicate`).
- Locks are session-only (`canvasEditorMemory.ts`, never serialised). Selection is editor-only (ids).
- Thumbnails: one render at a time during idle time, active slide first (`thumbnailQueue.ts`); the filmstrip must not be changed in a way that re-renders all tiles (`useSlideThumbnail`).
- Drag preview during dragging must stay React-free (`paint()` in `CanvasEditor`, "Task 22").
- konva is lazy-loaded (`React.lazy`, `P:46-51`), so new library pickers must not import konva eagerly (`canvasEditorMemory`, `deckInsert` and `slideClipboard` are konva-free by design).
- Busy/saving: `disabled` makes the editor inert (`beginImageImport` returns null while busy). Esc handling is layered (inner Escapes consume first, `EditorShell`).
- Zoom: 10–400 %, `stageWindow` draws only the visible part; hit testing and the pan layer disable the stage during hand mode.
- Test cost. Test files that reference chrome class names (`esh-`, `sce-`, `cvs-`, `fst-`, `studio-`): **9 real** — `C/__tests__/CanvasEditor`, `CanvasSlideEditor`, `CanvasSlideEditor.zoom`, `EditorShell`, `Filmstrip`, `Filmstrip.thumbnails`, `SelectionBar`, `ToolRail`, and `pages/__tests__/TeacherSlidesPage.canvas` + `.decks` (11 with the page tests). `TeacherRunVideoC` and `notifications/InboxPage` match only by accident. Many more tests pin `aria-label`s (ToolRail "Chữ/Ảnh/Hình/Video/Học liệu", "Kho slide hệ thống", "Hoàn tác", "Trình chiếu"). Total chrome test volume is about 3,000 lines. `__mocks__/react-konva.tsx` stands in for Konva, so new DnD handlers on DOM containers are testable, but Konva-level drops are not.

## Five biggest gaps (summary)

1. No panel → stage drag-and-drop for any library item (shapes, text, images, widgets, guide pictures, templates, layouts). No `draggable`, no payload, no drag preview, no drop position.
2. The drawing guide is a form that bulk-replaces whole block slides. There is no step/illustration browser and no per-step item to drag onto a free canvas.
3. Paste and drop of images are partial: no paste-at-cursor, no stage drop highlight or progress, and the element clipboard is in memory only (not cross-tab, not system clipboard, no `asset_ref` guard across lessons).
4. The pickers are unthumbnailed text-button stacks across 4 overlapping surfaces (rail popover, library panel, inspector, modals), with inconsistent labels and a top bar of 9+ controls.
5. Styling debt: two CSS files overriding each other, hex fallbacks, 8 different radii, inline-styled TemplateGallery, hand-rolled focus and menu code, and 9–11 test files that pin the chrome DOM.
