# Plan: Teacher session page layout

- Status: APPROVED
- Revision: 2 (mockup D replaces mockup A)

## Changes
1. Left rail: class select at the top ("Lớp được phân công"), then the search box and the session list as compact rows (title, one status badge, date). Existing data fetching and class switching stay.
2. "+ Tạo buổi dạy" moves to the page header next to "Làm mới"; the separate bottom card goes away. The form and its logic stay (opens in a panel or dialog under the header).
3. Session header card: eyebrow with class, title, date chip ("Chưa đặt ngày" shown once), status badge. "Chiếu cho lớp" is the only primary button, with a short readiness line under it ("Sẵn sàng để chiếu", or the reason it is not ready). Link targets and visibility conditions stay as they are.
4. Replace the step cards and hidden step panels with a "Chuẩn bị buổi dạy" checklist: a progress line ("n / 4 mục đã có") and four rows that are always expandable and never locked: Giáo án (pinned lesson + version), Kế hoạch (latest plan state, plan list, create a new revision), Tài liệu bổ sung (optional badge, upload zone, document list and revisions), Slide và video (buttons "Chỉnh sửa slide" and "Video mẫu" with today's links and conditions). A check mark only describes state.
5. Status badges use three tones: draft grey, approved green, "Đã dùng video mẫu" violet.
6. The file picker becomes one large drop-zone look; the upload button stays disabled until a file is chosen.
7. Two columns on wide screens (rail 300 px), stacked at 980 px and below; existing `--s2l-ui-*` variables keep dark mode working. Targets at least 44 px, visible focus, SVG icons, `prefers-reduced-motion` respected.

## Allowlist
- `apps/web/src/modules/teacher/pages/TeacherOccurrencePage.tsx`
- `apps/web/src/modules/teacher/styles/teacher-cozy.css`
- `apps/web/src/modules/teacher/pages/__tests__/TeacherOccurrencePage.test.tsx`
- `apps/web/src/modules/teacher/pages/__tests__/TeacherOccurrenceEntryLinks.test.tsx`

## Acceptance
- Existing page tests pass (updated only where text or structure legitimately changed); new tests: every checklist row can be expanded without any upload; a pinned lesson shows the "Tùy chọn" badge on the documents row.
- `npx tsc -b`, `npm run lint` (no errors), full `npx vitest run --maxWorkers=8`, `npm run build` pass.
- Owner reviews it running locally before any push or deploy.

## Implementation status
DONE (implemented locally; owner approved the result 2026-12-06)
