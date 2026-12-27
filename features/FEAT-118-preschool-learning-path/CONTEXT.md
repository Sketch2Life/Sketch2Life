# Feature context

- Status: DRAFT
- Owner: product owner (Person 2) for approvals; content authors and reviewers are not yet named (D13).
- Goal: narrow RV3 to preschool children (36-71 months) with 15 fixed lessons in three topics, a
  learning path, narrated drawing steps, better subject motion, and a response to the school review.
- Scope: plan items P2-P11 and P13-P21 in `plan/PLAN.md` (P12 is dropped). Tasks and their
  approval state are in `approvals/TASK_APPROVAL.md`.
- Non-goals: stroke-drawing effects in the Parent app (P12); knowledge-card work; a backend
  stroke-motion contract; narration in the web Teacher player is only an open recommendation (D16).
- Dependencies: the FEAT-063 SRS needs an owner-approved amendment first; the uncommitted
  activity `instructions_text` limit fix (see below); FEAT-002 and ADR-0012 for Montessori material.
- Risks: the amendment changes requirements of an SRS already signed off (D-226); several items need
  Modal spend; the school items have no settled design; content writing (15 packs) is the long pole.

## Context snapshot

- Branch read for planning: `chore/staging-work`. Nothing of RV3 is implemented.
- Existing uncommitted work, not part of any RV3 task and not to be lost (P8 and P3b rely on it):
  the parent-activity worker limit fix (`instructions_text` 1400 -> 700) in
  - `backend/src/sketch2life/application/services/parent_activity_suggestions.py`
  - `backend/tests/unit/test_parent_activity_suggestions.py`
  - `backend/tests/unit/test_parent_activity_worker_contract.py`
  It is neither committed nor deployed. The records in this folder did not touch or test it.
- A read-only audit of Parent mobile, web Teacher and the backend (no app was run) found
  1 blocker, 12 major and 17 minor errors: `evidence/notes/RV3_AUDIT_20261212.md`.
- `FEAT-117` is taken on `origin/deploy/staging-cloud` (parent lesson slides), so RV3 uses 118. A
  mobile build from `chore/staging-work` lacks that and other deploy-branch features (audit M-14).
- Sources: `SOURCE_REGISTER.md` in this folder. `docs/context/SOURCE_REGISTER.md` was not edited.
