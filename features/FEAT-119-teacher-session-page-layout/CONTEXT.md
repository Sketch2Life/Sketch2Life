# Feature context

- Status: APPROVED (plan revision 2)
- Owner: Owner
- Goal: make the Teacher "Buổi dạy" page (`TeacherOccurrencePage`) easier to read: fewer nested boxes, one primary action, a preparation checklist whose items are never locked.
- Scope: web only. `TeacherOccurrencePage.tsx`, `teacher-cozy.css`, and the two page test files. Presentation changes only.
- Non-goals: no API, backend, SRS, route or data-flow change; no new "set date" action; no change to what is stored for an occurrence.
- Approved design: mockup D (class select + session list on the left; session header with the single primary action; "Chuẩn bị buổi dạy" checklist). Mockup lives under the git-ignored `tmp/session-layout/b2.html`.
