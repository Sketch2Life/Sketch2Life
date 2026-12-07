# Feature plan: synthetic Teacher child profiles on staging

- Status: APPROVED
- Plan revision: 2 (owner review of 2026-12-04)
- Implementation status: IN_PROGRESS (T-107-1 and T-107-2 done; committed on `feat/admin-ai-lesson` per D-107-10; steps 4-6 open)

## Goal

On a `staging` deployment, when the owner opts in, the responsible Teacher creates a `Synthetic ...`
child profile in an active class. Real child data stays refused. Production stays closed.

## Problem

`_profile_create_mode` (`backend/src/sketch2life/interfaces/http/routers/be1_registry.py`) allows a
synthetic profile only when `env` is `local` or `test` and `synthetic_pilot_enabled` is on. The
staging deployment shows the create form but the server cannot accept it. See
`evidence/notes/DIAGNOSIS_20261204.md`.

## Scope

### T-107-1: profile create flag

1. `infrastructure/config/settings.py`: add `staging_synthetic_profiles_enabled: bool = False`
   (`SKETCH2LIFE_STAGING_SYNTHETIC_PROFILES_ENABLED`).
2. Settings validation, when the flag is on:
   - refuse `env == "production"`;
   - refuse a profile receipt key that is not configured, is shorter than 32 bytes or equals the
     room-code key. The check uses the configured value, before any per-process key is generated.
     Error messages never contain a key value.
3. `be1_registry.py`: `_profile_create_mode` receives the flag. Synthetic creation is on when
   `(env in {local, test} and synthetic_pilot_enabled)` or
   `(env == "staging" and staging_synthetic_profiles_enabled)`. All other branches are unchanged.
4. Stored data origin stays `SYNTHETIC_DEV`; no new origin value and no schema change.
5. Tests for the above; API error documentation if it states the old condition.

Not changed: `child_selection.py` (`synthetic_gate_from_settings`), `domain/eligibility.py`,
`parent_runtime.py`, `app.py`, `be1_runtime.py`, `be1_sessions.py`, `be1_artifacts.py`,
`router_composition.py`, `pilot_assistance.py`, `vision_analysis/pilot_composition.py`, the
real-data gate, the web app and the mobile app.

### T-107-2: staging gate audit (separate, read-only)

List every gate that the full Parent and Teacher story flows (drawing, story, video) hit on
staging, with file and line, effect, and what opening it would require. Output:
`evidence/notes/STAGING_GATE_AUDIT.md`. No provider work, deployment or Modal call. It must exist
before any provider work is planned.

Output is one table: gate, file and line, what it blocks, Parent or Teacher, fix options. It starts
from these points and extends them:

- `app.py:435-466` (speech transcriber, drawing analyzer, story generator) and about `app.py:1381`
  (Parent drawing analyzer);
- `backend/service-start.sh` (only the API and the email worker);
- `story_video/composition.py:40` (no GPU budget reservation outside `local`/`test` without a
  reservation port, so video admission is closed; UC-05 needs the AI Policy worst-case reservation,
  then Billing quota admission, then the video job);
- `playback_tokens.py:225` (no playback signing secret means playback 503);
- `parent_runtime.py:141`, `be1_runtime.py:124`, `presentation_svg_modal.py:89`,
  `billing/providers.py:30`;
- the "mark unsuitable" path (BR-16) and the projection confirmation before class playback (BR-37).

Railway variables for object storage, the Modal token and the playback secret are checked for
presence only. Values are never read into a record or a chat.

Gates already known (partial list, not the audit):

| Gate (line numbers on `4611ae46` unless noted) | Effect on staging |
|---|---|
| `parent_runtime.py:141` | Synthetic Parent profile creation refused |
| `app.py:435-446` `_build_speech_transcriber` | No speech transcriber |
| `app.py:448-460` `_build_drawing_analyzer` | No drawing analyzer in that composition |
| `app.py:462-466` `_build_story_generator` | No story generator in that composition |
| `app.py:1388-1402` | Parent Modal drawing analyzer, story generator and recovery not composed |
| `child_selection.py:103` | No sample child candidate |
| `backend/service-start.sh` | The staging container starts only the API and, optionally, the email worker |

The Parent drawing to story to video flow therefore does not run on staging.

## Why child selection is not opened

AI composition is `local`/`test` only and the staging container runs no AI worker. A Teacher sample
run would be accepted and stay `QUEUED`, and may consume quota (Q128). Opening child selection needs
its own approved plan (D-107-02).

## Steps

1. Owner approved T-107-1 and T-107-2 (plan revision 2). Order: T-107-1 and T-107-2 now; a plan for
   AI composition on staging only after the audit; sample child selection only after that plan. If
   the later steps do not happen in time, the demo on the deployment stops at the class roster.
2. Work on `feature/staging-synthetic-child-profiles` (separate worktree, no upstream), created on
   2026-12-04 from `origin/deploy/staging-cloud` `1f997bf9`. The branch moved one commit past
   `4611ae46` (`feat(admin)`, admin AI lesson drafts); that commit touches none of the settings,
   `be1_registry.py`, infrastructure, `app.py` or `service-start.sh` paths read for this plan.
   Whether the rollback point stays `4611ae46` (D-107-06) is for the owner to confirm.
3. Implement and test T-107-1; write the T-107-2 audit.
4. Agree a merge time with HieuNewBie; merge into `deploy/staging-cloud`. No direct push.
5. On Railway, confirm presence only (no values in records or chat): `SKETCH2LIFE_ENV=staging`, and a
   profile receipt key of 32 bytes or more that differs from the room-code key. Then set the flag.
6. Smoke test with invented data and record it, including a class move through the existing move
   route (no environment gate, no code change): the old enrollment is closed (FR-T-05).

## Later step (not approved here)

The AI composition plan must decide at least: Modal workspace and environment, who pays, worker or
in-process path, where the layered video renders (Railway container CPU and memory, or Modal) and
the keep-warm question.

## Acceptance criteria

| ID | Criterion |
|---|---|
| AC-107-01 | `staging`, flag off, create without `consent_id`: 409 `SYNTHETIC_PROFILE_CREATION_UNAVAILABLE`, nothing written. |
| AC-107-02 | `staging`, flag on, valid key: the responsible Teacher gets 201; the profile has data origin `SYNTHETIC_DEV`, one active enrollment and appears in the roster. |
| AC-107-03 | Flag on with a missing, short, or room-code-equal receipt key: startup fails and no key value is echoed. |
| AC-107-04 | `production` with the flag on: startup fails. |
| AC-107-05 | `local`/`test` create behaviour is unchanged for every existing mode-matrix case. |
| AC-107-06 | `staging`, flag on: sample child selection still returns no candidate. |
| AC-107-07 | The real-data gate, the `Synthetic ` name rule and the 36-120 month age bound are unchanged. |
| AC-107-08 | The diff touches only the settings, the create mode path, tests and documentation. |
| AC-107-09 | Smoke test on staging: after a class move the old enrollment is closed and exactly one enrollment is active (FR-T-05). |
| AC-107-10 | The audit is one table (gate, file:line, what it blocks, Parent or Teacher, fix options) covering at least the points listed under T-107-2. |

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| The environment on Railway is not `staging` | Check before setting the flag; if different, stop and revise |
| A real name is typed after `Synthetic ` | Tell staging users to use invented data only |
| Profiles stay after the flag is turned off | Accepted: synthetic rows; new creates stop |
| Merge conflicts or a moved deploy branch | Re-read the branch head before merging; rollback point `4611ae46` |
| A created profile cannot be used for a sample | Expected until D-107-02 is satisfied |

## Verification plan

Mode matrix and settings validation unit tests; profile create and child selection route tests;
ruff and mypy on the backend; `python tools/validate_harness.py`,
`python tools/validate_repository_security.py`, `python tools/validate_architecture.py`,
`python tools/validate_skeleton.py`, `git diff --check`.

## Rollback

Unset the variable and restart. For code, return `deploy/staging-cloud` to the agreed rollback point
(`4611ae46` today) together with its holder.

## Evidence plan

Test output, the diff file list, the presence check of step 5 and the smoke test, all under
`evidence/`.

Implementation is blocked until `approvals/TASK_APPROVAL.md` says `APPROVED` for this plan revision.
