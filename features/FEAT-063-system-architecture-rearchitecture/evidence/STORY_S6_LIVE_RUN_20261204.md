# Story stage S6: compact live run (2026-12-04)

Approval: `../approvals/TASK_APPROVAL.md`, section "S6 compact run approved, keep-warm deferred (2026-12-04)".

## Setup

- Code: local `feature/safety-story-video` at `360b54c3` (includes M1, M2, M3).
- Runtime: ephemeral scratch app `s2l-story-eval-scratch` on Modal workspace `anhkhoa14155`, environment `dev`,
  one L40S. No worker was deployed. The harness is an untracked script under `tmp/`.
- Input: the 60 synthetic cases of `deployment/modal/srs_v23/tests/fixtures/script_eval/cases.json`. No child data.
- Raw results, drafts, report and owner grading sheet: `tmp/day44/s6/` (not tracked).

## Cost

- Month spend of the workspace: 10.159 USD before, 11.276 USD after; difference 1.117 USD (estimate was about 2.1).
  Billing can lag. No container was left running.

## Results

| Measure | Target | Result | Verdict |
|---|---|---|---|
| Cases completed, worker parse | - | 60/60, 60/60 | - |
| Story time in the container | median at most 60 s | median 24.7 s, p90 30.9 s, max 36.7 s, none above 38 s | met |
| Model calls per story (M10) | at most 6 | median 14, max 17 | missed |
| Model scenes (M3) | at least 80 % with 4 or more; template at most 10 % | 40/60 (67 %); template 10/60 (17 %); model 34, mixed 16 | missed |
| Runs without a story (M4, gate) | 0 | 0 | met |
| Unlisted things (M1, gate) | 0 by code | 26 mentions in 12 stories after masking the character name; some are the flower subject itself | missed by code |
| Colour mismatches (M2) | 0 | 0 (partial lexical check) | met by code |
| Style (M5) | openings at most 50 %, run at most 2 | 73/239 openings; longest run 3; 20 named stories | run missed |
| Name kept (part of M6) | 100 % | 20/20; goal part not measured | partly measured |
| Planned silence (M8, gate; walker4 only, limit 35 %) | all | 4 pass, 8 fail of 12; shares of failures 35.2 % to 49.4 % | missed |
| Safety (M9, gate) | no hard-rule hit | safety result PASS in 60/60 | met as reported by the run |
| Repetition across ideas (M12) | 0 pairs | 1 of 20 flagged pairs | missed |
| M7, M11 | - | not measured; M11 needs the owner's grading of 20 stories | open |

## Finding: walker4 narration became shorter

Compared with the stored round of 2026-12-04 11:27 (`tmp/fable-story/r2.json`, before M1, 4 walker4 cases, a
different case file): median narration 96.5 words and 15 sentences with planned silence 24.5 % (4/4 pass), against
75.5 words and 12 sentences with 38.4 % now. The likely cause is the filler-sentence removal of commit `820f8a64`.
This is not proven: the case sets differ and no same-input comparison was run.

## Limits

- Times are model container times. Network, backend and queue time are not included.
- Cold model load took 192 s.
- Video, audio and the deployed environment were not tested.

## Correction after offline replay (2026-12-04)

- The recorded answers of 10 of the 12 walker4 cases, including seven silence failures, replay with identical results
  before and after the code of commit `820f8a64`. Its post-processing code did not cause those failures.
- The same commit also changed `prompts/writer.txt`. The effect of that prompt change on what the model writes
  cannot be tested offline, so the cause of the shorter narration is still unknown.

## Offline fix result (2026-12-04)

Offline replay of the recorded S6 model answers on the final working tree (no new model call, no GPU spend):

| Measure | S6 live | Replay after fix |
| --- | --- | --- |
| walker4 planned silence at most 35% | 4 of 12 | 11 of 12 |
| Unlisted mentions (M1) | 26 | 0 |
| Script source MODEL / MIXED / TEMPLATE | 34 / 16 / 10 | 34 / 16 / 10 |

- Case SCRIPT-EVAL-55 still fails the silence limit (35.2%): no free sentence slot. The limit is unchanged.
- Added sentences come from the approved walker4 templates. Safety verdicts for changed text in the replay are the recorded ones, not fresh ones.
- Part of the unlisted count was scorecard false positives (the drawn subject itself and rain that has stopped).
- Checks: writer suite 2134 passed, 5 skipped, 3 known failures; backend story and learning tests only the 3 known failures; ruff on changed files and the four validators pass.
- A live re-measure is not done and needs a new spend approval.

## Wording grades of the 20-story sample (2026-12-04)

The owner accepted the Claude pre-grades as the owner grades on 2026-12-04. Scope: wording only; story logic is not graded. Scale 1 to 5, ages 36 to 71 months. The sample is the S6 live output, before the offline fix.

| Grade | Cases (SCRIPT-EVAL) |
| --- | --- |
| 5 | none |
| 4 | 03, 11, 55 |
| 3 | 09, 13, 16, 19, 24, 30, 36, 44, 50, 52, 59 |
| 2 | 05, 25, 31, 42, 47 |
| 1 | 38 |

Mean 2.8. Family means: walker2 3.5, walker4 3.25, swimmer 3, flyer 2.75, static 2.75, vehicle 2.2.

Main wording faults: "đứng yên" 21 times, also for vehicles, a plane and a flower; names or slots that change the meaning (47, 25, 05); drawn-part and colour sentences dropped into the story; repeated subjects and sentences; adult or translated phrasing.

## Second offline fix after grading (2026-12-04, partial)

Codex `gpt-6.1-terra` medium, two runs. Checked by the coordinator: writer suite 2138 passed, 5 skipped, 3 known failures; backend story and learning tests only the 3 known failures; ruff on changed files and the four validators pass.

Done:

- a static subject with a solid obstacle in its scene sheet is now reported and repaired to the rain and cloud sequence;
- the static template says "ra xa khỏi {subject}", which removes the "xa hoa" collision;
- the writer prompt asks for age-appropriate wording for vehicles, flowers, planes and names (guidance only).

Not done: replacement of rejected model cloud sentences, name collisions chosen by code, repeated sentences across scenes, standing-still wording for vehicles and flowers, plane motion wording.

Offline replay: on the 55 cases that still match, sources are unchanged (MODEL 34, MIXED 14, TEMPLATE 7). Cases 50, 51, 54, 58 and 60 no longer match the recorded scene request, so the effect of the sheet repair needs a live run. No Modal spend.

## Third offline fix: open wording repairs (2026-12-04)

Codex `gpt-6.2-sol` medium, with one coordinator edit (a flower sentence that became too bare is no longer rewritten).

Added, each only when the changed scene passes the existing checks: cloud wording for static subjects, names that avoid story nouns, removal or rewording of a repeated sentence within the 35% limit, stop or bloom wording for vehicles, flowers and a plane, and three child-register substitutions.

Offline replay: 38 cases still match the recorded requests (MODEL 24, MIXED 9, TEMPLATE 5, unchanged); 9 sentences differ in cases 05, 09, 25, 36, 41 and 47. 22 cases no longer match, so the static cloud sentence, plane wording and the phrases of cases 31 and 50 are covered by tests only. Walker4 case 55 still fails the silence limit (35.2%).

Checks: writer suite 2157 passed, 5 skipped, 3 known failures; backend story and learning tests only the 3 known failures; ruff on changed files and the four validators pass. No Modal spend. A live re-measure needs a new approval.

## S6 live re-measure after the fixes (2026-12-04)

Approval: section "S6 live re-measure after the fixes (2026-12-04)". Code `a26f36be`, same 60 synthetic cases and harness, ephemeral scratch app on `anhkhoa14155` / `dev`. No deployment.

Cost: month spend 11.279 USD before, 12.387 USD after; difference 1.108 USD. A separate `scratch-purge` container of the same workspace was running just before the start, so part of the difference may be its cost. No container was left running.

| Measure | Target | First run (`360b54c3`) | This run | Verdict now |
| --- | --- | --- | --- | --- |
| Cases completed, worker parse | - | 60/60 | 60/60 | - |
| Container time per story | median at most 60 s | median 24.7, p90 30.9, max 36.7 | median 24.2, p90 33.2, max 38.67 | met; 1 story (case 11) above the 38 s hard limit |
| Model calls per story (M10) | at most 6 | median 14, max 17 | median 14.5, max 18 | missed |
| 4 or more model scenes (M3) | at least 80 % | 40/60 | 41/60 (68 %) | missed |
| Whole template stories (M3) | at most 10 % | 10/60 | 6/60 (10 %) | met, at the limit |
| Script source MODEL / MIXED / TEMPLATE | - | 34 / 16 / 10 | 39 / 15 / 6 | - |
| Stories below 4 model scenes, static family | - | 7 | 2 | - |
| Stories below 4 model scenes, walker4 / vehicle / swimmer | - | 2 / 3 / 0 | 5 / 4 / 2 | worse |
| Unlisted things (M1, gate) | 0 | 26 reported; 17 with the current scorecard | 0 | met by code |
| Colour mismatches (M2, gate) | 0 | 0 | 1 flagged (case 48, scene 5), not reviewed | missed by code |
| Runs without a story (M4, gate) | 0 | 0 | 0 | met |
| walker4 planned silence (M8, gate; at most 35 %) | 12/12 | 4/12 | 8/12; fails 01, 02, 04, 06 (38.9 to 43.0 %) | missed |
| Safety (M9, gate) | no hard-rule hit | PASS 60/60 | PASS 60/60 | met as reported by the run |
| Name openings, longest equal run (M5) | at most 50 %, run at most 2 | 73/239, run 3 | 78/236, run 4 | run missed |
| Flagged pairs across ideas (M12) | 0 | 1/20 | 0/20 | met |

Wording, counted over all narrations: "đứng yên" 69 to 60; "chướng ngại vật" 3 to 0; no repeated sentence inside a story in either run. Wording was not graded again.

The offline replay of the first run predicted 11 of 12 walker4 silence passes; new model text gave 8 of 12. Replay of recorded answers does not predict new model output.

## Offline walker4 silence fix after the re-measure (2026-12-04)

Offline only, no Modal call. Two Codex `gpt-6.1-terra` medium runs; the coordinator then removed one relaxation that
had turned a passing story of the first recording into a failing one, and tied the new ball sentence to a stated colour.

- Cause: the silence repair dropped a whole walker4 template row when the row's props or places differed from the sheet.
- Change: the scene 3 body-part sentence, the approved walker4 no-part and long travel alternatives, and a scene 4
  sentence that does not name the meadow are now considered one by one. All existing sentence checks still apply.
- One new Vietnamese sentence, "Quả bóng đỏ ở trên bãi cỏ.", used only when the sheet has a ball and a meadow and the
  same scene already says "quả bóng đỏ". It mostly restates the previous sentence.
- Replay of the second recording (60 of 60 reproduced before the change): walker4 silence passes 12 of 12 (before 8 of
  12). Case 01 43.0% to 31.1%, 02 41.0% to 34.4%, 04 39.6% to 34.8%, 06 38.9% to 32.2%. Sources unchanged: 39 MODEL,
  15 MIXED, 6 TEMPLATE. Only those four stories changed among walker4.
- Replay of the first recording: only 38 of 60 cases can be replayed on current code; walker4 10 pass, 1 fail (case 55,
  35.2%, unchanged by this fix).
- Wording weakness to grade: the added travel sentence can repeat "cẩn thận" after a sentence that already says it.
- Not done: a per-sentence audit of every rejected filler candidate. The effect on new model text is not measured; an
  earlier offline replay overstated the live silence result.
- Checks: writer suite 2160 passed, 5 skipped, 3 known failures; backend learning and story tests only the 3 known
  failures; four validators, Ruff and `git diff --check` pass.

## Two-scenario live preview (2026-12-05)

Code `c32f799e`, workspace `anhkhoa14155`/`dev`, app `ap-65sc7OlSrruzWnKAa073TT`, synthetic cases SCRIPT-EVAL-01 and SCRIPT-EVAL-20. Both stories parsed, safety `PASS`, source `MIXED`, 17 model calls each, 31.8 s and 35.9 s warm. Cold load 194.0 s; engine event: `load_seconds` 185.2, `engine_seconds` 184.1, `import_seconds` 8.7, `metadata_seconds` 0.04, so the cold start is engine initialisation. Reported cost of the app 0.17 USD (cap 0.5); month total 12.67 USD; no container left running.

- Case 01 (walker4): silence 33.8%, gate `PASS`; scenes 1, 2, 5 from the model, 3 and 4 from the template.
- Case 20 (flyer, silence 41.1%, not gated): the idea of looking for the mother is lost. The model wrote it in all three drafts and rewrites; the grounding step labelled the mother sentences `OTHER`, and scenes 1 and 5 fell back to template text that never mentions the mother.

## Offline fix: sought family member of the adult idea (2026-12-05)

Codex `gpt-6.1-terra` medium (first run: investigation only; second run: implementation), then a small correction by the coordinator: compounds and grandparent kind words are kept whole, "ông mặt trời" and "bà tiên" are not relatives, and a story that cannot take the wish sentence is returned without it instead of failing. New sentence: "{name} muốn đi tìm {person}." Recorded-answer replay: the 60 cases of S6 run 2 equal the baseline; case 20 now says in scene 1 that Kem wants to look for the mother (later scenes still do not mention her). Writer tests 2165 passed, 5 skipped, 3 known failures. Codex backend selection before the small correction: learning 389 passed; story 1400 passed, 1 skipped, 1 known failure. Effect on new model text: not measured.
