# Plan: backend answers the teacher web needs for the safety filter, 2026-12-03

Feature: FEAT-063. Status: **REVISION 3 WITH AMENDMENT, AWAITING_APPROVAL**; revision 2 (SHA-256 `F9966200...6DD5`) was approved and W1 is built (revision 1, SHA-256 `088C33B0...E269`, was approved and is partly implemented in commit `6ced7d19`). Implementation needs an approval line in `approvals/TASK_APPROVAL.md` that names the SHA-256 of this file. Follows `WEB_TEACHER_FILTER_GAPS_PLAN_20261203.md`, which could fix only W4 (commit `bbc35608`). Basis: `tmp/day43/TERRA_WEBGAPS_REPORT.md` (local); the facts used here were re-read in the source. Paths are under `backend/src/sketch2life/`.

## Findings

| Gap | Today |
|---|---|
| W1 | A malformed drawing safety answer raises the generic `DRAWING_ANALYSIS_FAILED` (`infrastructure/story_inputs/modal_adapters.py`), the same code as unrelated analysis failures. |
| W2 | A used retake and other states that refuse a drawing share one 409 code (`_artwork_slot`, `infrastructure/persistence/parent_story_repository.py`); the run answer holds no retake budget. |
| W3 | The one picture re-check after an unknown video frame answer happens inside the running job (`infrastructure/story_video/video_safety.py`); no client answer shows it. Drawing recovery is a Parent route; a Teacher gets 404 there. |
| W5 | Video generation with no adapter answers 503 `PROVIDER_UNAVAILABLE` after every ownership, state and cap check and before a generation row is created (`infrastructure/story_video/repository.py`). |

## Changes

| ID | Backend | Teacher web |
|---|---|---|
| W1 | New run error code `DRAWING_CHECK_UNKNOWN`, used only where the safety answer is malformed. The G1 evidence stays `UNKNOWN` / `DRAWING_CHECK_MALFORMED`; the code is not a refusal code, so the drawing is not deleted and retake and retry behave as today. | Text: the picture could not be checked; upload it again if a retake is left, otherwise cancel and start a new run. |
| W2 | Additive boolean `artwork_retake_available` in the run answer, computed by the same rule as `_artwork_slot` (one rule, not a copy). No error code changes. | The upload action is not offered when it is false after a refused or failed drawing; the existing alert says the retake is used and to cancel and start a new run. |
| W3 | **Not built** (proposed). Showing the re-check needs a new projection read of receipts for a step of a few seconds inside a job that the screen already shows as being checked. See the open decision. | None. |
| W5 | No contract change. A test proves that this 503 writes nothing and keeps the video attempts. | On the generate-video action only: for 503 `PROVIDER_UNAVAILABLE`, text that the video could not be started, the script and the remaining attempts are kept, try again later. Other 503 answers keep the generic text. |

## Compatibility

- Both backend changes are additive for clients: a client that does not know the new code shows its generic failure; the new field is ignored by a tolerant reader.
- The Parent mobile app is owned by a teammate and is not edited. The implementer reads its run parser and its error mapping and reports whether an unknown field or code would be rejected. If it would, that change waits and is reported to the owner.
- OpenAPI and the response schema are updated for the new field. No migration and no new stored data: the error code uses the existing run error column and the field is computed.

## File allowlist

`infrastructure/story_inputs/modal_adapters.py`, `domain/drawing_input_safety.py`, `infrastructure/persistence/parent_story_repository.py` (run projection and `_artwork_slot` only), `contracts/schemas/parent_story_runs.py`, the Teacher run response mapper (listed in the report before it is edited), `interfaces/http/openapi_contract.py`, `apps/web/src/**` (text in existing alert elements, the offered actions and types; no visual change), and tests under `backend/tests/` and `apps/web/src/`.

## Acceptance

- W1: a malformed safety answer gives the new code and `UNKNOWN` evidence; every other analysis failure keeps its code; the drawing is kept; an earlier refusal of the same bytes still wins.
- W2: replaced by the acceptance of the section "Revision 3 amendment" below.
- W5: after the 503, the run revision, the script and the used attempts are unchanged and no generation row exists; the web shows the new text only for that action and code.
- No response gains a code, reference or text typed or drawn by anyone.
- Backend unit suites for story inputs, runs and video show no new failure against a baseline taken before the change; web `tsc`, lint and Vitest pass; the OpenAPI contract test passes. PostgreSQL tests for the run projection are run by the coordinator on a throwaway database.
- New Vietnamese strings are listed for the owner's review.

## Open owner decision

- **W3:** leave the re-check invisible (proposed), or plan a "checking again" state with its own projection and tests.

## Not in this plan

Parent mobile changes, alert routing, any new safety rule or checker, visual changes.

## Revision 2: scope extension for W1 and W2

The first implementation run found that W1 and W2 cannot be completed inside the file allowlist of revision 1. Added to the allowlist (paths under `backend/src/sketch2life/`):

| File | Needed for |
|---|---|
| `application/ports/parent_story_runs.py` | W2: the run records carry `artwork_retake_available` |
| `interfaces/http/routers/parent_story_runs.py` | W2: the response mapper sends the field |
| `infrastructure/story_inputs/runner.py` | W1: an earlier refusal of the same bytes also wins on the failure path |

Conditions set by the owner:

1. The `runner.py` change has a test that an earlier refusal of the same bytes still wins over a malformed (`UNKNOWN`) answer.
2. The new field goes through the port and the router without a second copy of the `_artwork_slot` rule.
3. `infrastructure/ai/drawing_analyzer_modal.py` keeps the old code `DRAWING_ANALYSIS_FAILED` on purpose and is not edited. `ModalDrawingAnalyzer` is built only in `interfaces/http/app.py` `_build_drawing_analyzer`, for `modal_dev` in `local` or `test`; it is not the Teacher drawing upload path. Source check of 2026-12-03: in the same `create_app`, the later `combined` + `local`/`test` + `modal_dev` block assigns `ModalParentDrawingAnalyzer` to the same `app.state.drawing_analyzer`, and `routers/parent_ai.py` imports only `discard_drawing_objects` from the old module. So this check found no route that reaches the old class at run time.

Still to build under revision 1: the Teacher text of W1, and W2 as a whole. The changelog entry `artifacts/STORY_RUN_CONTRACT_CHANGELOG.md` is brought up to date in the same commit. Everything else of revision 1 is unchanged.

## Revision 3: the Teacher response schema (W2)

The Teacher run response has its own model, which no allowlist named. Added to the allowlist:

| File | Needed for |
|---|---|
| `backend/src/sketch2life/contracts/schemas/teacher_story_runs.py` | W2: `TeacherStoryRunResponseV1` gets the additive boolean `artwork_retake_available` |

A search of the source for `TeacherStoryRunResponseV1`, `TeacherStoryRunRecord` and `_artwork_slot` found no further file that W2 has to change beyond the allowlist of revisions 1 to 3. The conditions of revision 2 stand. The changelog entry covers both response contracts.

## Revision 3 amendment: "not computed" is null, not false (W2)

Set by the owner's review of revision 3 (SHA-256 `FC0672F5...F982`). Where it differs from an earlier section, this section governs.

- In both response contracts, `contracts/schemas/parent_story_runs.py` and `contracts/schemas/teacher_story_runs.py` (`TeacherStoryRunResponseV1`), the field is declared `artwork_retake_available: bool | None = None`.
- `null` means "not computed": a fixture run written before DDL-B2 (no occurrence), or any projection path that cannot apply the `_artwork_slot` rule. It is never turned into `false`.
- The Teacher web hides the upload action only on an explicit `false`. On `null` it keeps today's behaviour; the backend stays the authority and still refuses a used retake with its 409.
- W2 acceptance, replacing the earlier one: the field is `true` where an upload would be accepted as a retake, `false` where it would be refused for a used retake, and `null` where the rule cannot be applied; tested across the states of `_artwork_slot`, plus one pre-DDL-B2 fixture run that answers `null` and a web test that `null` keeps the upload action.
- The changelog entry in `artifacts/STORY_RUN_CONTRACT_CHANGELOG.md` records the field as nullable in both contracts. Its present words "compatibility default is `false`" are corrected in the implementation commit.
