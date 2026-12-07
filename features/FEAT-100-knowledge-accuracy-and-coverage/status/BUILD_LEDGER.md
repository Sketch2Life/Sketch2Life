# FEAT-100 build ledger, R0 to R3 (approved 2026-11-28)

Plan: `../plan/PLAN_REV2.md`. Working on `feature/feat099-cpu-video-engine` over the uncommitted FEAT-099 work; no
commit, deploy, GPU run or real lookup. Test first, then code.

## Baseline before the first change

`tests/unit/test_parent_topic_suggestions.py`: 7 of 7 fail (they call a service shape that no longer exists). With
`test_learning_script.py` and `test_parent_activity_suggestions.py`: 7 failed, 107 passed. Whole unit run of FEAT-099
Rev 10: 10,459 passed, 73 failed, 10 skipped, 4 errors.

## Design chosen while building

- New contracts and routes; existing V1 shapes stay as they are.
- R0: `domain/subject_name.py` (whole names, accents), `domain/subject_kind.py` (rules without a model),
  `POST /api/parent/v1/topics/subject-resolution`.
- R1: workloads `parent.subject.resolve` and `parent.topic-subjects.suggest` on the shared Qwen worker, behind the
  existing off-by-default flag; `POST /api/parent/v1/topics/custom-subject-cards` with a stored fallback.
- R2: `domain/open_knowledge.py`, ports, service, Wikipedia adapter (silent without a contact), one workload
  `parent.knowledge.build`, SQL store with a migration.
- R3: facts always supplied by the backend (reviewed card, checked card, group, observation) and inserted word for
  word; stored plain lines in place of a refused or failed story; stored activity; topic warning from the resolution of
  the confirmed subject. Behind a flag, off until the worker is deployed.

## Rulings

| # | Ruling | Why | Cost if wrong |
|---|---|---|---|
| 1 | "hoa súng" and "bông súng" are exempt from the listed word "súng" in both word filters | a water lily story could never pass | a gun named like that slips through |
| 2 | Readings of typed subjects are kept in process memory, not the database | cheap to ask again | a restart asks the model again |
| 3 | A model's lookup name that is only part of the typed words is not used | "cá" for "cá sấu" is another animal | a longer lookup finds fewer pages |
| 4 | `parent.topic-subjects.suggest` is dispatched again (register and its test changed) | the owner's request replaces the earlier retirement | model cost for typed topics, behind the off flag |

## State at the pause

New tests of R0 to R2 and `test_learning_script.py` pass; worker tests 636 passed, 5 skipped; security check valid.
`test_openapi_contract_catalog.py` fails in 2 cases: one route too many before this work, and the 2 new routes are
catalogued but the expected count was not raised. The whole backend unit run was not repeated.

## Steps

| Step | State |
|---|---|
| R0 backend (matching, kinds, resolution route, water lily) | done: tests pass |
| R1 backend and worker (subject reader, typed topic cards) | done: tests pass; not deployed |
| R2 | **paused** by the owner's new request (AI pipeline plan). Built, tests pass (46): sentence rules (`domain/open_knowledge.py`), service, database store and migration `20261128_kn_0001`, Wikipedia source. Not built: worker workload `parent.knowledge.build`, its backend adapter, settings, ADR and SRS draft. Open: 2 lint findings in the new files (import order in the migration, one `try/pass` in a test, one long line in `tables.py`) |
| R3 and the app screens | not started; no app change was made for R0 or R1 either |
