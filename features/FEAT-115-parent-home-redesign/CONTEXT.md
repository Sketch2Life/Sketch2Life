# Feature context

- Status: APPROVED (plan revision 4, 2026-12-07); see `plan/PLAN.md` and `approvals/TASK_APPROVAL.md`
- Owner: Parent mobile lane
- Goal: a clearer Parent mobile home and layout: lessons and names grouped by parent group, one capture button,
  invitations split into lesson and group tabs, and a backend route for lessons shared with a joined group.
- Scope: `apps/ui-mobile/src/parent/**`, the Lesson Library parent-group lessons route and optional membership
  name and count fields, their contract and unit tests.
- Non-goals: Teacher web, video engine, quota and billing.
- Dependencies: FEAT-109 parent groups; Lesson Library v1.
- Risks: older mobile builds must keep working, so the new membership fields stay optional.

## Context snapshot

The working plan and the screen-by-screen findings are in `plan/PLAN.md` (revisions in `plan/PLAN_REV*.md`); progress
is in `status/STATUS.md`. This file was added later to complete the harness structure; it does not change the plan.
