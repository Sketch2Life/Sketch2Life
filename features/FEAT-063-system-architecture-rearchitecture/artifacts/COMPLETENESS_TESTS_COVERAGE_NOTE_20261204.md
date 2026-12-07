# Sentence-completeness tests: coverage and owner choices

2026-12-04. This is a source and focused-test assessment, not a product requirement or a decision. The existing owner condition in `evidence/OLD_TEST_DECISIONS_EVIDENCE_20261203.md`, section 5b, says the three tests stay unless writer coverage of the completeness rules is established; that record found only partial coverage. The choices below need an owner decision before any change.

## What happens

`backend/src/sketch2life/application/services/story_output.py:64` validates the entire draft with `StoryRevisionDraftV1` before the optional versioned rule runs at line 69. The schema independently checks story sections, scene action and narration at `backend/src/sketch2life/contracts/schemas/ai_story.py:75`; its sentence check at line 167 uses a different dangling-word list and splits at every period, including decimal points. The versioned validator checks story sections and narration, not action, at `ai_story.py:96` and returns a field path and reason at line 111. The public normalizer converts validation failures to `STORY_OUTPUT_INVALID` at `story_output.py:70`.

The focused backend run produced three failures and all other tests in the three selected files passed. For the first failure, seven of 20 valid sentence fixtures are rejected by schema validation: `complete_ending_den`, `complete_ending_cho`, `complete_ending_voi`, `complete_ending_ma`, `complete_ending_tu`, `bare_action_stage_direction`, and `decimal_number_at_sentence_end`. The reported false-positive rate is 0.35 against 0.0. The decimal case is affected by the schema's period split; the others conflict with its dangling-word or action completeness checks.

## Per-test coverage and choices

### 1. Accepted punctuation, closers and valid fixtures

`backend/tests/unit/test_story_sentence_completeness_v1.py:96` protects zero false positives across the valid fixture set through the **complete normalizer with the v1 rule enabled**. Despite the test name, that includes legitimate word endings, a bare action direction, a decimal and the 900-character boundary, as well as punctuation and closers.

**Passing coverage today:** `deployment/modal/srs_v23/tests/test_parent_story_output_contract.py:378` checks the same fixture corpus against worker and backend reason helpers; for valid action it checks the worker's field-level helper. `test_parent_story_output_contract.py:427` separately accepts a bare action in the worker helper. `backend/tests/unit/test_ai_story_contracts.py:140` accepts some directional endings in the schema. These checks passed in the focused runs where selected. They do not prove the full backend normalizer accepts the seven rejected inputs. The helper parity check bypasses the backend schema, and the directional test uses different examples.

**Choices:** fix code to reconcile schema and versioned expectations while preserving agreed incomplete-text checks; update the test and fixtures to specify the stricter schema if that is the intended contract, explicitly deciding what to do with valid endings, decimal numbers and action directions; or retire it, losing the only identified full-path zero-false-positive fixture guard unless an equivalent replaces it.

### 2. Default normalization without optional rules

`backend/tests/unit/test_story_sentence_completeness_v1.py:128` protects acceptance and unchanged output for an unpunctuated opening when no rules are supplied. It fails because the unconditional schema rejects that opening first; the optional rule is not invoked.

**Passing coverage today:** `backend/tests/unit/test_story_output.py:384` checks that the runner forwards the version only for a v4 reservation and passes `None` for the rewrite case. It mocks the relevant call and does not check normalization of an unpunctuated opening. Conversely, `backend/tests/unit/test_ai_story_contracts.py:93` passes by asserting that the schema rejects an unpunctuated story paragraph. Thus no passing check identified preserves the old acceptance behavior; the current passing schema test explicitly protects the opposite.

**Choices:** change code to restore the old default acceptance, which would weaken or require redesign of the current unconditional schema check; update the test to assert the current default rejection and retain a separate test for rule selection; or retire it if old acceptance is intentionally abandoned, leaving the runner forwarding check but no direct assertion of this exact default normalization outcome.

### 3. Field-and-reason-only diagnostics

`backend/tests/unit/test_story_sentence_completeness_v1.py:136` protects the direct v1 validator's exact `story.opening:DANGLING_VI_ENDING` diagnostic and ensures the sentinel story text is absent. It fails during `model_validate` at line 140, before reaching the validator or either diagnostic assertion. It does not test what the public normalizer emits or logs.

**Passing coverage today:** `deployment/modal/srs_v23/tests/test_parent_story_output_contract.py:271` checks that worker diagnostics identify the opening as incomplete without echoing its text. The worker fixture test at line 410 checks worker field/reason pairs; it was inspected but not run in this task. These are separate worker APIs, not a test of the backend validator's exact error string. `story_output.py:70` also limits the normalizer's warning to the exception type and returns a generic error, but that source check is not a passing test of the direct validator. No passing test identified asserts the backend's exact field/reason and absence of input text.

**Choices:** change code or the validation boundary so a schema-accepted draft can reach the v1 error path, while retaining the current schema's intended protections; update the test to exercise the direct validator independently of the prior schema check and separately verify the public error boundary, if that is the desired contract; or retire it, losing the identified direct backend diagnostic and non-disclosure assertion unless replaced.

## Recommendation

Keep the three tests for now and ask the owner to resolve the competing contracts. Prefer a scoped code fix for the seven false positives, and update the default and diagnostic tests to reflect the chosen validation boundary only after agreeing whether unpunctuated default prose must be rejected and whether direct v1 diagnostics remain a supported contract. Preserve explicit rejection coverage for genuinely incomplete text; do not remove the schema check wholesale merely to make these tests green. This recommendation does not authorize implementation or retirement.

## Verification and limits

- `backend/.venv/Scripts/python.exe -m pytest -p no:cacheprovider backend/tests/unit/test_story_sentence_completeness_v1.py backend/tests/unit/test_ai_story_contracts.py backend/tests/unit/test_story_output.py -q`: three failures, all in the named file; the remaining selected cases passed. System Python had no pytest; the repository backend environment was used.
- The three selected worker tests at `test_parent_story_output_contract.py:378`, `:427`, and `:271` passed. No worker deployment, model call, database, network or full suite was run.
- Fixture classification was checked locally against both normalization and schema validation. Findings describe this checkout and selected checks, not every possible test or deployed behavior.
