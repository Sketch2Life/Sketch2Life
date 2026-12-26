# Task approval

## Plan revision 2

- Status: APPROVED (P1 only)
- Approver: project owner, in chat on 2026-12-22: "Duyệt, làm P1".
- Approved scope: plan P1 (layout), with the plan's proposal of keeping the Văn bản tab and removing only the Khối chữ tab.
- Scope proposed: `plan/IMPLEMENTATION_PLAN.md` P1–P4 and the visual mock `evidence/mock/editor-mock.html`.
- Not approved: any implementation, new dependencies, commit, push, deploy.

## P1 progress (2026-12-22)
- Implemented, uncommitted: five-tab rail (Khối chữ tab removed), toolbar hidden until something is selected, floating toolbar style, element actions on the on-element bar, bottom status row, "Thêm khối" menu on text slides.
- Checks: see the last run in chat; `tsc` shows only the 4 pre-existing errors.
- Browser check at 1280x800 and 1440x900 done (no horizontal scroll); fixed the text-box button colour and the greyed tabs on text slides.
- NOT done: visual approval by the owner.

## Owner request after P1 review (2026-12-22)
Owner reported in chat (with screenshot): text slides cannot be dragged and have no toolbar; images on them cannot be edited or circled; the media panel is broken and confusing; no AI image generation is wanted; teachers should just pick a picture from previews; "check lại xem".
Scope taken from it: P2 (one editor), with one change from the plan: a block slide converts when the teacher clicks its page (undoable), not with a separate button; picture previews in Thành phần; a circle action for pictures; the media and AI tools leave the editor menu.

Progress (uncommitted): conversion on click, picture previews, circle action, media/AI tools behind VITE_SLIDE_MEDIA_TOOLS, thumbnail fix.
Checked in the browser on slide 4: convert, undo, drag text, select picture, insert picture, thumbnail.
NOT checked: saving a converted slide to the backend, the presenter view of a converted slide.
Tests: 1896; one decks test failed once in the full run and passed when its file ran alone.

## Second review (2026-12-22)
Owner asked: remove the old slides and redo with the new kind; "+" or a modal to add a slide without scrolling; fix wrong previews and the unreadable panel.
Done (uncommitted): "+" adds an empty free slide; the guide import builds free slides; block-slide thumbnails are drawn like real slides; notes panel readable; in the dev app the occurrence's 15 slides were replaced by the 7-slide "Vẽ con cá" lesson and saved as revision 3 (earlier revision kept in history).
Checked in the browser: previews, "+", undo, save, reload, notes panel, slideshow slide 1.

## Revision 3 (2026-12-22): APPROVED
Plan: `../plan/PLAN_REV3_TOOLBAR_GUIDE.md`, `REV3_IMPLEMENTER_BRIEF.md`, `REV3_TESTER_BRIEF.md`, `REV3_REVIEW_PROTOCOL.md`. Owner approved on 2026-12-22 ("Duyệt, làm đi"), including 16 @fontsource packages, rebuilding the local api container, and temporary TEST slides in the demo lesson. No commit, push or deploy. Roles set by the owner: Opus 5.6 plans and reviews; one Sonnet 5.6 (medium) implements; one Sonnet 5.6 (medium) tests on the real UI.

### Revision 3 result (2026-12-22)
T1–T7 implemented and reviewed (`../evidence/ui-rev3/REVIEW_T7.md`): 29/29 UI cases pass, 2088 web tests pass, BUG-17 postponed. Uncommitted; waiting for the owner's decision on commit.

## Revision 4 — APPROVED (2026-12-26)
Owner explicitly requested implementation in chat: fix local image/video import, custom activity editing and slide video display. Scope and acceptance criteria: ../plan/PLAN_REV4_MEDIA_ACTIVITY_FIX.md. Local implementation/testing only; canonical SRS remains unsigned.
