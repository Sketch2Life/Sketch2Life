# Amendment 14: library, sharing levels, two-admin approval (2026-12-17)

| Level | Who sees it | How it is set |
|---|---|---|
| PRIVATE | the author | default; the author can go back to it |
| SCHOOL | people with an active assignment at one of the author's schools | author, at once (needs the rule checks to pass) |
| TEACHERS | all teachers and admins | author, at once (needs the rule checks to pass) |
| PUBLIC | everyone, and parents see it as the system guide | only by approval; a guide in review stays out of the library |

Rules: the author never approves their own guide, admin or not (`GUIDE_CUSTOM_SELF_APPROVAL`, 403). An admin's "system draft" no longer publishes directly: it is sent to the review queue as a guide of that admin and another admin approves it. Withdrawing a system guide back to the built-in one stays immediate. The library never sends the owner id.

API: `GET /guides/library`, `GET /guides/library/{id}`, `POST /guides/library/{id}/copy`, `PUT /guides/{id}/visibility`; `POST /subjects/{s}/system/publish` now returns `{is_published:false, pending_review}`.
Screen: gallery chip "Thư viện (n)", button "Tạo mới" (subject, name, blank or from what exists), a read-only view of a shared guide with "Lưu về bản của tôi", a "Ai xem được" selector on my guides, "Gửi duyệt" for the system guide.
Tests: backend `test_guide_custom_router.py` (sharing by school and by teachers, copy, only the owner changes it, two admins), web `GuideStudio.test.tsx` (library copy, create, share).
