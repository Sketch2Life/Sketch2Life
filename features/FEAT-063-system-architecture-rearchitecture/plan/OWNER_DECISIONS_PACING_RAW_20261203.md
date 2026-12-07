# Owner decisions of 2026-12-03 (third set): raw silence, walker4 gate metric, voice rate, family priority

Recorded from the owner's review of the follow-up measurement in `WALKER4_WISH_VARIANT_PROPOSAL_20261203.md`. Where stated they change item 5 of `OWNER_DECISIONS_FILTER_SILENCE_20261203.md`. This record is not a task approval entry.

Direction accepted: rate 0.91 for `walker4`, only after one real-voice render at that rate.

## 1. Silence is measured raw

The silence gate is measured on raw silence (what the listener hears: `ffmpeg silencedetect` at -40 dB), because the "Com" feedback was about what was heard. Every threshold and margin is restated in raw terms. The estimate's definition stays only as an internal predictor with its measured offset.

## 2. walker4 gate until a real-voice render at the slower rate exists

- Gate on the gap limits (longest gap at most 1200 ms, gaps over 900 ms at most 3).
- The silence share is measured and reported, not gating. The "Com" feedback named long gaps (12 over 0.8 s), not the share.
- The recorded `SILENT_WITHOUT_TAIL` failures stay until then.

**Open point found after the decision (not decided).** The decision relies on the statement that `walker4` meets the gap limits at every rate. That statement was measured on the estimate's definition. In raw terms (each synthetic clause keeps 50 ms of quiet at both ends, so a raw gap is about 100 ms longer) it does not hold at rate 1.0: 75 of 84 fact-form cases and 8 of 8 owner cases have more than 3 gaps over 900 ms (up to 12); the longest gap stays within 1200 ms (1168 ms). At rate 0.91 all pass (at most 1 gap over 900 ms, longest 954 ms). Script `tmp/day43/walker4/rawgaps.py`. No gate code is changed until the owner states the definition of the gap gate.

### Answer to the open point (owner, 2026-12-03)

- The gap gate (longest gap at most 1200 ms, gaps over 900 ms at most 3) is defined on **raw real-voice audio**.
- Synthetic tests use a predictor calibrated with the measured real-voice offset, with a margin of the worst measured offset.
- No gate code changes before the five existing renders are compared gap by gap and the 84 + 8 `walker4` cases are rerun with the calibrated predictor. The recorded failures stay until those results are in.
- The owner's starting evidence: render 7 (rate 1.0, real voice) has 2 gaps over 900 ms and a longest gap of 1173 ms. It uses the old template text, so it is one data point.

### Results of that comparison (measured 2026-12-03, not a decision)

Method: `ffmpeg silencedetect` at -40 dB on `tmp/day30/render-test-coc/2/5/6/7`; the same narrations run through the backend pipeline with the synthetic voice; silences aligned to the predicted clause boundaries by order and time (72 of 74 boundaries matched). "Synthetic raw" is the synthetic gap plus the 50 ms of quiet at each clause edge. The word-count check was relaxed in memory for the older, longer renders. Scripts `tmp/day43/walker4/gaps_real.py` and `calibrated.py` (not tracked). No new render.

| Render | Gaps over 900 ms, predicted / real | Longest gap (ms), predicted / real | Per-gap offset real minus predicted (ms), mean / min / max | Raw gate on the real voice |
|---|---|---|---|---|
| coc | 6 / 9 | 1311 / 1127 | +38 / -193 / +243 | fail |
| 2 (dog) | 0 / 6 | 847 / 973 | +35 / -242 / +292 | fail |
| 5 (dog) | 13 / 13 | 1099 / 1116 | +1 / -57 / +52 | fail |
| 6 (dog) | 4 / 4 | 1031 / 1185 | -35 / -484 / +194 | fail |
| 7 (dog) | 4 / 2 | 1031 / 1173 | -66 / -471 / +234 | pass |

- All boundaries: mean offset -5 ms, median +17 ms, 95th percentile +208 ms, worst +292 ms (real longer than predicted), -484 ms the other way.
- **Synthetic raw does not overstate gaps on average.** It is close to unbiased; over the five renders it predicts 27 gaps over 900 ms where the real voice has 34. Four of the five real renders fail the raw gate; render 7 is the only pass.

`walker4`, 84 fact-form cases and 8 owner cases, gate failures:

| Predictor | Rate 1.0 | Rate 0.95 | Rate 0.91 | Rate 0.88 |
|---|---|---|---|---|
| Calibrated (mean offset, -5 ms) | 74/84, 8/8 | 0/84, 0/8 | 0/84, 0/8 | 0/84, 0/8 |
| With margin at the 95th percentile (+208 ms) | 84/84, 8/8 | 84/84, 8/8 | 80/84, 8/8 | 72/84, 8/8 |
| With margin at the worst offset (+292 ms) | 84/84, 8/8 | 84/84, 8/8 | 84/84, 8/8 | 84/84, 8/8 |

- With the worst offset added to every gap, the 900 ms count becomes a 608 ms count, and no measured rate meets the gate. The margin as worded cannot be met by pacing.
- Proposal for the owner (not decided): enforce the gate on the real assembled audio of each run (measurable by the backend before publication), and use the calibrated predictor without a per-gap margin as a regression check in synthetic tests.
- The recorded failures stay. No gate code is changed.

### Owner decision on that proposal (2026-12-03)

- The gap gate is measured on the real assembled audio of each run. This replaces the per-gap worst-offset margin for synthetic tests.
- Synthetic tests use the calibrated predictor as a regression check.
- Not decided: what a run that fails the gate does (block, alert or other). Until the owner decides, the measurement and verdict are recorded and logged only; no video is blocked.

## 3. Rate control

- Planned as a small item: an engine setting or a backend tempo step before planning, the same rate in both planned-length estimates, and a new cache key.
- One real-voice render at 0.91 needs the owner's Modal spend approval; the credit estimate is sent first. Report raw silence and gaps, and attach the audio for a listening check.

## 4. Priority: the other five families

- `walker2`, `flyer`, `swimmer`, `vehicle` and `static` come before further `walker4` tuning: 42 to 55 % silence and broken gap limits at every measured rate, and recent runs fall back to templates.
- Cause named by the owner: template length (10 to 14 words per scene against 17 to 23 for `walker4`) against the 30 s floor.
- Propose, for owner approval, longer templates for the five families: new optional sentences within the 12 and 23 word caps and the slot rules, narration that matches what the engine draws, with measured gaps and raw-silence estimates per family.
