# FEAT-101: one AI pipeline from the drawing to the knowledge video

- **Status:** BUILT_OFFLINE (2026-11-28). Not deployed, nothing run on a GPU, not committed. See `status/STATUS.md`.
- **Opened:** 2026-11-28, from the owner's chat during the FEAT-100 build.
- **SRS:** FEAT-063 v2.7-draft: FR-AI-04 to FR-AI-09 (scenes, video form, automatic checks), BR-45 (adult approves the
  script), BR-36 (safety). Composited video, outside lookup and AI-checked facts need an amendment
  (`plan/SRS_AMENDMENT_DRAFT.md`, not applied).
- **Builds on:** FEAT-094 (learning script), FEAT-099 (layers renderer, SAM 3, voice and assembly), FEAT-100 (open
  subjects R0 and R1, knowledge rules R2).
- **Records:** `plan/PLAN_REV2.md`, `research/`, `approvals/TASK_APPROVAL.md`, `status/STATUS.md`,
  `status/BUILD_LEDGER.md` (rulings), `docs/adr/ADR-0028-ai-knowledge-video-pipeline-and-video-plan.md`.
- **Evidence:** `evidence/OFFLINE_BUILD.md` (what was tested and how), `evidence/offline_e2e.py` and
  `evidence/offline_e2e/`, `evidence/offline_speed.*`, `evidence/offline_warp.*`, `evidence/warp_families.*`,
  `evidence/p0/` (GPU trials, not run).
