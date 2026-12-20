# FEAT-119 status

- 2026-12-20: plan revision 1 APPROVED. Code done in the working tree; nothing committed or pushed.

## Done
- `SlideCanvasEditor` (apps/web/src/modules/teacher/components): the draft preview is the editor. Title, text, bullets, safety,
  vocabulary rows, question rows edited in place; Enter / Backspace on items; block up / down / delete; add bar; picture button opens the tab.
- `useSlideHistory`: undo / redo (buttons, Ctrl+Z, Ctrl+Shift+Z, Ctrl+Y), keystrokes in one field merge into one step.
- Local autosave after 1.5 s idle (`s2l.slides-draft.<occurrence>`), restore banner, cleared after a server save.
- "Nội dung" tab no longer holds the forms: only a hint, notes, and the picture status. Layout select removed.
- Ready preview shows a "Sửa trên bản nháp" button (it is read-only).

## Evidence
- Web: `tsc --noEmit` clean; `vitest run src/modules/teacher src/shared` 1192 passed (new: SlideCanvasEditor 6, useSlideHistory 3, page 2).
- Existing page tests updated: field label "Tiêu đề slide"; the ready-version test first clicks "Sửa trên bản nháp"; the catalog SVG test ignores icon SVGs.

## Not verified
- Not looked at in a logged-in browser (the dev server asks for a Teacher login). Layout and CSS of the editable canvas still need an eyes-on check.
- Autosave is local only (server keeps at most 50 revisions per lesson). Staged picture changes are not part of undo.
