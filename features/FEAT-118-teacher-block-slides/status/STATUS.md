# FEAT-118 status

- 2026-12-19: plan revision 1 APPROVED. Code done in the working tree; nothing committed or pushed.

## Done

- Backend: slides carry `layout`, `blocks`, `notes` (old slides read unchanged, plain slides keep their content hash);
  operation `SET_SLIDE_CONTENT`; `ADD_SLIDE` takes the same optional fields.
- Backend: `infrastructure/svg/guide_slides.py` builds 12–15 slides from a guide pack (all 15 subjects, both age groups),
  with photo and clip credits and speaker notes. Routes: `GET .../presentation/guide-slides` (Teacher) and
  `GET /api/lesson-library/v1/me/lessons/{lesson_id}/slides` (Parent, view only, no teacher notes).
- Web: shared block renderer (`apps/web/src/shared/slides`), layout select, block editing, notes, duplicate slide,
  panel "Dựng từ hướng dẫn vẽ" on the slides page.
- Mobile: `LessonSlidesScreen` draws the same blocks (photo with rings, clip, stroke steps, questions, vocabulary,
  safety). No edit control. It falls back to the earlier plain slides when the server has no block slides.

## Evidence

- Backend: `tests/unit/test_teacher_block_slides.py` (14) and `tests/contract/test_teacher_block_slides_routes.py` (5) pass;
  existing presentation and lesson-library contract tests pass. The API image was rebuilt; both new routes answer 401
  without a token.
- Web: slide, teacher and presentation-API tests pass (694); the one unhandled error in `sampleRunRoute.test.tsx`
  exists without these changes too.
- Mobile: `tests/lessonBlockSlides.test.ts` passes; `validate-ui-copy` passes. No new TypeScript errors.
- `tools/validate_repository_security.py` fails only on the untracked `compose.override.yaml`, which stays uncommitted.

## Live check (parent app)

See `evidence/LIVE_CHECK.md`: 17 block slides ran on the emulator against the rebuilt API (photo ring, strokes, questions,
vocabulary, safety, clip). Three defects found there were fixed.

## Not verified

- The Teacher slides page was not opened with real data: the local database has no classroom or lesson occurrence.
- A teacher's saved presentation is not shown to parents (stated in PLAN §3 C).
- Clips play without sound in the Parent app, like the guide clips; voice inside slides is out of scope.

- 2026-12-21: Free-form canvas slides (layout FREE) continue in FEAT-120; see `features/FEAT-120-teacher-canvas-slides/status/STATUS.md`.
