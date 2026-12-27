# FEAT-119 — Teacher edits a lesson slide directly on the slide

## 1. Owner's request (2026-12-20, in chat)
The slide editor makes teachers scroll down to forms and type `a | b` lines. Let them edit on the slide itself,
with undo, and keep their work if they leave.

## 2. Today
Preview on top; four tabs under it (Nội dung, Hình ảnh, Hướng dẫn, SVG). "Nội dung" is a form: title, layout select,
body, one textarea per block, add-block dropdown.

## 3. Changes (web only; no contract or backend change)
A. The draft preview becomes an editable canvas (`SlideCanvasEditor`): title, text, bullets, safety notes, vocabulary
   rows (two fields) and question rows (two fields) are edited in place. Enter adds an item, Backspace on an empty
   item removes it. Block up / down / delete appear on hover or focus. An add bar under the slide replaces the dropdown.
   Photo, clip and drawing blocks stay as the shared view; the layout select is removed (the layout is kept as is).
B. Undo / redo for slide edits (text, blocks, order, add / duplicate / delete slide): buttons and Ctrl+Z, Ctrl+Shift+Z,
   Ctrl+Y. Typing in one field merges into one step. Staged picture changes are not part of undo.
C. Local autosave: after 1.5 s idle the unsaved slides are kept in the browser (per lesson, per revision). On return
   the page offers "Khôi phục" or "Bỏ".
D. "Hình ảnh" stays a tab; a button on the canvas opens it.

## 4. Decisions
- Autosave is local, not to the server: every save is a new server revision and a document holds at most 50
  (`MAX_REVISIONS_PER_DOCUMENT`). "Lưu bản nháp mới" still saves to the server.
- Plain auto-growing textareas, not contentEditable: Vietnamese IME and the caret stay correct. No new dependency.

## 5. Acceptance
1. Click a title, bullet, vocabulary or question text on the slide and type: the draft changes, no form scroll.
2. Undo and redo restore text, block order, added and deleted slides; the save button follows the real diff.
3. Reload with unsaved edits: the restore banner appears; restore brings them back; saved work clears it.
4. Ready preview and full-screen presenter stay read-only. Parent app and backend untouched.
5. Web tests, typecheck and the UI copy check pass.
