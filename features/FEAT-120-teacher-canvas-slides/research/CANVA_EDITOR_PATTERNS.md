# Canva-style editor patterns for FEAT-120 (side panel, drag-drop, uploads, copy, toolbars, filmstrip, chrome)

Scope: web research only, nothing in code touched. Complements `CANVA_MINIMAL_RESEARCH.md` (not repeated: snapping algorithm, shortcut table, tokens, fonts, perf).

## Evidence honesty (read first)
- canva.com/help, design-school and several third-party pages returned HTTP 403 to WebFetch. Most Canva facts below come from search-result summaries of those official pages, plus two pages I could actually read (NSW education transcript, canva.dev drag-and-drop example).
- Grades: [V] read directly from a fetched page; [S] search summary of an official/third-party page; [K] general product knowledge or my recommendation, NOT verified in a source. Items graded [K] must be checked by opening Canva itself before being treated as fact.
- Not found in any source: Canva's drag ghost visual, drop-position rules, size-on-drop, drop overlay text, paste-image sizing, paste offset amount. These are marked [K]/recommendation.

---------------------------------------------------------------------
## 1. Left panel (Elements / Uploads / Text / Brand / Templates)

Observed behaviour
1. A narrow rail of tabs sits at the left of the editor; clicking a tab opens a side panel beside the canvas; clicking again collapses it [S/K]. Canva's 2024 redesign made the panel a light, floating object panel that shows only the tabs relevant to the design type [S].
2. Elements tab: a search box at top, browse rows by type (graphics, photos, videos, shapes, lines, frames, charts, stickers, audio) each with "See all" [S]. Typing e.g. "stickers" or "illustrations" narrows to that type; a filter icon narrows by free/pro, static/animated, colour [S, third-party].
3. Adding an item: clicking it adds it to the page (official help: select an element to add it) [S]. Dragging it onto the page drops it where released; dragging media onto a Frame snaps it in, and if it does not snap, keep dragging over the frame [S]. For frames: select frame -> Replace (empty) / Replace image (filled) from the context menu is the reliable non-drag route; a wrong aspect ratio crops the image, double-click to reposition inside the frame [S].
4. Developer API shows Canva itself has two entry paths for library items: "drag to point" (drop at the pointer position) and "add at point/cursor" on click, plus a fallback if drag is unsupported; a drag config carries a preview image and its size [V canva.dev]. The page does not say what the ghost looks like or the drop size.
5. Locks block drops into locked frames/pages [S].

UI details: tab rail ~ icon + small label; panel ~ 300-360 px wide [K]; search pinned at top; rows scroll horizontally per category [K].

Edge cases: Pro/free filtering, locked frames, aspect-ratio crop, drag may need to be continued over a frame to snap.

Adaptation for us: single left rail (Lessons/Guides, Shapes & stickers, Text, Uploads). Click = add at slide centre (offset if centre occupied); drag = ghost at 60% opacity at the item's real on-slide size, drop centre under cursor, snap guides active during the drag, items inside an image slot (dashed frame) highlight the slot and fill it. Collapse panel on drop is optional; keep it open for repeated adds (guide steps).

Sources: https://www.canva.com/help/using-frames/ [S] · https://www.canva.com/help/add-elements/ [S] · https://www.canva.dev/docs/apps/feature-examples/drag-and-drop-image/ [V] · https://www.canva.com/en_in/help/glow-up/ [S] · https://www.canva.com/newsroom/news/glow-up/ [S]

---------------------------------------------------------------------
## 2. Uploads, drag from desktop, paste

Observed behaviour
1. Uploads tab has an "Upload files" button; files can also be dragged from the computer onto the Uploads tab / side panel [S]. Markdown help adds that dropping a .md file straight on the editor is supported, so drop-on-editor exists for at least some types [S]. Whether there is a full-screen drop overlay, and per-file progress UI: not confirmed by any source I could read.
2. Limits (official help via search summary): images JPEG/PNG/HEIC/HEIF/WebP under 50 MB, max 250 million pixels; video MOV/GIF/MP4/MPEG/MKV/WEBM up to 1 GB (4K downscaled to 1080p); audio up to 250 MB; PDF 300 MB; free storage 5 GB [S]. An older book says 25 MB for images, so treat as outdated [S].
3. Multiple files: allowed; large batches may error, and a third-party guide says one unparseable file can cancel the whole batch [S, weak]. Folder upload is not available on mobile [S].
4. Uploads appear as thumbnails in the tab; clicking or dragging them onto the page places them like library items [K]. Uploads are stored in the user's library (reusable on other pages) [K].
5. Paste: no Canva-specific documentation found for Ctrl+V of images/URL/text sizing. Canva's behaviour as I know it: pasting an image creates an element on the page (and adds to Uploads); pasted text becomes a text box [K]. Competitor notes: Figma places pasted objects at the cursor position or centres them in a larger frame [S]; Figma has no drag-from-desktop in some contexts (use Place Image) [S].

Adaptation for us (recommended, not Canva-verified)
- Whole editor is a drop target: on `dragenter` with `Files`, show a translucent overlay "Thả ảnh vào đây" over the stage; on drop, place images at the drop point (centre under cursor), scaled to fit max 60% slide width/height (never upscale), cascaded offset 24px for multiples.
- Ctrl+V: image from clipboard -> same placement at slide centre (or at last pointer position inside stage); text -> new text box; URL pointing to an image -> try image, else text box.
- Accept PNG/JPG/WebP/GIF/SVG; reject others with a per-file toast "Không hỗ trợ file .xyz"; limit e.g. 10 MB/file, 20 files/drop; one bad file must not cancel the others; one undo step per drop.
- Show per-file placeholder with progress ring on the canvas while uploading; the Uploads tab shows the same files with a spinner.

Sources: https://www.canva.com/help/upload-formats-requirements/ [S] · https://www.canva.com/help/upload-media/ [S] · https://www.canva.com/en_au/help/images-not-uploading/ [S] · https://updf.com/knowledge/canva-we-couldnt-upload-some-files/ [S, third party] · https://help.figma.com/hc/en-us/articles/4409078832791 [S]

---------------------------------------------------------------------
## 3. Copy, duplicate, paste

Observed behaviour (Canva)
- Ctrl/Cmd+C, +V copy/paste elements; works across pages (state, not DOM) [S].
- Alt/Option-drag creates a copy while the original stays [S].
- Ctrl+Alt+C / Ctrl+Alt+V copy and paste style (colour, transparency, filter on elements; some lists say text style) [S, sources disagree on scope].
- Paste position: one blog says an element pasted onto another page does not always land in the exact original position [S, weak]; the exact offset rule is not documented. Same-page paste in Canva is slightly offset [K].
- Right-click / "…" more menu: copy, paste, duplicate, delete confirmed [S]; Canva's menu also has layer order, group, lock, alt text, position items [K, not found in sources]. Menu opens from the floating toolbar and via Shift+F10 for keyboard users [S].
- Multi-select: Shift-click or marquee; group/ungroup, align/distribute appear in toolbar [K].

Competitor cross-check [S]: Figma pastes at cursor (or centred in a bigger frame); Alt-drag duplicates; Ctrl+D after an Alt-drag repeats the same offset (nice for rows of items); paste-in-place has its own shortcut.

Adaptation: paste on same slide = +20,+20 offset, repeated paste adds further +20; paste on another slide = same coordinates (identical place); Ctrl+D = +20 offset and repeat-offset memory (second Ctrl+D continues the vector from the last pair); Alt-drag duplicate with ghost; copy style (Ctrl+Alt+C/V) P2; right-click menu: Cut, Copy, Paste, Duplicate, Bring forward/Send back, Lock, Delete.

Sources: https://www.canva.com/help/copy-style/ [S] · https://www.alphr.com/canva-keyboard-shortcuts/ [S] · https://www.canva.com/en_gb/help/screen-reader-editor/ [S] · https://help.figma.com/hc/en-us/articles/4409078832791 [S] · https://forum.figma.com/suggest-a-feature-11/keyboard-shortcut-to-duplicate-in-place-without-offset-16726 [S]

---------------------------------------------------------------------
## 4. Toolbars

Observed behaviour
- Canva's 2024 redesign: a contextual "quick actions" toolbar suggests editing options for the selected element; fewer buttons, overflow into a "more" area; on mobile, a bar above the keyboard for font/colour/size and a floating toolbar for the wider menu [S, newsroom + press].
- Floating toolbar content by element [V, NSW transcript]:
  - Text: font + size (−/+ and dropdown), bold, italic, underline, alignment, lists, spacing; effects (shadow, outline, curve); "…" adds link, lock, translate.
  - Graphic: colour circles, crop, flip; "…" leads to Info (favourite, find similar).
  - Image: border, rounded corners, crop, Edit button opening side panel (Adjust, Magic Studio, Filters, Effects, Apps).
  - Any element: Transparency slider, Position (Arrange + Layers listing every element in stacking order, multi-select to move together).
  - Colour popover: colours used in the design, brand colours, colours from photos, "+" opens full picker with eyedropper and hex, gradients below.
- Order within a toolbar is roughly: element-specific controls first (colour/font/crop), then Effects/Animate, Position, then icons for lock/duplicate/delete at the right [K].
- Selection: corner handles scale, side handles resize (text width), rotate handle below the box, size/rotation label while dragging [K].

Adaptation: one contextual bar (top of canvas area, 44px) + small floating mini-bar (duplicate, lock, delete, "…") above selection that flips below if near the top; per type: text (font, size −/+, colour, B/I, align, spacing), image (replace, crop/fit, flip, radius, transparency), shape (fill, border, radius), multi (align, group, arrange). "Vị trí" popover with Arrange + Layers tabs (layers = list with eye/lock per row). Narrow widths: floating bar only, overflow into "…".

Sources: https://education.nsw.gov.au/teaching-and-learning/technology-for-learning/resources/professional-learning-resources/canva-for-education/canva-foundations/transcript-canva-editing-tools [V] · https://www.canva.com/newsroom/news/glow-up/ [S] · https://www.canva.com/en_in/help/glow-up/ [S] · https://www.canva.com/en_au/help/image-editor/ [S]

---------------------------------------------------------------------
## 5. Page navigation

Observed behaviour [S]
- Zoom: slider + clickable percentage box at bottom; menu offers Fit (whole page in view) and Fill (page width).
- Pages: thumbnails strip toggled at the bottom ("Show pages"); Grid view button at bottom right shows all pages; hover a page for "…" with add/duplicate/delete; drag to reorder.
- Notes: "Notes" button at lower left opens a text area per page; shown in Presenter view with upcoming slides.
- Present button (top right) with modes: full screen (default), Presenter view etc.; Esc exits.

Adaptation: bottom filmstrip 112px with + button between pages, hover "…" (Nhân đôi, Xoá), drag reorder with insertion line; Notes toggle bottom-left (optional); zoom % popover (Vừa khung, 50/75/100/150) bottom-right; "Trình chiếu" button top right, Esc exits.

Sources: https://www.canva.com/help/page-view-settings/ [S] · https://www.canva.com/en_au/help/use-page-tools/ [S] · https://www.canva.com/en_gb/help/presenting-designs/ [S]

---------------------------------------------------------------------
## 6. Visual language of the chrome (concrete, partly [K])
- Light, unframed panels on a grey workspace, white page with soft shadow; panels float with ~12px radius and 1px hairline or 0 4px 16px rgba(0,0,0,.08) shadow [K, 2024 redesign "floating object panel" confirmed [S]].
- Controls 32-36px high, 8px radius; icon-only buttons with tooltips on hover (~500ms delay) showing name + shortcut [K].
- One accent (purple/teal) for active tab/selection; selection outline 1-2px blue-ish with white round handles [K].
- Hover = subtle grey fill; active = accent tint; transitions 120-160ms ease-out; popovers fade+4px slide [K].
- Empty states: short sentence + one primary button; thumbnails with skeleton shimmer while loading [K].
- Polished = consistent 4/8px spacing, only 2-3 type sizes, single icon family and stroke, no borders where a shadow or fill does the job, never layout shift when selection changes.
These are observations of typical Canva UI from knowledge; verify against live Canva before copying exact numbers.

---------------------------------------------------------------------
## 7. Guided / step-by-step content and Elements search
- No Canva feature specifically offers a "drag step-by-step drawing steps into slide" library; search for it returned only teacher resources from Twinkl / We Are Teachers and slide-editor directed-drawing templates [S] (https://www.twinkl.com/resources/art-and-design-drawing/activities-and-worksheets-drawing-art-subjects-key-stage-1-year-1-year-2/easy-animals-to-draw-drawing-art-subjects-key-stage-1-year-1-year-2 , https://mrslearningbee.com/resource/animals-directed-drawing-templates). Common format: 6 numbered steps building from basic shapes to the animal.
- Closest Canva analogues: Elements search by keyword with category rows and "See all"; templates as whole pages added individually or "apply all pages" [S]; Magic-type AI helpers in the side panel [S]. Our drag-in step library is therefore our own design, modelled on Elements: search box, category chips (Động vật, Hình khối, Quả...), each card = one drawing guide (thumbnail of the final drawing), click/drag inserts a group of N step images in a row (or one step per slide), all ungrouped/editable.

---------------------------------------------------------------------
## Prioritised interaction rules to adopt (each testable)
1. Clicking a library item adds it centred on the current slide at its natural size (max 50% of slide width), selected, with the panel staying open.
2. Dragging a library item shows a ghost at the item's drop size; releasing places its centre under the cursor and selects it.
3. During any drag (including from the panel) snap guides appear within 5 screen px of slide centre/edges/other elements.
4. Dropping an image/sticker over an image slot highlights the slot (accent border) and fills it in cover mode on release; elsewhere it is a free element.
5. Dragging files from the desktop anywhere over the editor shows a "Thả ảnh vào đây" overlay; releasing places images at the drop point, one undo step.
6. Dropping several files places them in a cascade (+24px) and a bad file shows a toast naming it without cancelling the rest.
7. Files > limit (10 MB) or non-image types are rejected before upload with a Vietnamese message.
8. Ctrl+V with an image in the clipboard inserts it centred and scaled to fit 60% of the slide; with text inserts a text box; works with focus on the stage and not in inputs.
9. Ctrl+C then Ctrl+V on the same slide pastes at +20/+20, repeated pastes continue the offset; on another slide pastes at identical coordinates.
10. Ctrl+D duplicates with +20 offset; Alt-drag leaves a copy at the origin and drags the original.
11. Multi-selection (Shift-click, marquee) shows one bounding box, a toolbar with Align/Group/Arrange, and copy/delete apply to all.
12. Selecting any element shows a contextual top bar whose controls depend on type, with no layout shift, plus a floating mini bar (duplicate, lock, delete, …) that stays inside the viewport.
13. Right-click on an element selects it first and opens a menu: Copy, Paste, Duplicate, Bring forward, Send backward, Lock, Delete; Esc closes it.
14. Filmstrip supports + add, hover "…" (duplicate, delete) and drag-reorder with an insertion marker; thumbnails refresh within 300 ms of a committed change.
15. Zoom % popover offers Fit/50/75/100/150, Ctrl+wheel zooms around the cursor, and Fit is the default on open.

## Do NOT copy for a young-children's classroom
- Pro/free upsell badges, crown icons, ad-like "Try Canva Pro" prompts.
- Open-ended stock search that can return unvetted photos; keep a curated, kid-safe library only.
- AI generation/Magic features that produce uncontrolled imagery.
- Tiny icon-only controls (<32px) with hover-only tooltips; teachers use touch boards, so keep 40px targets and visible labels for core actions.
- Dense menus/overflow "…" for key actions (lock, duplicate); no hidden power-user gestures as only path.
- Share/collaboration/comment chrome and external links to sign in or buy.
- Silent auto-replace of the whole deck by templates; always confirm and keep undo.
- Brand-kit / animation / effects tabs (animate, glow) that clutter a drawing-guide workflow.
