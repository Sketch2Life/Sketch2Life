# Feature context

- Status: APPROVED
- Owner: Person 2 (owner decision 2026-12-08)
- Goal: the class age a Teacher sees matches the age the Parent entered, when the Parent chooses to share it.
- Scope: see `approvals/TASK_APPROVAL.md` and `plan/PLAN.md`.
- Non-goals: sharing date of birth; changing age bands; any change to Parent video or story flows.
- Dependencies: FEAT-110 (Parent share grants), FEAT-114 revision 6 (class age check, lesson view/edit).
- Risks: cross-module write (Parent profile save updates class profiles); migration on the share-grant CHECK constraint.

## Context snapshot

Found on staging 2026-12-08: a Parent profile for a 4-year-old shared to class "Anti Héo3D" showed "Nhóm tuổi: Chưa có thông tin" while the class profile said 60 months. Cause: `parent_profile_repository.py` writes `age_band_ref=None` for every Parent revision, and the share projection only reads that stored band.
