# T-107-2: staging gate audit of the Parent and Teacher story flows

- Date: 2026-12-04
- Code read: `feature/staging-synthetic-child-profiles` at base `1f997bf9`
  (`origin/deploy/staging-cloud`), with the uncommitted T-107-1 change. Code reading only.
- Not done: no provider or Modal call, no deployment, no staging request.
- Railway variables: **NOT CHECKED** (the Railway CLI is not installed and the dashboard is signed
  out in the session browser). See "Presence checks for the owner".
- Paths are relative to `backend/src/sketch2life` unless they start with `backend/`.

## Gate table

| # | Gate | File:line | What it blocks on `staging` | Parent / Teacher | Fix options |
|---|---|---|---|---|---|
| G01 | Synthetic Teacher child profile only in `local`/`test` | `interfaces/http/routers/be1_registry.py` `_profile_create_mode` | Class roster setup | Teacher | Done by T-107-1: `staging` opt-in flag |
| G02 | Sample child candidate only behind the `local`/`test` synthetic gate | `infrastructure/lesson_occurrences/child_selection.py:103` | Teacher cannot pick a sample child, so no Teacher sample run | Teacher | Extend to the staging flag, only after an approved AI composition plan (D-107-02) |
| G03 | Synthetic Parent profile only in `local`/`test` | `interfaces/http/parent_runtime.py:141` | Parent cannot create a synthetic child profile | Parent | Separate staging opt-in for Parent, or reuse the FEAT-107 flag after owner decision |
| G04 | Parent self-registration only in `local`/`test`; the flag fails startup elsewhere | `infrastructure/config/settings.py:340-341` | Self-service Parent sign-up | Parent | Keep closed and provision synthetic Parent accounts by an existing admin path (to be verified), or approve a staging opt-in |
| G05 | Speech transcriber only `local`/`test` + `modal_dev` | `interfaces/http/app.py:435-445` | No transcription of recorded narration | Parent, Teacher | Allow `staging` + `modal_dev` behind an opt-in; needs G17 and a worker path |
| G06 | Drawing analyzer only `local`/`test` + `modal_dev` | `interfaces/http/app.py:448-459`; resume answers 503 at `interfaces/http/routers/parent_story_inputs.py:303-304` | Drawings are never analysed | Parent, Teacher | Same as G05 |
| G07 | Story generator only `local`/`test` + `modal_dev` | `interfaces/http/app.py:462-466`; nothing scheduled at `interfaces/http/routers/parent_story_inputs.py:170` | The run waits in `SCRIPT_GENERATING`; no script, no rewrite | Parent, Teacher | Same as G05 |
| G08 | Parent AI workers (analyzer, story generator, recovery, knowledge, warm-up, prepare-ahead, scene stills) composed only in the combined profile with `local`/`test` + `modal_dev`; defaults are `None` | `interfaces/http/app.py:1300-1309` (defaults), `:1389-1430` (gate at `:1391`) | Runs stay `INPUT_PROCESSING` or `QUEUED` | Parent, Teacher | Extend the composition to opted-in staging, in process or as separate services; decide in the AI composition plan |
| G09 | Parent AI routes require `local`/`test` + `modal_dev` | `interfaces/http/routers/parent_ai.py:149-156`, `:219-232` (activity AI also needs `parent_topic_subject_ai_enabled`) | 503 `MODAL_AI_NOT_ENABLED` | Parent | Same opt-in as G05, or leave closed if the demo does not use these routes |
| G10 | Parent topic suggestion AI and warm-up only `local`/`test` | `interfaces/http/routers/parent_topic_suggestions.py:131`, `:233` | No AI topic suggestions | Parent | Same as G09 |
| G11 | Presentation SVG drafter only `local`/`test` + `modal_dev` | `infrastructure/lesson_occurrences/presentation_svg_modal.py:89` | No model-drawn SVG for the Teacher presentation | Teacher | Optional for the story demo; open with the same opt-in if wanted |
| G12 | Pilot vision runtime only `local`/`test` + synthetic pilot (same condition in the other classroom and canvas pilot modules) | `interfaces/http/be1_runtime.py:122-126` | Classroom pilot vision features; not on the story flow | Teacher | Out of scope; leave closed |
| G13 | Object storage must be configured | `interfaces/http/routers/upload_sessions.py:55-57`; `interfaces/http/routers/parent_ai.py:441-443`; `interfaces/http/routers/lesson_library.py:82-89` | 503 on every upload; no media for any run | Parent, Teacher | Set the S3 variables (presence check below) |
| G14 | Malware scanner: only ClamAV outside `local`/`test`; an unset host fails closed. The image installs no ClamAV | `infrastructure/documents/factory.py:22-30`; `infrastructure/documents/clamav_scanner.py:23-24`; `infrastructure/config/settings.py:342-343`; `backend/Dockerfile` | 503 `PROVIDER_UNAVAILABLE` on upload commit (`PARENT_ARTWORK_SCAN_UNAVAILABLE` on Parent artwork) | Parent, Teacher | Run a ClamAV service on Railway and set its host. A weaker scanner on staging would need its own owner security decision |
| G15 | Video admission: with `story_video_adapters=billing` outside `local`/`test` and no reservation port the composition returns `None`; default is `unconfigured`; `local_test` fails startup | `infrastructure/story_video/composition.py:28-48` (return at `:40`); `infrastructure/config/settings.py:67`, `:344-345`; refusal at `infrastructure/story_video/repository.py:516-518`; no caller passes a port: `interfaces/http/app.py:1309`, `infrastructure/story_video/video_worker.py:200`, `infrastructure/story_video/sweep_worker.py:183` | Every video request answers 503 `PROVIDER_UNAVAILABLE`. UC-05 step 6 needs, in order, the AI Policy worst-case GPU budget reservation, then Billing quota admission, then the video job; the first part has no implementation on staging | Parent, Teacher | (a) Implement the AI Policy reservation port and pass it from all three callers; (b) a staging-only bounded reservation adapter, which departs from the SRS and needs an owner decision; (c) keep video closed |
| G16 | Container starts only the API and, optionally, the email worker | `backend/service-start.sh:20-23` | No video worker and no sweep worker: an admitted job would never run or be reconciled | Parent, Teacher | Separate Railway services for `video_worker` and `sweep_worker`, or in-container processes; sizing is a later decision (D-107-08) |
| G17 | Video renderer defaults to `fixture`; the worker disables itself unless `modal_dev` | `infrastructure/config/settings.py:70`; `infrastructure/story_video/video_worker.py:176-177` | No real video even with a worker | Parent, Teacher | Set `modal_dev` with a Modal token and environment; the layered engine renders on CPU, so choose Railway sizing or Modal |
| G18 | Playback signing secret required outside `local`/`test` | `infrastructure/story_video/playback_tokens.py:216-232`; composed at `interfaces/http/app.py:1319` | Playback token and stream routes answer 503 | Parent, Teacher | Set `SKETCH2LIFE_STORY_PLAYBACK_SIGNING_SECRET` (owner does this) |
| G19 | Class playback needs the responsible Teacher's projection confirmation for the occurrence (BR-37). No environment gate; it claims the sample slot and needs a ready sample | `interfaces/http/routers/lesson_occurrences.py:977` (confirmation), `:1016` (token) | Not an environment gate: unreachable until G02, G15-G18 are open; the token also needs G18 | Teacher | Keep as is; include in the smoke test once video exists |
| G20 | "Mark unsuitable" (BR-16). No environment gate; needs a ready video; optional regeneration goes through the same admission | `interfaces/http/routers/story_run_video.py:274`; `application/services/story_run_video.py:309` | Unreachable until a video exists; regeneration is blocked by G15 | Parent, Teacher | Keep as is; smoke test hiding, return to script review and regeneration once video exists |
| G21 | Billing needs an HTTPS callback URL outside `local`/`test` | `infrastructure/billing/providers.py:25-31`; `infrastructure/config/settings.py:325` | Payment checkout if the URL is not HTTPS; configuration, not a hard block. Matters for G15 quota only through existing entitlements | Parent, Teacher | Check the configured URL; sandbox billing has its own staging switch (`billing_sandbox_enabled`) |

## Already open on staging

- Teacher AI routes accept `local`, `test` and `staging` with `modal_dev`
  (`interfaces/http/routers/teacher_ai.py:85-91`, also used by the sketch deck in
  `lesson_occurrences.py`). Settings allow `modal_dev` in `staging`
  (`infrastructure/config/settings.py:414`). Whether it is configured depends on Railway variables.
- Staging and production require Firebase authentication (`settings.py:403-406`).

## Where each flow stops today

- Parent: no synthetic profile (G03) and, for new users, no self-registration (G04). With an existing
  profile: upload depends on G13 and G14, then analysis and story stop at G06-G08, video at G15-G18.
- Teacher: roster works once T-107-1 is deployed and switched on. No sample child (G02). Beyond that
  the same stops as the Parent flow, then projection confirmation (G19).

The demo that can be shown on the deployment without further work stops at the class roster
(D-107-07), plus whatever Teacher AI routes the current Railway configuration serves.

## Suggested order for the later AI composition plan

1. Storage and scanner (G13, G14).
2. AI composition for opted-in staging (G05-G08, then G02).
3. Reservation port, workers, renderer, playback secret (G15-G18).
4. Smoke test of G19 and G20.

Open decisions for that plan: Modal workspace and environment, who pays, worker or in-process path,
where the layered video renders, keep-warm (D-107-08), ClamAV hosting, and how the AI Policy
reservation is provided.

## Presence checks for the owner

Check presence only; do not copy values into records or chat.

| Variable (prefix `SKETCH2LIFE_` unless noted) | Used by |
|---|---|
| `ENV` (confirm it is `staging`; this one value may be read) | all gates |
| `PROFILE_RECEIPT_HMAC_KEY`, room-code HMAC key | G01 |
| S3 endpoint, bucket, access key, secret key | G13 |
| `CLAMAV_HOST` | G14 |
| `AI_PROVIDER` | G05-G11 |
| Modal token id and secret (Modal's own variable names) | G05-G11, G17 |
| `STORY_VIDEO_ADAPTERS`, `STORY_VIDEO_RENDERER` | G15, G17 |
| `STORY_PLAYBACK_SIGNING_SECRET` | G18 |

## Side effect of T-107-1 to note before setting the flag

The flag requires a profile receipt key. If that key is newly set on staging, the teacher-assignment
transfer digest in `be1_registry.py` changes from plain SHA-256 to HMAC, so a transfer request
replayed across the change would not match its stored digest.

## Limits

Line numbers are for the base above. The audit follows the story, upload and video paths and the
points named in the plan; it is not a review of every environment condition in the backend (the
classroom and canvas pilot gates are summarised under G12).
