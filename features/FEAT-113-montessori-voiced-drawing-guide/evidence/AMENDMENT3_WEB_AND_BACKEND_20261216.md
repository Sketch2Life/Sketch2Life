# FEAT-113 amendment 3: evidence (2026-12-16)

Scope: 2D pictures, teacher photo upload without credit, teacher's own guides with "save as", admin system guide, review screen and review queue.
Local only. The real Firebase login was not used; the web run used a test shim (below) and the dev database copy in Docker.

## How it was run

- Backend: `sketch2life-api:latest` container with the repo source mounted read-only, `SKETCH2LIFE_GUIDE_CUSTOM_DIR` on a throwaway volume,
  the Firebase check replaced by "the bearer token is the subject" (test entry point kept in the session scratchpad, not in the repo).
- Web: Vite dev server proxying `/api` to that container. A temporary script in `index.html` supplied the token; it was removed afterwards
  (`git status` shows `apps/web/index.html` unchanged).
- Local DB: one extra `platform_admin` identity row (`local-admin-test`) was inserted for the admin run and deleted afterwards.
  The teacher identity, organisation and assignment inserted earlier (with the owner's approval) are still in the local dev DB.

## Backend results

| Check | Result |
|---|---|
| `test_guide_packs`, `test_guide_customization`, `test_guide_authoring`, `test_drawing_recipe_library`, `test_parent_topic_catalog_v3` (local) | all pass |
| `test_guide_custom_router`, `test_parent_guide_audio`, `test_learning_story_wiring`, `test_guide_authoring`, `test_guide_customization` (Docker, with pytest installed in a throwaway container) | all pass |

## Web results

- `vitest src/shared/guides`: 18 pass (logic and studio screens: list, review checks block sending, admin reject needs a reason, change summary, tour order, zoom).
- Whole web suite: 704 pass, 1 fails: `aiWorkflowService.test.ts` "generateLessonVisual 403". That test and the `tsc` errors in `TeacherAiLessonWorkflowPage.tsx`
  come from unfinished work on lesson visuals in the working tree; not touched by this feature.
- Real browser (Vite + Docker backend), as the teacher:
  - A system-based guide created ("Sửa từ hướng dẫn gốc rồi lưu thành bản của tôi"), 2D rabbit shown in the editor.
  - Text with a link saved, but review tab shows "Phải sửa: Chữ trong bài không được có đường dẫn…" and "Gửi duyệt" stays disabled.
  - Text fixed, saved; review tab shows no blocking error; child preview of the head step plays the zoom and highlights "đầu thỏ".
  - Sent for review: status "Đang chờ duyệt", save, send and delete locked.
- Real browser, as the platform admin (`/platform/guides`):
  - The guide appears in "Chờ duyệt (1)"; review screen shows the picture, checks, changes, decision box.
  - "Trả lại giáo viên" disabled without a reason; with a reason the guide returns to the teacher as "Cần sửa" with the reason shown.
  - Teacher edited, uploaded a PNG (no credit fields asked), drew a circle with a note, saved, sent again.
  - Admin approved: "Đã duyệt và xuất bản cho phụ huynh".
  - Parent side: `published_customization("rabbit")` gives step 1 with the teacher's text, `origin: teacher`, circle "Mặt trời"; `guide-photo/up_….jpg` returns 200 image/jpeg; `guide-photo/ill_rabbit.jpg` returns 200.
  - System guide editor: unpublish worked, "Lưu thành bản riêng" created a personal copy, delete removed it.

## Found and fixed during the run

- Save was disabled while a rule error existed (the "no changes" error disables saving). Saving now needs only well-formed rows; sending, approving and publishing need the checks to pass.
- The admin's own list showed every teacher's guide. `GET /guides?mine=true` added; the queue uses `status=IN_REVIEW`.
- A new `ACTION_NOT_ALLOWED` message in `teacherHttp.ts` broke an existing 403 test and was removed.

## Not covered

- Mobile: `tsc` clean; vitest has 7 failures in other areas (status bar, corners, story workflow) from other work in the tree. No emulator run of the 2D picture was done in this pass.
- Real Firebase login for the admin account (it needs a `platform_admin` row in the target DB).
- Voice for new teacher or admin text (clips are not generated).
