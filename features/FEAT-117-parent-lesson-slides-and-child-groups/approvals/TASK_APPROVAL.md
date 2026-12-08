# Task approval

## Plan revision 1

- Status: APPROVED
- Approver: project owner, in chat on 2026-12-08. The bug report ended "fix lại cái đó". The owner then answered the
  clarifying question about groups: "2 hồ sơ bé, 1 tài khoản" (each child should have its own groups).
- Approved scope: PLAN.md §3 A–C. This includes the backend migration and route for linking a group to children,
  because the owner asked for groups per child and the current data model cannot express that.
- Not approved: commit, push or deploy. Each of these needs a new instruction.
- Approved at: 2026-12-08

## Plan revision 2

- Status: APPROVED
- Approver: project owner, in chat on 2026-12-08 ("fix lại cái đó … làm onl cái google đăng nhập ở mobile đi").
- Approved scope: PLAN_REVISION_2.md D and E, including adding `@react-native-google-signin/google-signin` to the
  mobile app.
- Not approved: commit, push, deploy, or changes in the Firebase or Google Cloud console made on the owner's behalf.
- Approved at: 2026-12-08

## Commit and push

- Status: APPROVED
- Approver: project owner, in chat on 2026-12-08 ("commit and push").
- Scope: FEAT-117 revisions 1 and 2, committed and pushed to `deploy/staging-cloud`. Excluded: `dist-apk/`, the
  FEAT-115 records, and any local env file. Deploying the backend is not part of this approval.
