# Feature decisions

Owner decisions of 2026-12-04, given on the draft proposal. Approval to implement is recorded
separately in `approvals/TASK_APPROVAL.md`.

| ID | Decision |
|---|---|
| D-107-01 | A staging-only opt-in setting is approved in principle (not `SKETCH2LIFE_ENV=local`, not a widening of every `local`/`test` gate). |
| D-107-02 | Profile create only. Sample child selection stays closed. It opens only together with a separate approved plan for AI composition on staging (Modal workspace and environment, who pays, worker or in-process path). |
| D-107-03 | With the staging flag on, startup fails if the profile receipt key is missing, shorter than 32 bytes or equal to the room-code key. The production refusal stays. |
| D-107-04 | Staging profiles are stored with data origin `SYNTHETIC_DEV`. No new origin value. |
| D-107-05 | Every gate that the full Parent and Teacher story flows hit on staging is listed in a separate audit before any provider work. |
| D-107-06 | Implementation happens on a feature branch and is merged into `deploy/staging-cloud` at a time agreed with HieuNewBie. No direct push to the deploy branch. The current staging rollback point is `4611ae46`. |
| D-107-07 | T-107-1 and T-107-2 proceed now. A plan for AI composition on staging follows the audit; sample child selection opens only after that plan. Fallback: the demo on the deployment stops at the class roster. |
| D-107-08 | The later AI composition plan also decides where the layered video renders (Railway container or Modal) and the keep-warm question. |
| D-107-09 | The feature branch starts from `origin/deploy/staging-cloud` `1f997bf9`, not from `feature/safety-story-video`. Plan and approval record come before code; the merge time is agreed with HieuNewBie. |
| D-107-10 | 2026-12-04, after the approval record: the owner asked for one commit of T-107-1 and T-107-2 on `feat/admin-ai-lesson` (same base `1f997bf9`) instead of leaving it on `feature/staging-synthetic-child-profiles`. Push, merge, deployment and Railway changes stay unapproved. |

## Open questions

| ID | Question |
|---|---|
| OQ-107-01 | SRS FR-T-02 and section 5.3 give roster management to the School Manager; the code lets the assigned Teacher create profiles (T-7c). Not blocking for synthetic staging. |
| OQ-107-02 | D-107-06 names `4611ae46` as the staging rollback point; the deploy branch is now at `1f997bf9`. Which is the rollback point at merge time? |
