# Canva-minimal slide editor: research brief (FEAT-120)

Scope: web research only, no code touched. Audience: agents doing the 1-2 day pass on the react-konva 16:9 editor (1280x720 stage) for non-technical Vietnamese kindergarten/early-primary drawing teachers.
Evidence grades: [V] verified in a fetched primary doc or by me directly, [S] search snippet / third-party, [K] general knowledge or my recommendation (not verified in a source).

---------------------------------------------------------------------
## 0. Summary (opinionated)

1. The Canva feel = one quiet left panel, one contextual top bar, almost no chrome on the canvas, templates as the entry point. Not feature count.
2. Teachers never face a blank slide. First run = "Bai hoc co san" (ready lesson deck), one click.
3. Ready decks are plain editable element lists generated from a JSON recipe plus a 3-field form. No locked placeholders, no special node types.
4. Core "free editing": snap guides, shift/marquee multi-select, Alt-drag/Ctrl+D duplicate, arrow nudge, copy/paste across slides, undo/redo, click-to-type text. Skip rulers, grids, eyedropper, equal-spacing guides in v1.
5. Perf: static bg layer + content layer + overlay layer, `listening(false)` aggressively, thumbnails as small snapshots invalidated on commit (never on drag).
6. Fonts: Be Vietnam Pro (body/UI), Baloo 2 (headings), Nunito, Patrick Hand/Mali (handwriting). Avoid Fredoka, Comic Neue, Chewy, Sniglet, Bubblegum Sans, Caveat: no Vietnamese subset [V, 4.4].

---------------------------------------------------------------------
## 1. Why Canva feels simple

### 1.1 Layout anatomy [S/K]
```
+--------------------------------------------------------------------------+
| top bar: logo | File | Resize | undo redo | title | Share/Present        |
+------+-------------------------------------------------------------------+
| rail | contextual toolbar (changes with selection: font, size, colour,   |
| tabs | B I U, align, spacing, effects, position, lock, duplicate, trash) |
|      +--------------------------------------------+----------------------+
| side |                                            |                      |
| panel|            canvas (page on grey)           |  (no right panel by  |
| (260)|     floating mini toolbar over selection   |   default)           |
|      |                                            |                      |
+------+--------------------------------------------+----------------------+
| notes | page strip (thumbnails, + add page)  |  zoom slider / fit        |
+--------------------------------------------------------------------------+
```
- Left rail tabs (Templates, Elements, Text, Brand, Uploads, Tools); one panel open at a time, collapsible. Click inserts at centre; drag drops where released.
- Top contextual toolbar changes with selection (nothing = page background; text = font/size/colour/format; image = crop/flip; shape = fill/border/radius). This is the main simplicity trick: one place, always relevant, no inspector forms.
- Floating mini toolbar near the selection: duplicate, lock, delete, "...".
- Page strip at the bottom; zoom % + fit at bottom right.

### 1.2 Template application [S via Canva help pages]
- Pick one template page = add only that page; "Apply all pages" = add the whole coordinated set. Adding the full template replaces existing pages in the design (tutorials warn to back up).
- Brand kit colours/themes/text styles each have "Apply to all pages" (enabled only when the design has >1 page).
- Canva AI "Make it on brand" restyles an existing deck, keeping structure.
- Magic-style flows (Magic Design, brand-template autofill): user gives a topic/content, tool pours it into a pre-designed structure. The "Magic Switch" wording was not confirmed in my search; treat as [K].

### 1.3 Copy / do not copy
Copy: contextual top bar, floating mini bar, template-first start, "add this page" vs "add all pages", one global style choice that restyles all pages.
Do not copy: AI generation, brand-kit uploads, 30 top-level tabs, comments/collab.
Our app page already has a dark sidebar, so the editor gets ONE narrow tool rail (existing Text/Picture/Shape/Video/Learning material) plus "Bai hoc co san" (Templates) first.

Sources:
- https://www.canva.com/design-school/resources/using-and-customizing-templates
- https://www.canva.com/help/apply-brand-kit-colors/
- https://www.canva.com/help/apply-brand-kit-text-styles/
- https://www.canva.com/help/create-on-brand-designs/
- https://t4l.schools.nsw.gov.au/resources/professional-learning-resources/canva-for-education/canva-foundations/design-with-templates-and-styles.html

---------------------------------------------------------------------
## 2. Interaction details: essential vs skip

Effort: S < 1h, M 1-3h, L 3h+ for an agent who knows the codebase.

| # | Feature | v1? | Effort | Konva implementation note |
|---|---------|-----|--------|---------------------------|
| 1 | Snap to elements + slide centre/edges | YES (verify existing) | S-M | Official pattern [V]: collect stops (start/centre/end of stage and every other node via `getClientRect()`), compare with dragged node's edges, threshold 5px (use 5/zoom), set `absolutePosition = guide + offset`; guides = dashed `Konva.Line` (`rgb(0,161,255)`, dash [4,6], `listening(false)`), cleared on dragend |
| 2 | Equal-spacing guides | SKIP (P2) | M | Pairwise gap search; low value on 6-10 element slides |
| 3 | Multi-select: shift-click, marquee on empty area | YES | M | Selection = array of ids; `Transformer.nodes([...])`; marquee = Rect on overlay layer, test with `Konva.Util.haveIntersection(rect, node.getClientRect())` |
| 4 | Group / ungroup | P2 | M | Model-level group; templates stay flat so rarely needed |
| 5 | Align (6 modes) | YES | S | Maths on bounding boxes; "align to page" for single, to each other for 2+; distribute P1 |
| 6 | Lock | YES | S | `locked` flag: `draggable(false)`, excluded from Transformer, padlock badge |
| 7 | Layer order | YES via Arrange menu (forward/back/front/back-most) | S | Array reorder; layers panel = P2 |
| 8 | Right-click menu | P1 | M | Mirrors floating bar; suppress browser menu on stage container |
| 9 | Alt-drag duplicate | P1 | S-M | On dragstart with `evt.altKey`: clone left at origin, original keeps dragging. Ctrl+D covers the need first |
| 10 | Copy/paste incl. between slides | YES | M | In-memory clipboard of element JSON, new ids, +16px offset per repeat; works across slides because it is state |
| 11 | Arrow-key nudge | YES | S | 1px, Shift 10px [S]; ignore while text editing; one undo entry per key burst |
| 12 | Text click-to-type | YES | M | Double-click opens positioned `<textarea>` overlay matching font/size/rotation/scale (Konva "editable text" pattern); Esc/blur commits |
| 13 | Text auto-grow | YES | M | Fixed width, height auto from measure; corner handle scales font size, side handle changes width |
| 14 | Presets Heading / Subheading / Body | YES | S | 3 buttons in Text tab using tokens (4.1) |
| 15 | Font pairing | YES, fixed set of 4 | S | No 50-font picker |
| 16 | Document colours row | P1 | S | Unique fills on slide, first 8 swatches above preset palette |
| 17 | Eyedropper | SKIP | M | Chromium-only `EyeDropper` API |
| 18 | Opacity | YES | S | 0-100 slider popover |
| 19 | Corner radius | YES (rect, image) | S | Rect `cornerRadius`; image via `clipFunc` |
| 20 | Image fit / fill; free crop | Fit/Fill YES; crop P1 | M | Store `crop` in source px (Konva Image `crop`); Fill = cover centred |
| 21 | Replace image | YES | S | Keep id/box, swap src, recompute crop |
| 22 | Flip H/V | YES | S | `scaleX = -scaleX` with offset fix |
| 23 | Background colour/image | YES | S | Per-slide bg rect at bottom; "apply to all slides" checkbox |
| 24 | Zoom / fit / pan | Fit, +/-, ctrl+wheel YES; space-pan P1 | M | Scale the Stage; logical 1280x720 stays |
| 25 | Shortcuts | YES | S | Central hotkey map, disabled while input focused |
| 26 | Drag-reorder pages | YES | M | Pointer/HTML5 DnD on the rail (DOM, not Konva); drop indicator |
| 27 | Duplicate page | YES | S | Deep clone, new ids, insert after |
| 28 | Grid / rulers | SKIP | M-L | Snap guides suffice; rulers confuse non-technical users |

### Shortcut set (v1) [K, matches Canva conventions S]
Ctrl/Cmd+Z undo; Ctrl+Shift+Z / Ctrl+Y redo; Ctrl+C/X/V; Ctrl+D duplicate; Delete/Backspace; Ctrl+A; Esc deselect; arrows 1px, Shift+arrows 10px; Ctrl+] / Ctrl+[ forward/back; Ctrl+Alt+] / [ front/back; Ctrl+= / Ctrl+- zoom; Ctrl+0 fit; Space+drag pan; Alt+drag duplicate. Show a "Phim tat" popover, max 10 rows.

Must-haves for v1: 1, 3, 5, 6, 7, 10-15, 18-23, 24 (fit/zoom), 25-27 plus existing undo/redo. Skip: 2, 4, 17, 28, layers panel.

Sources:
- https://konvajs.org/docs/sandbox/Objects_Snapping.html [V]
- https://konvajs.org/docs/sandbox/Editable_Text.html [K, not fetched]
- https://konvajs.org/docs/select_and_transform/Basic_demo.html [K]
- https://www.canva.com/help/canva-keyboard-shortcuts/ and https://www.skillademia.com/shortcuts/canva-shortcuts/ [S; third-party sheets disagree on some keys]

---------------------------------------------------------------------
## 3. One-click lesson decks

### 3.1 Competitor pattern [S/K]
Canva: template gallery then "Apply all pages"; brand-template autofill for teams. Gamma/Pitch/Slides AI: topic or prompt, outline, theme, then an ordinary editable deck. Common: a tiny pre-step, a preview, then everything is plain content. I did not fetch Gamma/Pitch docs; verify onboarding screenshots if needed.

### 3.2 Recommended form (smallest viable)
Dialog "Tao bai hoc tu mau". Left: 3 deck cards with filmstrip; right: form.

| Field | Type | Default | Notes |
|-------|------|---------|-------|
| Ten bai ve (topic, e.g. "con meo") | text, required | placeholder "con meo"; Enter submits | Fills title, step titles, questions |
| Mau chu de (colour theme) | 5 swatches | warm yellow | Swaps theme tokens |
| Them vao | radio: "Cuoi bai" / "Thay the bai hien tai" | add to end | Replace shows undo toast |
| Do tuoi (age 3-4 / 4-5 / 5-6) | optional segmented | 4-5 | Only +2 font size for 3-4, 4 vs 6 steps; cut if short on time |

Preview: thumbnails of generated slides, debounced 250ms, same renderer at ~0.2 scale. Primary button "Them 8 trang". If the deck is empty, default to replace silently. Do NOT ask for grade, long description, language or images.

### 3.3 Keeping everything editable
- Recipe = JSON array of slides of plain element specs in the editor's own saved schema; instantiate by replacing `{topic}` tokens, fresh ids, theme tokens applied. No placeholder node type, no locking, no link back to the deck.
- Image slots = dashed rounded Rect + icon "Bam de chon anh"; click opens the picture picker then swaps in an image node in Fill mode. Deleting the slot is fine.
- Text boxes auto-grow; line-height >= 1.3 for Vietnamese stacked diacritics.
- Whole insertion = one undo step.
- Use existing "Learning material" tool to drop real step images; the deck is a skeleton.

### 3.4 Three starter decks (1280x720, margins 64px, safe area 1152x592; title at 64,48; body y 150-660)

**A. "Ve theo tung buoc" (8 slides)**
1. Tieu de: coloured background, title "Hom nay chung ta ve {topic}" 72px, image slot 480x360 right, small subtitle.
2. Quan sat: title; image slot left 560x420; right 3 short bullets (hinh dang, mau sac, bo phan).
3. Cac bo phan: 2x2 rounded cards, each with small image slot + label text (Dau, Than, Duoi, Chan).
4. Buoc 1: numbered chip (circle 64), title "Buoc 1: ...", image slot 640x440 right, 2-line instruction left.
5. Buoc 2: same layout.
6. Buoc 3: same layout.
7. To mau: 6 circle colour swatches along the bottom, image slot centre.
8. Hoan thanh: "Gioi lam!", stars, "{Topic} cua con rat dep", row of 3 square image slots.

**B. "Quan sat va goi ten" (7 slides)**
1. Tieu de.
2. Nhin xem: image slot 720x440, question "Con thay gi?".
3. Hinh va mau: 3 columns, each shape (circle/triangle/square) + label.
4. Bo phan: image with 4 line callouts + label boxes (plain line/text nodes).
5. Tu moi: 3 vocabulary cards (image slot, word 48px, small pronunciation line).
6. Cau hoi: 3 large question bubbles.
7. An toan khi ve: 3 icon+text rows (cam but dung cach, ngoi thang, nhat but).

**C. "On tap vui" (6 slides)**
1. Tieu de "On tap: {topic}".
2. Nho lai: 4 numbered chips with short prompts.
3. Ai nhanh hon?: 2 large question cards side by side.
4. Ve lai: big dashed frame 1000x480 "Con hay ve {topic}".
5. Tu moi nho lai: word cards.
6. Khen thuong: big star, "Con lam rat tot!", 3 sticker shapes.

Sources: Canva pages in section 1; https://gamma.app and https://pitch.com (not fetched) [K].

---------------------------------------------------------------------
## 4. Minimal visual style

### 4.1 Tokens (editor surface light inside a dark app)
```
--surface-edit: #F4F5F7  workspace grey      --panel: #FFFFFF
--line:         #E5E7EB  1px hairlines       --text: #1F2937  muted #6B7280
--accent:       #7C3AED (or app brand) hover #6D28D9 subtle #EEE8FD
--selection:    #00A1FF  handles + snap guides (Konva sample colour)
Radii:   controls 8, cards 12, thumbnails 6, pills 999
Shadows: toolbar 0 1px 2px rgba(0,0,0,.06), 0 4px 14px rgba(0,0,0,.08)
         floating bar 0 6px 20px rgba(15,23,42,.18)
Spacing: 4pt scale (4 8 12 16 24); toolbar 48; panel 280; page strip 112
UI type: Be Vietnam Pro 13/18 medium; panel titles 14/20 semibold; max 3 UI sizes
Icons:   Lucide outline 20px, stroke 1.75, 11px label under rail icons
Targets: >= 36px; focus ring 2px accent
```
Slide type scale (1280x720): Heading 64/1.15 bold; Subheading 40/1.2 semibold; Body 28/1.35; Caption 20/1.3; min 24 for classroom projection.
Default swatches: #FFD54F, #FF9F43, #FF6B6B, #F78FB3, #A78BFA, #4DA3FF, #2EC4B6, #6BCB77, #8D6E63, #1F2937, #9CA3AF, #FFFFFF.
Deck theme tokens: bg, surface, primary, accent, text.

### 4.2 Wireframe (1280 page, ~220px dark app sidebar, editor ~1060 wide)
```
|dark|  EDITOR ~1060 x 760                                                    |
|side|+----+--------------------------------------------------------------+   |
|bar ||Rail| [Contextual toolbar 48px]        undo redo | -  75%  + | Fit   |   |
|    ||64  +-----------+--------------------------------------------------+   |
|    ||Tpl ||  Panel    |  grey workspace                                  |   |
|    ||Txt ||  260,      |     +---------------------------+                |   |
|    ||Pic ||  collapsi- |     |        SLIDE 16:9         |  floating bar  |   |
|    ||Shp ||  ble       |     |  [dup][lock][trash][...]  |  above select  |   |
|    ||Vid ||            |     +---------------------------+                |   |
|    ||Learn|           |                                                  |   |
|    |+----+-----------+--------------------------------------------------+   |
|    || page strip: [1][2][3][4][5][+]  drag reorder; hover: dup / delete    |   |
```
Slide area with panel open ~ 1060-64-260 = 736px wide, scale ~0.57; collapsed ~996px, scale ~0.77. Close the panel after an insert for a calm canvas (click the active rail icon to toggle).
Contextual toolbar:
- none: background colour | "Ap dung tat ca" | layout.
- text: font (4) | size -/+ | colour | B I | align | spacing | opacity | arrange | lock.
- image: replace | crop/fit-fill | flip | radius | opacity | arrange.
- shape: fill | border | radius | opacity | arrange.
- multi: align | distribute | arrange.

### 4.3 Light/dark
Keep the editor surface light always (slides are light artefacts, WYSIWYG for projection/print). Avoid a big white panel flush against the dark sidebar: wrap the editor in a rounded 12px container with 12px margin and 1px line. No dark editor in v1.

### 4.4 Fonts with Vietnamese support
I queried the Google Fonts CSS API with a Chrome user agent and looked for a `/* vietnamese */` subset [V, checked today]:
- HAS Vietnamese: Be Vietnam Pro, Nunito, Quicksand, Baloo 2, Baloo Bhai 2, Patrick Hand, Itim, Mali, Pacifico, Playpen Sans, Lexend.
- NO Vietnamese subset: Fredoka, Comic Neue, Chewy, Bubblegum Sans, Sniglet, Caveat. Do not offer them; diacritics fall back to another font or break.
Recommended 4: Be Vietnam Pro (body/UI), Baloo 2 (rounded headings), Nunito (soft alt body), Patrick Hand or Mali (handwriting accent). Pair Baloo 2 Bold headings + Be Vietnam Pro body.
Offline: self-host woff2 via `@fontsource/*` (Latin + Vietnamese subsets). Canvas text does not re-render when fonts arrive: `await document.fonts.load('700 32px "Baloo 2"', 'Ấ ệ ữ')` before first draw and redraw layers on `document.fonts.ready`. Fallback stack: 'Be Vietnam Pro','Segoe UI','Roboto','Noto Sans',sans-serif.
Test string: "Hôm nay chúng ta vẽ con mèo ấ ệ ữ ở Ợ Ắ Ằ Ẳ Ẵ Ặ".

Sources:
- https://fonts.googleapis.com/css2?family=Nunito (and the other families; per-family subset check) [V]
- https://fontsource.org/fonts/be-vietnam-pro/about [S]
- https://madegooddesigns.com/?p=193041 [S]

---------------------------------------------------------------------
## 5. Konva performance

### 5.1 Official tips [V: Konva "All Performance Tips"]
- Few layers (each = 2 canvases; Konva warns above 5). Plan: bg layer (static, `listening(false)`), content layer, overlay layer (Transformer, guides, marquee).
- `listening(false)` on layers/shapes without events (bg, guides, locked items).
- `node.cache()` for complex shapes/groups; `clearCache()` when not visible (cache counts toward canvas memory). Do not cache simple text/rects you move often.
- `perfectDrawEnabled(false)` for shapes with fill + stroke + opacity.
- Hit detection is skipped during drag by default (`Konva.hitOnDragEnabled`); optionally move the dragged node to its own layer on dragstart and back on dragend.
- `visible(false)` for off-screen nodes (not needed for one slide).
- `Konva.pixelRatio = 1` helps slow retina; for the editor cap `Math.min(devicePixelRatio, 2)`.

### 5.2 Applied to our editor [K unless marked]
- No React state updates in `dragmove`: mutate Konva nodes and guides imperatively (the snap sample does this [V]), commit to state and undo on `dragend`/`transformend`.
- `batchDraw()` not `draw()`.
- `React.memo` element components keyed by id + element identity, immutable updates; keep selection out of element props; Transformer separate.
- Hit-graph cost applies per pointer event; off for non-interactive nodes.
- Image cache `Map<src, Promise<HTMLImageElement>>` with `img.decode()`, shared by editor and thumbnails; downscale uploads to max 2048px long side on insert, keep original reference for export.
- Do not re-measure text each frame; ensure fonts loaded first.
- Zoom via `stage.scale` + viewport-sized stage, never a giant stage.

### 5.3 Thumbnail rail
1. Recommended: snapshot. Render slide in a hidden 1280x720 Stage and `toDataURL`/`toBlob` with `pixelRatio` 0.14-0.25 (default is 1; ratio 2 doubles output, so <1 downsizes [V/S]); jpeg quality .7. ~180px wide thumb = pixelRatio ~0.14. Prefer `toBlob` + `URL.createObjectURL` to avoid large base64 strings [S], revoke old URLs.
2. Avoid a live Konva stage per thumbnail beyond ~5 slides (2 canvases each).
Invalidation: mark dirty on committed change only (Konva's own preview sample refreshes on dragend, not dragmove [S]); regenerate lazily with 200-300ms debounce via `requestIdleCallback`, active slide first, then visible thumbs (IntersectionObserver); cache key `slideId + revision`. Re-queue when an image finishes decoding (blank-image risk). Inserting 8 deck slides must not block: thumbs after idle. Virtualise the rail only above ~40 slides.

### 5.4 Undo/redo
Immutable snapshots with structural sharing (replace only changed slide/element), cap ~100, coalesce typing and nudge bursts [K].

### 5.5 Measure
Dev FPS overlay during drag with 50-60 elements. Targets (mine, not measured): 55-60fps, <30ms per thumbnail at ~0.2 ratio. I found no authoritative published Konva thumbnail timings; measure locally before tuning.

Sources:
- https://konvajs.org/docs/performance/All_Performance_Tips.html [V]
- https://konvajs.org/docs/data_and_serialization/High-Quality-Export.html [S]
- https://konvajs.org/docs/sandbox/Stage_Preview.html [S]
- https://konvajs.org/docs/sandbox/Objects_Snapping.html [V]
- https://konvajs.org/docs/posts/canvas-export-image.html [S]

---------------------------------------------------------------------
## 6. Prioritised build list (1-2 days, agents)

### P0 (day 1)
1. Template-first start: "Bai hoc co san" first rail tab and empty-state cards. Test: empty deck shows 3 cards; clicking deck A inserts 8 slides in one undo step.
2. Deck recipe engine + 3 decks (3.4) + dialog (topic, colour, add/replace) with live preview. Test: topic "con meo" appears in title/step titles/questions with correct diacritics; every element selectable/movable/deletable; replace is undoable.
3. Contextual top toolbar (none/text/image/shape/multi). Test: each selection type shows only relevant controls, no layout shift.
4. Text: click-to-type overlay, auto-grow, Heading/Sub/Body presets, 4 self-hosted Vietnamese fonts, redraw on fonts ready. Test: "ấ ệ ữ" renders on canvas and thumbnail; Esc commits.
5. Selection basics: shift-click, marquee, arrow nudge, copy/paste/Ctrl+D across slides, delete, lock, arrange. Test: copy on slide 2, paste on slide 5 keeps size and offsets position; locked item cannot be dragged.
6. Snap guides verified (5/zoom px; centre, edges, other elements) on overlay layer, no state commit during drag. Test: guide visible at slide centre; 20 elements drag smoothly.
7. Thumbnail rail from snapshots with revision cache; drag-reorder; duplicate/delete page. Test: editing slide 3 updates only thumb 3 within ~300ms of commit; reorder persists.
8. Style tokens (4.1) on rail, toolbar, panel, floating bar; Fit zoom default.

### P1 (day 2)
9. Image fit/fill, replace, flip, radius, opacity, click-to-fill slots. Test: replace keeps box; fill covers without distortion.
10. Align/distribute; align-to-page. Test: aligning 3 items to centre gives identical centre x.
11. Right-click menu; Alt-drag duplicate; shortcuts popover. Test: Alt-drag leaves copy at origin.
12. Slide background colour/image + "apply to all slides"; document colours row. Test: theme swatch recolours bg/accent only on inserted slides.
13. Zoom: ctrl+wheel, +/-, Fit, Space-pan. Test: snap threshold stays 5 screen px at 200%.
14. Perf pass: layer split, `listening(false)` audit, image cache/downscale, `perfectDrawEnabled(false)`. Test: 60 elements, drag >= 55fps on dev machine; <= 3 layers.

### P2 (later / skip)
Group/ungroup, equal-spacing guides, layers panel, eyedropper, free crop, text combos, rulers/grid (skip), age variants, "apply theme to all slides" after insertion.

### Risks
- Vietnamese stacked diacritics clip with line-height < 1.2 or fixed text height: use >= 1.3, test "Ắ Ằ Ẳ Ẵ Ặ".
- Replace-mode deck insertion is destructive: always undoable.
- Snap sample assumes top-left origin; rotated/scaled nodes need `getClientRect()` offsets (the sample's `offset` handles it).
- Remote font loading fails offline: self-host.
