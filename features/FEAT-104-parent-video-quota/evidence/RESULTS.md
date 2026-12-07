# FEAT-104 results (2026-11-29)

Source: `origin/feature/fe-mobile-remediation` at `9ccbc4d7`, compared at `f6d967b0`. Committed and pushed after these checks, on the owner's word.

## What was taken

- Backend: `billing_quota_admission.py`, the additions of `quota_commerce.py`, `composition.py` and
  `sweep_worker.py` as on the source branch; the settings and `app.py` hunks by hand; their three new test files and
  the local-adapter test.
- App: `parentQuota.ts` and its test as on the source branch; the quota parts of types, ports, use cases, API client,
  platform controller and flow messages; wiring in `ParentExpoApp.tsx`, `useParentController.ts` and
  `VideoScreen.tsx`.

## Rulings

1. `QuotaScreen.tsx` is written again in the FEAT-102 style with the source branch's behaviour. Left out: the offer
   version number, the invoice id, the auto-renew note and the repeated actions of the open invoice in the list. The
   source branch's automatic balance load on entering the video step was left out: nothing shows it unless the server
   refused a request.
2. `video_worker.py` (not on the source branch) also passes its session factory; without it `billing` composes no
   adapters there. Test in `test_video_worker.py`. Cost if wrong: none seen.
3. `compose.yaml` passes the adapters and included-units settings to the API and the story sweeper (the sweeper
   received no adapter setting before); `.env.example` names both.
4. Source-branch tests changed to this app: two assertions of `parentQuotaPayment.test.ts` (screen style, argument
   name) and the quota expectations of `parentSrsBehavior.test.ts`.
5. Two previews with made-up data were added to the development preview harness.

## Checks

| # | Acceptance | Result |
|---|---|---|
| 1 | one unit per accepted request, none for the same key | unit tests pass; the source branch's four PostgreSQL tests pass on a throwaway PostgreSQL 17 |
| 2 | no unit left: refused, nothing dispatched | same tests (`QUOTA_EXCEEDED`); the refusal path of the story service is unchanged. Not run through the app |
| 3 | default unchanged | default stays `unconfigured`; `test_story_video_local_adapters.py` passes |
| 4 | app shows balance, exceeded notice leads there and back | code and tests; screens seen in the web preview with made-up data (`screenshots/`). Back navigation and a live server were not tried |
| 5 | checkout only for enabled providers, one open invoice | tests and preview |
| 6 | no new failure; type check | app: 377 passed, 5 failed (the same 5 as before), type check and copy check pass; repository security check passes; backend: see below |

The PostgreSQL tests used the `billing` schema copied (schema only) from the local development database. Running all
migrations on an empty database stopped in `20261110_parent_profile_story_context` (`current_revision_ref` does not
exist); no migration was changed here and the cause was not looked into.

## Backend unit and contract tests

Two copies without the local environment file (`git archive` of `f6d967b0`, and the same with the changed backend,
`compose.yaml` and `.env.example`), `backend/tests/unit` and `backend/tests/contract` in 12 shards by file name:

| | tests | failed | skipped |
|---|---|---|---|
| before | 13410 | 129 | 10 |
| after | 13438 | 129 | 10 |

New failures: 0. The 129 failures have the same names on both sides. Other integration tests were not run.

## Task 5: free units shown at once

On the source branch the monthly free units are granted only when a video is first requested, so a parent who had
requested none would see 0. The personal balance route now calls `current_quota_summary`, which makes the same
idempotent grant and then reads. `quota_summary` (organization and Platform Admin reads) is unchanged.

| Check (acceptance 7) | Result |
|---|---|
| three new unit tests, seen failing first | pass |
| four concurrent first reads on a throwaway PostgreSQL | balance 2 each, one grant |
| billing-related unit and contract tests, 9 files, before / after | 220 / 250 tests, 1 failure on both sides, no new one |

The 12-shard run above was made before task 5 and was not repeated.

## Local run (owner: "Chạy thử", 2026-11-29)

- `api` and `video-worker` rebuilt with `--no-deps` and `SKETCH2LIFE_STORY_VIDEO_ADAPTERS=billing` given on the
  command line; the earlier images are kept as `sketch2life-api:before-feat104` and
  `sketch2life-video-worker:before-feat104`. Database and other services untouched; migration `20261128_kn_0001` is
  still not applied (the story pipeline is off).
- Before the rebuild no video generation was waiting (3 ready, 3 failed), so the worker had nothing to render.
- API healthy; the four quota read routes answer 401 without a token; `billing` composes
  `BillingVideoQuotaAdmission` with the local test compute reservation.
- Emulator: the app loads the changed code from Metro and shows sign-in. Waiting for the owner to sign in.
- After the owner signed in (2026-11-30) the quota screen showed 2 units left, 0 of 2 used, the monthly grant ending
  1/12/2026 (`screenshots/emulator_quota_live.webp`). The database held one `INCLUDED` grant of 2 units for
  `2026-11` and no usage.

## Not done

- No payment, real or sandbox. No video requested.
- Teacher and School Manager quota in the app.
- SRS: to Rev67 here, quota purchase is open (Q193); the source branch records the owner's decision (Rev70, §31.20).
