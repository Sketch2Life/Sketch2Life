# Proposal: new long variant for the walker4 wish beat (NOT APPROVED by the owner, 2026-12-03)

Owner review: not approved. The 0.1 percentage point margin on the synthetic voice only is too small, the 12-word wording with stacked adjectives is heavy for ages 3 to 6, "nắng sớm" is not drawn in the video, and the cause is the 30 s floor stretching a short narration. If the owner later wants a wording change, the preferred candidate is G, only with a margin of at least 1 percentage point. No template and no recorded `SILENT_WITHOUT_TAIL` failure is changed until the owner decides.

## Follow-up measurement: pacing or gate, instead of wording

### Method and limits

- Synthetic voice: the real backend pipeline (`_voice_gaps` setup of `test_video_layers_pipeline.py`) run over the 84 walker4 fact-form cases and the 8 age-60 owner cases, with every voiced duration divided by the speaking rate. Script `tmp/day43/walker4/options.py` (not tracked).
- Real voice: five existing renders of 2026-12-02 (`tmp/day30/render-test-coc/2/5/6/7`) with their stored narration texts, measured with `ffmpeg silencedetect` at -40 dB. Script `tmp/day43/walker4/real.py`. No new render and no Modal call. These renders are at rate 1.0; **no real-voice render at a slower rate exists**.

### Real voice against the synthetic estimate (rate 1.0)

| Render | Total real / planned (s) | Silence, raw | Silence, estimate's definition | Synthetic estimate | Difference (definition-matched) |
|---|---|---:|---:|---:|---:|
| coc | 33.58 / 33.54 | 38.2 % | 34.4 % | 31.7 % | +2.7 |
| 2 (dog) | 30.50 / 30.50 | 38.5 % | 33.6 % | 31.8 % | +1.8 |
| 5 (dog) | 30.00 / 30.00 | 47.1 % | 42.8 % | 42.5 % | +0.3 |
| 6 (dog) | 32.08 / 32.08 | 34.8 % | 30.4 % | 31.7 % | -1.3 |
| 7 (dog) | 31.58 / 31.54 | 34.3 % | 29.9 % | 32.1 % | -2.2 |

- "Estimate's definition" removes 0.1 s per voiced clause from the raw silence (the pipeline keeps 50 ms at each clause edge and the estimate counts it as speech). This is an approximation.
- The planned total is within 0.04 s of the real total. The silence share differs by -2.2 to +2.7 points. **Measured margin required: at least 2.7 points** (five renders only), so a synthetic worst case of at most 32.3 % for a 35 % gate.
- The raw silence a listener hears is 2.2 to 6.7 points above the synthetic estimate. The owner feedback behind the 35 % figure ("Com" render, about 36 %) should be matched to one of the two definitions before the number is treated as a gate.

### Option (a): pacing

Pause redistribution alone cannot help: every failing case is pinned at the 30.00 s floor, so moving silence between gaps leaves the share unchanged. Only more speech time (a slower voice) lowers it.

walker4, slower voice applied to the whole video:

| Rate | Worst silence, 84 cases | Cases over 35 % | Margin to 35 % | Worst silence, 8 owner cases | Longest gap (84 / 8) | Most gaps over 900 ms | Total (s) |
|---|---:|---:|---:|---:|---|---:|---|
| 1.00 | 37.22 % | 6 | -2.22 | 34.77 % | 1068 / 995 ms | 3 | 30.00-34.88 |
| 0.97 | 35.42 % | 1 | -0.42 | 32.90 % | 1001 / 928 ms | 2 | 30.00-34.88 |
| 0.95 | 34.14 % | 0 | 0.86 | 31.58 % | 954 / 881 ms | 1 | 30.00-34.88 |
| 0.93 | 32.82 % | 0 | 2.18 | 30.21 % | 905 / 832 ms | 1 | 30.00-34.88 |
| **0.91** | **31.44 %** | **0** | **3.56** | 28.78 % | 854 / 781 ms | 0 | 30.00-34.88 |
| 0.90 | 30.73 % | 0 | 4.27 | 28.04 % | 828 / 755 ms | 0 | 30.00-34.88 |

- Minimum measured rate that meets the 2.7-point margin: **0.91** (0.93 gives 2.18). 0.95 passes the gate with only 0.86 points.
- Slowing only the cases above 33 % at 0.91 leaves a worst case of 32.65 % (margin 2.35), just short.
- Gap limits hold for walker4 at every rate (longest at most 1200 ms, at most 3 gaps over 900 ms).
- **It does not fix the other families.** At 0.91: walker2 42.3-55.7 %, flyer 39.1-54.3 %, swimmer 32.8-46.6 %, vehicle 37.5-53.4 %, static 42.6-54.5 %. Their gap limits are already broken at every rate (longest 1.4 to 1.8 s, more than 3 gaps over 900 ms in nearly every case). Their narration is too short for the 30 s floor.
- Not implemented today: the narration worker accepts only `text` and `voice`. A rate needs either an engine setting or a tempo step in the backend before planning, the same rate in both planned-length estimates, and a new cache key.
- Not verified: how a real voice sounds and measures at 0.91. The table assumes every voiced duration scales exactly by 1/rate.

### Option (b): walker4 gate at 37.5 % until real-voice measurements exist

- Synthetic worst case 37.22 %: margin **0.28 points**. All 84 and 8 owner cases pass.
- With the measured real-voice difference (+2.7) the worst real share could reach about 39.9 %. A gate that keeps the 2.7-point margin would be about 40 %.
- No code change except the constant and the tests.

### Recommendation

Option (a) at 0.91 for walker4, adopted only after one real-voice render at that rate (needs the rate control and a Modal spend approval) confirms the sound and the share. Until then keep the recorded failures as they are. Option (b) at 37.5 % does not carry the required margin.

---

## Original proposal (kept as history)

Purpose: meet the 35 % silence gate for `walker4` (`OWNER_DECISIONS_FILTER_SILENCE_20261203.md` item 5). Today 6 of 84 fallback fact-form cases fail at 35.1 to 37.2 %. This is a proposal for the owner; no template has been changed.

## Change

Only the long variant of the wish-beat pair changes. No code, slot, short variant or other beat changes.

- Short (unchanged): "Nắng sớm trải khắp khu vườn nhỏ."
- Long today: "Nắng sớm dịu dàng trải khắp khu vườn nhỏ."

## Candidates

All measured in memory over the 84 walker4 fact-form cases and the 8 age-60 owner cases. Every candidate has 12 words (the sentence cap), keeps each scene at 23 words or less, plans 30.00 to 34.21 s, raises no template or script error, and passes the 8 owner cases.

| Id | Long variant | Cases over 35 % | Highest share |
|---|---|---:|---:|
| **I (proposed)** | "Nắng sớm nhẹ nhàng trải khắp cả khu vườn nhỏ xanh tươi." | 0 | 34.9 % |
| F | "Buổi sáng, nắng nhẹ nhàng trải khắp khu vườn nhỏ xanh tươi." | 0 | 34.8 % |
| G | "Buổi sáng, nắng dịu dàng trải khắp khu vườn nhỏ xanh tươi." | 0 | 34.9 % |
| H | "Sáng nay, nắng nhẹ nhàng trải khắp khu vườn nhỏ xanh tươi." | 0 | 34.9 % |

Rejected because a case still fails: "Nắng sớm dịu dàng trải khắp cả khu vườn nhỏ xanh tươi." (1 case, 35.1 %), and shorter variants (1 to 3 cases).

I is proposed because it keeps the opening of the short variant ("Nắng sớm"), so the pair reads as one sentence in two lengths.

## Limits

- The margin is 0.1 percentage point, measured with the synthetic voice only. Real voice error is not measured.
- Measured in memory with `tmp/day43/walker4/try.py` (not tracked). The test suite was not run with the new wording.

## After approval

1. Replace the long variant in `deployment/modal/srs_v23/story_writer/fallback_templates.md` and in the sentence record that lists it.
2. In `tests/test_story_pacing.py`, remove the recorded walker4 failures (`SILENT_WITHOUT_TAIL`) so that every walker4 case must pass.
3. Update `evidence/SILENCE_SHARE_MEASUREMENT_20261203.md`, rerun the Modal tests.
