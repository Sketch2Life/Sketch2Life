# FEAT-109 plan: Parent screens for APIs that already exist

Owner instruction (2026-12-05, verbatim): "sài skill claude design, làm những cái đó, làm UI đẹp luôn, sau đó commit. ko pusj"
The list is items 6 to 10 of the Parent gap note of the same day (API exists, no screen). Items 1 to 5 need new backend routes and are not in this change.

## Scope

| # | Screen | API used |
|---|---|---|
| 6 | My parent groups: joined groups, decline a group invitation | `GET /api/lesson-library/v1/me/parent-group-memberships`, `POST .../me/parent-group-invitations/{id}/decline` |
| 7 | Feedback on a lesson: send, read, read the teacher's replies | `POST/GET /api/lesson-library/v1/me/lessons/{lesson_id}/feedback`, `GET .../feedback/replies` |
| 8 | Support needs and notes for a child | `GET/PUT /v1/parent/profiles/{id}/support-needs`, `GET/POST /v1/parent/profiles/{id}/context-entries` |
| 9 | Consent policy shown to the parent | `GET /v1/parent/consent-policy` |
| 10 | Drawing guides the parent already made | `GET /api/svg-catalog/v1/parent/guides` |

## Acceptance

- Each screen loads, shows loading, empty and error states in Vietnamese, and uses the existing Parent design tokens.
- Requests carry the idempotency key and revision the contract asks for; no request is sent without a session.
- Vitest and typecheck pass; no backend change; nothing is pushed.
