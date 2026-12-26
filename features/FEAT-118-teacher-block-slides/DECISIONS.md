# Feature decisions

Record feature-local decisions here. Promote cross-feature decisions to `docs/adr/`.

- 2026-12-19: slides are made of blocks (option A), full phase 1 (owner, chat; see `approvals/TASK_APPROVAL.md`).
- 2026-12-21: the Parent mobile slides view (`LessonSlidesScreen`) is not part of the `feature/feat113-on-staging-work` branch, because it depends on FEAT-117 (`b9ed14b8`), which that branch does not contain (owner decision, chat). Web and backend parts are included; `BlockSlide.tsx`, `useLessonBlockSlides.ts` and `lessonBlocks.ts` are present but unused.
