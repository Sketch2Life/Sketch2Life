# Plan (revision 4)

Status: IN_PROGRESS (owner approved mockup M on 2026-12-06)

1. Setup state: child card + 3 selectable activity cards replace the `<select>`; same data and same enable rules for the start action.
2. Right "Việc cần làm" card holds the one primary action; quota becomes a small chip in the header; cancel/delete is a quiet link.
3. 4-step progress bar under the header (Chọn bé, Hoạt động, Kịch bản, Video).
4. Running state: a loading card in the player slot (the admin import runner character running along a progress bar, six rotating captions, one short note). It disappears and the video takes its place when ready. Motion only under `prefers-reduced-motion: no-preference`; a still image otherwise.
5. Ready state: full-width 16:9 player, one action row (Chiếu cho lớp, Hoàn tất, Không phù hợp with reason popover), scenes grid, script disclosure.
6. Existing tests keep passing; add tests for the activity cards and the progress bar.

## Part B: Teacher class detail page (`T05ClassesScreen.tsx`)

7. Replace the cluttered roster table with master-detail: a compact selectable student list on the left, the selected child on the right (header with Chuyển lớp, tabs Hồ sơ / Ghi nhận nổi bật / Phụ huynh).
8. The Phụ huynh tab holds the parent share, that child's consent list (existing revoke flow) and the collapsed "Ghi nhận đồng ý" form. The separate right-hand consent panel is removed; consents without a visible child stay reachable under "Đồng ý khác".
9. Presentation only: no API, permission, idempotency or data-flow change. Existing tests are updated to the new structure without dropping coverage.

Gates: `npx tsc -b`, `npm run lint`, `npx vitest run --maxWorkers=8`, `npm run build`, repository security validator, `git diff --check`. Local owner check before any push.

## Part C: alignment of four Teacher pages (CSS only)

10. Profile, Import and Slides setup cards stretch to equal height; the Buổi dạy empty state fills the right column. No markup, API or data change. The Overview page is handled with the koi redesign (separate mockup).

## Part D: Teacher Overview with koi hero (`TeacherWorkbenchPage.tsx`)

11. Hero card with greeting by hour, summary line from real counts, the three stat tiles, existing buttons, and the decorative `KoiHero`; below it two equal-height columns (Giáo án and Lớp; Buổi dạy and quota). Presentation only: no API, data-flow or route change; tests updated without dropping coverage.

## Part E: lesson document import and .docx template

12. Add `apps/web/public/templates/mau-giao-an.docx` (labelled lines the existing parser reads).
13. The import page shows a one-sentence explanation and a "Tải mẫu giáo án (.docx)" link.
14. `TeacherApiImportPage` accepts optional `{ lessonId?, embedded? }`; `TeacherApiLessonPage` shows it as a "Tài liệu nguồn" section for a saved lesson. The standalone route `/teacher/t03-document-import-review` and its button stay.
15. Documentation in `docs/TEACHER_LESSON_IMPORT.md`. No backend, API or SRS change.
