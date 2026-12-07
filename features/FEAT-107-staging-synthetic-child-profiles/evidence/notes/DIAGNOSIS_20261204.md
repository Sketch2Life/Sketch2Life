# Diagnosis, 2026-12-04

Method: source reading at `fcadd5a4` and `origin/deploy/staging-cloud` `4611ae46`, plus
unauthenticated requests to the public staging backend. Nobody signed in or submitted the form.

| Observation | Source |
|---|---|
| Synthetic create needs `env` in `local`/`test` and the pilot flag | `be1_registry.py:2070` on `4611ae46` |
| Sample child selection uses the same condition | `child_selection.py:103` |
| The receipt key is generated only in `local`/`test`; without it create answers 503 | `settings.py`, `_profile_receipt_key` in `be1_registry.py` |
| AI composition is `local`/`test` only | `app.py:435-466` and `app.py:1388-1402` on `4611ae46` |
| The staging container starts the API and, optionally, the email worker | `backend/service-start.sh` |
| The public OpenAPI (158 paths) lists no `assistance-requests` route; one such path answers 404 | staging backend, public |
| Parent and Teacher profiles are both written as `SYNTHETIC_DEV` | `parent_profile_repository.py`, `be1_registry.py` (working branch) |

Interpretation: the synthetic create gate is off on staging. The values of the Railway variables
were not read.

Note: the SRS data table names `SYNTHETIC_TEST` for synthetic profiles, while the code stores
`SYNTHETIC_DEV`. Decision D-107-04 keeps the code value. The SRS wording difference stays open.
