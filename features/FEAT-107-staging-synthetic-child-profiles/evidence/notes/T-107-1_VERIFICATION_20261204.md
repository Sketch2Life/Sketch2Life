# T-107-1 verification, 2026-12-04

Base `1f997bf9`, change made on `feature/staging-synthetic-child-profiles` and committed on
`feat/admin-ai-lesson` (D-107-10). Local run only;
nothing deployed.

## Diff

`.env.example`, `infrastructure/config/settings.py`, `interfaces/http/openapi_contract.py`,
`interfaces/http/routers/be1_registry.py`, `tests/unit/test_age_provenance_columns.py`,
`tests/unit/test_profile_create_modes.py`, `tests/unit/test_profile_receipt_hmac.py`
(7 files, 160 insertions, 13 deletions), plus the FEAT-107 records.

## Tests

Focused run, 160 passed: `unit/test_profile_create_modes.py`, `unit/test_profile_receipt_hmac.py`,
`contract/test_profile_create_contract.py`, `unit/test_settings_security.py`,
`contract/test_m2_s1a_teacher_routes.py`, `unit/test_be1_scope_guard_404_403.py`,
`unit/test_age_provenance_columns.py`, `unit/test_parent_profiles_service.py`,
`contract/test_profile_move_route.py`.

The full backend suite was not run.

## Failures that exist without this change

| Check | Result |
|---|---|
| `contract/test_openapi_contract_catalog.py`, two operation count tests | Fail (366 mounted against 364 expected); reproduced on an untouched copy of the base |
| `contract/test_parent_profiles_routes.py`, two Firebase diagnostics tests | Fail; reproduced on the untouched base |
| mypy on the touched modules | 3 errors (a duplicate setting in `settings.py`, two in `be1_registry.py`), present on the base |
| ruff on the touched files | 4 E501 in `settings.py` and 1 I001 in `test_age_provenance_columns.py`; the same five on the base copy |

## Acceptance criteria

| ID | State |
|---|---|
| AC-107-01..05, AC-107-07 | Covered by local tests |
| AC-107-06 | Covered at the selection gate (`synthetic_gate_from_settings` stays disabled on opted-in `staging`) |
| AC-107-08 | Met by the diff list above |
| AC-107-09 | Not run: needs the deployment |
| AC-107-10 | Met: `STAGING_GATE_AUDIT.md`; Railway variable presence not checked |

## Repository checks

Run on 2026-12-04 from the worktree root, all exit 0: `tools/validate_harness.py`,
`tools/validate_repository_security.py`, `tools/validate_architecture.py`,
`tools/validate_skeleton.py`, `git diff --check`.
