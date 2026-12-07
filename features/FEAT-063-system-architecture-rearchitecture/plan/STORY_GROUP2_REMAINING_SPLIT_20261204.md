# Group 2 (story and AI): remaining work by difficulty, 2026-12-04

**Status:** E1 to E3 approved to start (see `approvals/TASK_APPROVAL.md`). All other jobs await approval.

Feature: FEAT-063. Stages S0 to S5 of `STORY_SCRIPT_THINKING_PLAN_20261203.md` are implemented. Stage S6 (live run)
has not run. The web test of the safety filter on 2026-12-04 passed 7 of 8 cases on the web; the eighth is covered by
unit and contract tests only.

## Known facts

- Warm story time: median 28.4 s in the second 20-case round; 2 of 3 warm calls in the live check of 2026-12-04 were
  above the 38 s limit, measured from the developer machine.
- Second round story sources: 10 model, 3 mixed, 7 template, none lost.
- Cold load of the shared engine: about 185 to 210 s.
- First 20-case round: listing concrete things took 41 % of the timed model call time.
- Wording: the web test story of 2026-12-04 reads in broken pieces, with fact sentences between story sentences.
- Vehicle and static subjects still mostly use the template.
- Modal spend reported on 2026-12-04: 9.60 USD. Ask point 11 USD, cap 14 USD.

## Easy (Codex, `gpt-6.1-terra` medium)

| Id | Job | Done when | Modal spend |
|---|---|---|---|
| E1 | Separate timers and one request identifier for the drawing and story steps | Logs give both durations; codes and counts only | none |
| E2 | Runner and report for stage S6: spend estimate, 60 cases, scorecard table, 20-story grading sheet for the owner | Offline run on stored drafts produces the report and the sheet | none |
| E3 | List what the three red sentence-completeness tests still protect that no other check covers | Short note for the owner decision; the tests are not changed | none |

## Medium (Sonnet 5.5 medium; `gpt-6.2-sol` only with permission for the job)

| Id | Job | Done when | Modal spend |
|---|---|---|---|
| M1 | Smoother narration: no fact sentence that breaks the action, no filler sentence | Offline replay shows the pattern gone; writer suite without new failures; no safety rule changed | none offline |
| M2 | Warm story under 38 s: fewer listing calls, fewer rewrites, the single fact draft | Call counts fall in replay; a live check confirms the time | live check, ask first |
| M3 | Fewer template stories for vehicle and static subjects | Replay shows more model or mixed scenes for these families | none offline |
| M4 | Keep-warm for the 2026-12-12 window with automatic shut-off, one per run, daily cap | Tests for the shut-off and the cap; not switched on | none until the window |

## Hard (Opus or Fable, only after the owner permits the job)

| Id | Job | Done when | Modal spend |
|---|---|---|---|
| H1 | Shorter cold start of the shared engine (start-up phases, reuse of start-up artefacts or snapshot) | Measured cold load falls, or a documented reason why not | yes, ask first |
| H2 | Only if S6 misses its gates: raise first-pass story validity (goal, grounding, repair feedback) | Gates M1, M2, M4, M8 and M9 met on the 60 cases | yes, ask first |

## Coordinator

| Id | Job | Note |
|---|---|---|
| C1 | Stage S6 live run, then the owner grades 20 stories | Plan estimate for full runs is about 8 USD, which passes the ask point: needs a new spend approval |

## Order and limits

1. E1, E2 and E3 first. 2. M1, M3, M2 one after another, because they edit the same story writer files. M4 is
independent. 3. C1 after M1 to M3. 4. H1 and H2 only when permitted.

Not in this list: duck and chicken in the story writer (after the demo, not approved), deployment, push, safety rule
changes.
