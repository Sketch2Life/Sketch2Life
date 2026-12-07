# Owner decisions of 2026-12-03: failed pacing gate, stored measurements, picture checks per run

Recorded from the owner's decisions on the three open points of `tmp/day43/FILTER_DECISIONS_REPORT.md`, pasted by the owner and relayed by the coordinator session. Where stated they complete `OWNER_DECISIONS_FILTER_SILENCE_20261203.md`, `OWNER_DECISIONS_PACING_RAW_20261203.md` and `SAFETY_G3_G4_IMPLEMENTATION_PLAN_20261203.md`. The approved implementation plan is pinned by hash and is not edited; this record states the amendments beside it. This record is not a task approval entry.

## 1. A video that fails the silence or gap gate

- It is rendered. The failure is logged and raises an alert. Nothing is blocked.
- Reason: pacing is a quality measure, not safety. The SRS gates playback only on technical and safety checks, and a block after admission costs the parent a quota unit (Q128).
- Prevention belongs in the pre-admission estimate.
- The log and the alert carry numbers only: scene numbers, longest gap, gaps over 900 ms, raw silence share, voice rate. No child content.
- Automatic re-voicing at 0.91 before composition may be proposed later, after real data. It is not built.
- This answers the "Not decided" item of `OWNER_DECISIONS_PACING_RAW_20261203.md` section 2 (what a failing run does).

## 2. The measurements are stored in the database

- Numbers only: raw silence share, longest gap in ms, count of gaps over 900 ms, voice rate.
- They belong to the technical-validation result of the `story.video_generations` row. No new table. They are deleted with the run.
- `DATA_TABLE_REGISTER.md` and the contract are updated first (`AGENTS.md`).
- State found: the row has `technical_validation_state` only, no result document column. The smallest change is a nullable column on the same table with a migration. See `VIDEO_PACING_MEASUREMENTS_STORAGE_PLAN_20261203.md`, which awaits the task approval `AGENTS.md` requires before implementation.

## 3. At most two checks per image per run

- Confirmed: the first check and one re-check on UNKNOWN, as in the signed safety plan.
- UNSAFE is sticky for the run; there is no second check.
- Scene retries and regenerations in the same run reuse the receipt by content hash and consume no check.
- A re-check forced by a revoked checker version does not count towards the two. Stated explicitly: G4 rejects receipts of revoked checker versions, so a PASS or an UNKNOWN answered by a revoked version is not counted, and the version in force has its own first check and one re-check. An UNSAFE answer stays for the run even when its checker version is revoked: revocation never turns refused bytes into askable bytes.
- Scope: the picture checks of G3 (backgrounds and props) and G4 (frame grids). The G1 drawing decision is unchanged: strictest wins, and no later answer replaces a refusal of the same bytes.
