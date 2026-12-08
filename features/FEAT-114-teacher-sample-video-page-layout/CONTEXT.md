# Feature context

- Status: APPROVED (plan revision 2)
- Owner: Owner
- Goal: make the Teacher "Video mẫu" page (`TeacherSampleRunPage`, route `t06-sample-story-run`) easier to follow: a 4-step progress bar, video-first two-column layout, one primary action in a "Việc cần làm" card, selectable activity cards, scenes as a grid, and a playful child-friendly waiting animation while the video is created.
- Scope: web only. Part A: `TeacherSampleRunPage.tsx`, `TeacherRunStory.tsx`, `TeacherRunVideo.tsx`, `teacher-cozy.css` and the matching tests. Part B: `T05ClassesScreen.tsx`, `TeacherParentSharePanel.tsx`, `TeacherPortfolioCard.tsx`, `teacher-cozy.css` and the matching tests. Presentation changes only. Part D: `TeacherWorkbenchPage.tsx` and its test. Part C: `teacher-cozy.css` alignment of Profile, Import, Slides setup and Buổi dạy empty state. Part E: `TeacherApiImportPage.tsx`, `TeacherApiLessonPage.tsx`, their tests, `teacher-cozy.css`, the docx template and `docs/TEACHER_LESSON_IMPORT.md`.
- Non-goals: no API, backend, SRS, route or data-flow change; no change to quota, cancel/delete, refusal or story logic; no new dependency.
- Approved design: mockup M (merge of P and Q). Mockups live under the git-ignored `tmp/video-sample-layout/m-setup.html`, `m-running.html`, `m-ready.html`.
- Revision 6 (2026-12-08): Teacher lesson page view mode and edit mode; topic-matched catalog SVG on the lesson; one Teacher-uploaded illustration picture (SRS §31 presentation upload; no FLUX, no AI); assigned-class profile shows the Parent-shared age band and warns when the class age in months falls outside it (exact months are not shared, by SRS privacy design).
