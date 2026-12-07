# Owner decisions of 2026-12-03 (second set): composed drawing, UNKNOWN re-check, grid count, worker restart, silence threshold

Recorded from the owner's answers to the five open decisions raised after the S2 to S4 implementation (`tmp/day43/FILTER_S2S4_REPORT.md`) and the pacing report (`tmp/day43/PACING_G_FINAL_REPORT.md`). They complete, and where stated change, the approved Rev7 story plan, the approved G3 and G4 plan (`SAFETY_G3_G4_IMPLEMENTATION_PLAN_20261203.md`) and `OWNER_DECISIONS_PACING_G4_20261203.md`. Implementation jobs read this file together with those documents. This record is not a task approval entry.

## 1. Compose from the processed drawing

- Accepted: the video is composed from the processed drawing (at most 2 megapixels), because G1 checks exactly those bytes.
- The original is kept. Provenance records the link from the original's hash to the processed file's hash (`AGENTS.md`: originals are preserved; derived artifacts never silently replace source artifacts).

## 2. A new check may replace UNKNOWN, never UNSAFE

- Accepted, bounded by the signed safety plan: UNKNOWN is retried once, then `SAFETY_BLOCKED`.
- One re-check only. No re-checking until PASS.
- UNSAFE is sticky per content hash for the whole run.

## 3. More than 18 assets use extra grids

- Accepted, with a stated upper bound (worst case: 15 scenes and the maximum number of props).
- The extra checks are included in the worst-case GPU budget reservation made before admission (the SRS requires reservation by the structural worst case).

## 4. A worker restart must not lose evidence

- No "no quota charge" rule is planned. Under the SRS an accepted request consumes quota even on a technical, provider or safety failure (Parent flow step 13, operating limits, Q128); changing that needs an SRS change.
- Fix the cause: receipts are persisted durably before use (safety receipt store), manifest hashes are recomputable, and after a restart the worker re-hashes or re-checks and resumes, like a scene retry (which consumes no unit under the signed plan).
- Only if recovery is impossible is it a technical failure, with quota handled as the SRS says.
- Required test: a worker restart in the middle of composition resumes and produces a video with a complete G4 manifest.

## 5. Silence share of at most 35 %

- Before 2026-12-12 it is a gate for the `walker4` family only.
- For the other five families the silence share is measured and reported in the evidence record, without gating. The owner decides after 2026-12-12.

## 6. G4 may use an additional frame grid (added 2026-12-03)

- Question put to the owner: videos with more than seven scenes were blocked by G4; add a second frame grid? Answer: yes ("Thêm lưới").
- G4 may use additional frame grids so that videos with more than seven scenes can publish. This amends the single frame grid of step S4 in `SAFETY_G3_G4_IMPLEMENTATION_PLAN_20261203.md`.
- Unchanged: at most nine tiles per grid; the sampling policy (the middle frame of every scene plus the first and last frame); one UNKNOWN re-check and sticky UNSAFE, per grid.
- Up to 15 scenes give at most 17 frames, so two grids. The stated worst-case bound and the reservation include the extra grid.
- The manifest and its verification require every frame grid; a missing or failed grid blocks.
