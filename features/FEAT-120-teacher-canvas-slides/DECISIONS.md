# FEAT-120 decisions

## Phase 6 — 2026-12-22

Owner decisions D1–D10 are the plan's recommended answers (plan status line: "owner decisions D1-D10 = the plan's recommended answers").

- D1 Approve the plan: approved ("Plan revision 4", Tasks 28–35).
- D2 Light editor inside the dark portal; no dark editor theme. Every colour is restated under `html[data-portal]`, tested with computed tokens.
- D3 Panel 320px, open by default, collapses to a 64px rail.
- D4 Guide step drop is (a): picture, rings and numbered text as 3–8 ordinary elements placed together. The whole set ("Cả bộ N bước") is offered as one action; rings stay editable and are aligned only until moved.
- D5 Dropping a picture on an image slot removes the dashed slot rectangle and its hint text.
- D6 Upload limits stay at the server contract (JPEG, PNG, WebP; 20 MiB; 5 images per drop); no GIF or SVG.
- D7 Pasting elements with `asset_ref` images into another lesson refuses the whole paste; `photo_id` images paste.
- D8 Out of scope: image URL or `text/html` paste, stock or Pro-like image search. Dragging a slide card (lesson, layout, template) onto the filmstrip is in scope; dragging whole lessons to the stage is not.
- D9 Layers: lock only, no hide (no `hidden` field in the contract). Lock and selection stay session-only.
- D10 The drag ghost, drop size rules, overlay text and paste offsets are our own design [K], not copied from Canva; matching Canva exactly needs a comparison against live Canva.

Rulings made while implementing:
- One label table: panel title "Thêm vào slide" and tab names from `PANEL_TABS`. "Kho slide", "Bài có sẵn", "Hướng dẫn SVG" and "Thư viện" are never visible labels. The template gallery's library card uses the panel tab name "Bài mẫu & bố cục" and its deck card is "Cả bộ slide"; the deck dialog keeps "Bài học có sẵn" (a different phrase, not on the retired list).
- Kid-classroom list is enforced by tests over the panel tabs, bars, mini bar, zoom row, shortcuts popover, gallery and the page: no Pro, Premium, Nâng cấp, Chia sẻ, Bình luận, AI tạo ảnh or stock search wording.
- Tab order is top bar → panel → context bar → stage → filmstrip. The plan wrote stage before context bar, but the context bar is drawn above the stage, so reading order follows the screen.
- Panel items use `touch-action: pan-y`, not `none`. A finger scrolls the panel; after a 150ms hold the drag engine cancels the touchmove and the drag runs. A quick swipe stays a scroll.
- Reduced motion is CSS only, with `!important`, so no selector weight can keep a transition. All chrome motion is at most 140ms (`--ed-dur`); drag has no motion.
- Tooltips replace native `title` on chrome buttons. A disabled close button keeps `title="Đang lưu…"` because a disabled button gets no tooltip.
- Keyboard shortcuts live only in `shortcutMap.ts`; Shift+F10 and the context-menu key now go through it too.
- Locks stay session-only, so lock changes make no history entry; duplicate and delete each make one.
- The portal restating gap found by the computed-token test (`.ed-filmstrip-gap-add`) is fixed with a `html[data-portal]` rule.

## Phase 5 follow-through — 2026-12-21

- Keep the Sketch2Life visual identity and the existing full-screen editor, contextual controls and filmstrip. Use the library as the entry point for six prewritten topics while retaining the Phase 4 topic form. The library uses the existing snapshot queue and editable canvas elements.
- Use the same insertion and history path for library slides and clipboard slides. Validate a versioned same-origin clipboard payload, remap IDs and keep the existing slide, operation and payload limits. Refuse cross-occurrence pastes containing occurrence-scoped uploaded images because the current backend validates their source scope.
- Reserve the filmstrip clipboard for whole-slide copies. On the canvas, native clipboard events distinguish internal element copies, external text and image files. Image data takes the existing upload path. File batches commit one history entry and cap at five files. Using the toolbar during an upload does not overwrite intervening slide edits.
- Retain the Phase 5 wheel animation batching. Persist the latest view even when the slide changes before the pending render frame. Keep Konva text wrapped at Vietnamese word boundaries where possible.

## Single editor and image alignment — 2026-12-21

The occurrence picker and presentation creation form are the setup route. An existing presentation uses one full-screen studio for both slide types. The inspector preserves the existing actions and the filmstrip remains the navigation surface. Returning to the session list uses the draft confirmation and preserves local slide edits.

Keep PHOTO marks in normalized source coordinates. The browser scales the SVG from actual image dimensions with centered contain fitting, independent of how the presentation sizes the outer frame.

## Audit follow-up — 2026-12-21

- Keep the lesson-deck and library buttons in the insertion toolbar. The studio library and filmstrip remain available.
- Associate each image import with its original slide. A completed batch appends to that slide's latest canvas and records one undo step even if the teacher switched slides. Save waits for the import to complete.
- Keep a stale-save slide snapshot in local storage and offer explicit recovery. The recovery message identifies the version mismatch before the teacher reapplies the snapshot.
- Keep teacher notes in the presentation's notes field and align them with the selected library slides. Observation slides use editor photo slots. Illustrations for the drawing steps use editable canvas shapes.
