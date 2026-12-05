# FEAT-110 plan

Owner instruction (2026-12-05, verbatim): "làm mục 1 đến 5 đi, ngoài ra ... code có đang lấy từ r2 ra cho parent ko? ... nếu vẫn lấy từ local thì fix cái đó luôn đi"

| Part | Work | State |
|---|---|---|
| A | `POST /api/parent/v1/ai/sketch-guides` reads the approved catalog guide from object storage; bundled recipes are only the name index and a logged fallback | done |
| 1 | Share a child's profile with a teacher (choose fields, one-time invitation code, revoke) via `/v1/parent/share-grants` | done |
| 2 | Lessons taught to the child, from `/v1/parent/share-grants/{id}/deliveries` | done |
| 3 | Feedback on a taught lesson | not built: see DECISIONS |
| 4 | Mobile push | not built: see DECISIONS |
| 5 | Delete or export the parent account | not built: see DECISIONS |

## Acceptance
- Typecheck and vitest pass; new backend unit tests pass; nothing is pushed.
