# Plan: store the pacing measurements of a video generation, 2026-12-03

Feature: FEAT-063. Status: **AWAITING_APPROVAL**. `AGENTS.md` steps 3 to 5 require this plan with acceptance criteria and an explicit entry in `approvals/TASK_APPROVAL.md` before implementation. No migration, DDL or storage code is written yet.

Basis: `OWNER_DECISIONS_PACING_STORAGE_CHECKS_20261203.md` item 2. Contract: `artifacts/VIDEO_TECHNICAL_MEASUREMENTS_CONTRACT_V1.md`. Register: `artifacts/DATA_TABLE_REGISTER.md`, row `story.video_generations`.

## Finding

`story.video_generations` has `technical_validation_state` (`PENDING`, `PASSED`, `FAILED`) and no column that can hold a result document. `safety_finding_codes` and `config_hash` have other meanings and are not reused.

## Stored document

Contract version 1 has exactly five required keys: `schema_version` (string `sketch2life.video-technical-measurements.v1`), `raw_silence_share` (fraction 0 to 1, 4 decimals, not a percent), `longest_gap_ms` (integer, milliseconds), `gaps_over_900ms` (integer, count) and `voice_rate` (tempo factor, `1.0` or `0.91`). The owner decision named the four numbers; the fifth key is the contract version. The contract states these units.

## Change

1. One Alembic migration after `20261203_g4_0001` (confirm the head at implementation time): add `technical_validation_measurements JSONB NULL` to `story.video_generations`, with a check that it is NULL or a JSON object. No new table, no backfill. Downgrade drops the column.
2. Table definition in `infrastructure/story_run_lite/tables.py`.
3. The video worker writes the document of the contract with the technical-validation transition, from `NarrationSilence` and the voice tempo of the render.
4. The migration is applied before the new worker runs.
5. Update `artifacts/DATA_TABLE_REGISTER.md`, row `story.video_generations`, for `technical_validation_measurements`: type `JSONB`; nullable (NULL means not measured, never zero and never a pass); meaning: the contract version 1 document with the pacing numbers of the concluded video, numbers and the version string only; retention: deleted with the run. The row now says the column is decided and not created yet; this step replaces that text and names the migration.

## Acceptance

- A concluded generation holds exactly the five keys of the contract; an unmeasured one holds NULL and concludes as before.
- Every stored document validates against contract version 1: the exact `schema_version`, all five keys, no other key, and the types, units and ranges of the contract. A test proves that a document breaking any of these is not written.
- The register row describes the created column with its type, nullability, meaning and retention.
- A failing pacing verdict stores the numbers and still publishes.
- Deleting the run, and cancel where it purges video rows, leaves no measurement behind (proven on PostgreSQL; if any purge path keeps the row, it clears the column).
- A resumed composition stores the numbers of the concluded file.
- No client response changes.
- Migration up, down and up on a throwaway PostgreSQL; the migration graph tests are updated; the video unit and PostgreSQL suites show no new failure.

## Not in this plan

Reading or showing the numbers, aggregates, alert routing, automatic re-voicing.

## Remaining item outside this plan

- **Alert routing needs its own plan.** The owner decision on a failing pacing verdict is "log and alert". The worker writes the log line `operational_alert code=VIDEO_NARRATION_PACING_GATE_FAILED` (`infrastructure/story_video/pipeline_renderer.py`). Delivering that alert to a person or channel is excluded here and has no plan yet.
