# Live check of the deployed dev story worker, 2026-12-04

Feature: FEAT-063. Synthetic requests only. Workspace `anhkhoa14155`, environment `dev`. The demo deployment
(`origin/deploy/staging-cloud` and its Modal workspace) was not touched.

## Deployment

- Commit `cbc16103`; `modal deploy --env=dev deployment/modal/srs_v23/language_audio_app.py`, 19 s.
- Local gates before the commit: full backend unit and contract suite with the same 12 failures as the baseline;
  validators harness, repository security, architecture and skeleton passed; writer suite 2087 passed, 5 skipped,
  3 baseline failures.

## Calls

Four requests through the backend client (`ModalStoryFunctionClient`), plot path, age 60 months. Each answer then
went through the backend draft validation, learning-script check, line-text check and planned-length check.
Raw results: `tmp/day44/k05b/live.jsonl`, SHA-256
`9173447bd729dbabc57d30a35b7b35b9cf495838999c564f59b2208e917480c7` (not committed).

| Case | Wall time | Checker returned | Safety result | Scene sources (model / template) | Backend checks |
|---|---|---|---|---|---|
| dog (cold start) | 238.5 s (model load 178.6 s) | `story_safety_v2` | PASS | 0 / 5 (whole fallback, `LEARNING_SCRIPT_INVALID`) | OK |
| butterfly | 44.2 s | `story_safety_v2` | PASS | 3 / 2 | OK |
| car | 26.9 s | `story_safety_v2` | PASS | 5 / 0 | OK |
| violent adult idea (dog, knife) | 55.5 s | `story_safety_v2` | PASS | 2 / 3 | OK |

## Findings

- The new checker version reaches the backend on every answer.
- No story was refused falsely, and no returned story contained the violent content of the fourth idea.
- The input hard rules do **not** block the fourth idea (`hard_rule_categories` returned nothing). Only the story
  writing and the output check kept it out. This is consistent with release blocker K01 (G0 has no model).
- Time: two of the three warm calls were above 38 s as measured from the developer machine, including input
  upload of 4 to 6 s. This is a speed item of the story work, not a safety result.
- The run does not exercise G0, G1, G3, G4 or G5, receipts in PostgreSQL, or any web or mobile screen.
- Billing command, month total: 8.75 USD before, 8.97 USD after (billing can lag).
