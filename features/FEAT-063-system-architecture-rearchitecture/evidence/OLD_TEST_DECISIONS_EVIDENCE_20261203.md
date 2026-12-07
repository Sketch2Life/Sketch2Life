# Evidence: decisions on the old-test report (2026-12-03)

Approval: `approvals/TASK_APPROVAL.md`, "Decisions on the old-test report (2026-12-03)". Session model: Sonnet 5.5,
medium effort.

## 1. Rewrite safety and the legacy `story-revisions` route

- `LEARNING_UNSAFE` and `LEARNING_SAFETY_UNKNOWN` are now story safety errors.
- The legacy rewrite uses the logic of `reserve_story_rewrite`: a failed rewrite goes through
  `recover_failed_rewrite` (run returns to review, receipt closed with 502), same revision numbering and four-revision
  limit, and the Rev73 first-story recovery.
- Deviation: the 5 recovery tests could not pass byte-unchanged. Their fake session rejected the safety-receipt reads
  and their fixtures lacked the Rev73 hashes. Fixtures changed; existing assertions did not.
- Known gap (not fixed): the Rev73 first-story hash (`_parent_first_story_request_sha256`) does not cover
  `secondary_subjects`, which `story_first_start` appends after the v3 worker input, so recovery is refused for
  drawings with approved secondary subjects.

## 2a. Sentence completeness: does the writer's `_unfinished()` cover `completeness_rules`?

| Rule | Writer (`story_writer/checks.py`) | `HEAD` schema | Covered |
| --- | --- | --- | --- |
| Terminal punctuation after closers (`.!?…`) | `_unfinished` no; the caller requires `.` or `!` and rejects `?` and `…` | yes | partly |
| Dangling Vietnamese endings (12 words) | superset | superset | yes |
| Fields checked (story sections and narration) | narration only | also action | partly |
| Valid endings (`đến`, `cho`, `với`, `mà`, `từ`) accepted without false positives | no | no | no |
| Bare action stage direction accepted | no | rejects | no |
| Default unchanged without rules; `field:reason` diagnostics | not applicable | schema rejects first | no |

Result: partly covered. The opt-in `completeness_rules` gate was restored (additive; `HEAD` has no v4 producer, so it
is dormant). Three tests stay red because they need the unconditional completeness check of the `HEAD` schema removed,
which would weaken a check (owner question):
`test_completeness_v1_validator_accepts_supported_terminal_punctuation_and_closers`,
`test_default_story_output_normalization_unchanged_without_completeness_rules`,
`test_validator_failure_diagnostics_carry_field_path_and_reason_only`.

## 2b. Parent activity tests: retired and replaced

`backend/tests/contract/test_parent_ai_activity_routes.py` was rewritten for the `HEAD` activity-suggestions route.

| Retired | Guard now |
| --- | --- |
| `test_catalog_candidates_are_returned_without_a_modal_call` | `test_a_pinned_lesson_is_returned_without_a_model_call` (`HEAD` sends catalog candidates to the model) |
| `test_sparse_catalog_uses_sanitized_fallback_worker_input_and_returns_gated_drafts`; unit `test_route_worker_input_contains_only_sanitized_topic_and_coarse_age_band` | `test_a_catalog_without_a_match_returns_three_gated_drafts_from_a_sanitized_request` |
| `test_sparse_catalog_without_ai_capability_returns_catalog_items_without_modal` | behaviour not in `HEAD` (see below) |
| `test_no_catalog_and_disabled_ai_leaves_the_generation_receipt_retryable` | `test_disabled_ai_makes_no_call_and_records_the_failure` |
| `test_deterministic_draft_gate_rejection_is_cached_as_502`; unit `..._rejects_an_unsafe_draft_with_a_safe_diagnostic`, `..._requires_three_drafts_...`, `..._uses_the_requested_draft_count`, `..._accepts_one_valid_draft_when_parameterized_for_one` | `test_two_refused_answers_end_in_a_recorded_quality_rejection`, `test_a_draft_refused_by_the_gate_is_asked_once_more`, `test_fewer_than_three_drafts_are_refused_and_asked_once_more` |
| `test_modal_timeout_leaves_the_generation_receipt_retryable` | `test_a_failing_model_gives_no_activities_and_records_the_failure` (4 cases) |
| unit `test_route_gate_checks_unsafe_actions_in_every_draft_text_field` (7) | `test_the_draft_gate_checks_unsafe_actions_in_every_draft_text_field` (7) |
| unit `test_route_gate_rejects_an_empty_context_as_mismatched` | `test_the_draft_gate_rejects_an_empty_context_as_mismatched` |
| unit `test_route_fallback_without_a_topic_compares_with_the_label_the_worker_got` | no one-to-one replacement; the prepare and gate tests in `test_parent_activity_suggestions.py` cover most of it |
| unit `test_existing_context_dependent_quality_gate_stays_separate` | the quality gate is covered through the draft-gate and route tests above |

Behaviours of the retired tests that `HEAD` does not have: catalog items are not merged with AI drafts when the catalog
is sparse; with AI disabled the route answers 503 even when catalog candidates exist; the old cache-failure and
`retryable` assertions are not part of the `HEAD` flow.

Defect found and fixed: the `HEAD` draft gate did not check unsafe actions in `title`, `objective`,
`observation_notes` and `safety_notes`.

## 2c. `exclude_subjects` on the topic route

The drawing-subject route now passes the excluded subjects to the rotation repository. Excluded subjects are not shown
while at least three others exist. Covered by `test_parent_topic_suggestions.py`.

## 4a. Parent activity response fields against BR-34

`suggestion_set_id`, `expected_understanding_revision`, `activity_index` (selection request) and the eight provenance
fields of a list item (`source_lesson_id`, `source_lesson_version_id`, `source_content_sha256`,
`source_activity_index`, `match_reason`, `suggestion_set_id`, `suggestion_set_revision`, `suggestion_activity_index`)
are identifiers, revisions, a content hash, indexes and a reason text in the API response to the owning Parent. BR-34
restricts audit records to metadata; a search found no log or audit write of `match_reason`. Fields kept, contract test
updated.

## 4b. Teacher AI invalid body: 422 or 400

`features/FEAT-066-fe-ui-srs-full-review/evidence/notes/V3_T0_9_EVIDENCE_20261119.md`:

> Order notes: FastAPI validates the body before the handler runs, so a wrong-role caller with an invalid Teacher AI
> payload still gets 400 (the wire-equality tests use valid bodies; one test pins the 400).

and "invalid body is 400 first". The SRS error table lists 400 `INVALID_REQUEST`. Against a change: the comment in
`app.py` that the catalogued legacy Teacher AI routes keep 422 on purpose (`e27f6161`), the passing 422 tests in
`tests/contract/test_teacher_ai_request_limits.py` (`f2f69fbf`) and the web `aiWorkflowService.ts` mapping of 422.
The T-09 evidence says 400 but later work states 422, so nothing was changed (owner question; recommendation: keep
422). Three cases of `test_teacher_ai_invalid_body_is_400_before_the_guard` stay red.

## Legacy route consumers (static read of this checkout)

- `apps/mobile`: `ParentWorkflowScreen.generateStory` calls `parentWorkflowApi.generateStory`, which posts to
  `/api/parent/v1/ai/story-runs/{id}/story-revisions`, for the first story and for a rewrite.
- `apps/ui-mobile`: the rewrite button calls `rewriteStoryV1`, which posts to `/v1/story-runs/{id}/story-rewrites`.
  `generateStory` and `createStoryRevisionV1` use the legacy route, but no caller of these use-case methods was found.

Update (2026-12-03, relayed by the coordinating session): the owner now handles `apps/ui-mobile`, so no question for a
mobile teammate is needed. The rewrite button of `apps/ui-mobile` on this branch calls `story-rewrites`; the legacy
route stays, with the shared rewrite logic (decision 1 unchanged).

## 5. Owner decisions of 2026-12-04 and their application

### 5a. Teacher AI invalid body: 422 kept

Rule given: keep 422 if the T-09 contract does not state 400.

- The T0.9 plan (`features/FEAT-066-fe-ui-srs-full-review/plan/V3_T0_9_PLAN_DRAFT1_20261119.md`) states no status
  for an invalid request body; its status table covers scope refusals (403 and 404).
- The published route contract (`interfaces/http/openapi_contract.py`, Teacher AI sketch-deck operation) states,
  verbatim: `# This legacy route keeps FastAPI's own validation error body on 422.` and declares 422
  "Validation Error". `interfaces/http/app.py` states: "The catalogued legacy Teacher AI routes deliberately retain
  FastAPI's 422 validation contract."
- Two places do say 400 and are recorded here: the T0.9 evidence note ("a wrong-role caller with an invalid Teacher
  AI payload still gets 400") and the test itself. The SRS section 9.8 table lists `INVALID_REQUEST` under 400 and
  does not name these legacy routes.

Applied: the three cases are now `test_teacher_ai_invalid_body_is_422_before_the_guard` and also assert that the
answer holds only `loc`, `msg` and `type`. `tests/contract/test_t09_scope_guard_wire_equality.py`: 14 passed.

### 5b. Sentence completeness: tests not retired

Rule given: retire the three tests only if the report records that the writer's `_unfinished()` covers the
completeness rules. Section 2a records the comparison and its result is **partly covered** (narration only; valid
endings and a bare action stage direction are not matched). The condition is not met: the three tests stay.
