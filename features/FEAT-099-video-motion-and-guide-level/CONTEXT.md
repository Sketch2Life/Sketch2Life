# FEAT-099: video motion with some physics, one drawing-guide level

- **Status:** IN_PROGRESS on `feature/feat099-cpu-video-engine` (approved 2026-11-27, `plan/BUILD_ORDER.md`; Rev 8
  build approved 2026-11-28): one drawing-guide level, interest filter, age rules, the CPU video engine, part cutting,
  bending rig, layered places and its wiring behind a switch are built and tested offline on synthetic drawings; the
  app still uses the video model. GPU batches run 2026-11-28 (`evidence/parts_bench/README.md`): no cutting route
  meets the bar, 14 background drafts wait for approval; one video made outside the app (`evidence/full_video/`).
  Rev 9 (scenes that follow the story, fixes of that video; approved 2026-11-28) is built and tested offline:
  `plan/PLAN_REV9.md`, `evidence/full_video/rev9-bee.README.md`. Its painting and writer deploy wait for the owner
  (`plan/GPU_BATCH_REV9.md`).
  Rev 10 (the owner's view of that video: flew backwards, antennae counted as legs and never taught) is built:
  `plan/PLAN_REV10.md`, `evidence/full_video/rev10-bee.README.md`.
- **Opened:** 2026-11-27, from the owner's chat after the FEAT-098 video: the legs do not move when they should, the
  head deforms badly; give the generation some physics. Also: keep only the older drawing-guide level and remove the
  3-to-5 one. Research and plan first.
- **SRS:** FEAT-063 v2.7-draft: pipeline §6.2.2 (stages 8 and 9), FR-AI-15, AT-18. No SRS change made.
- **Builds on:** FEAT-097 (drawing guides), FEAT-098 (not committed yet).
- **Records:** `research/MOTION_RESEARCH.md`, `research/STABLE_MOTION_RESEARCH.md`, `research/ALL_TOPICS_RESEARCH.md`, `research/KNOWLEDGE_VIDEO_RESEARCH.md`, `research/UNKNOWN_SUBJECT_RESEARCH.md`, `research/PERSONALISATION_RESEARCH.md`, `approvals/TASK_APPROVAL.md`, `status/STATUS.md`, `evidence/`.
