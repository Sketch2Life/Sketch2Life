# Parent mobile video-unsuitable flow: running test (2026-12-03)

Approval: `approvals/TASK_APPROVAL.md`, section "Parent mobile test of the video-unsuitable flow".
Release blocker: `plan/OWNER_DECISIONS_PACING_G4_20261203.md` section 4.

**Verdict: the test now runs and it fails on real app defects. The release blocker is not cleared.**

## What was added

- `apps/ui-mobile/tests/parentVideoUnsuitableFlow.test.ts` (20 tests, none skipped).
- `apps/ui-mobile/tests/support/hookHost.ts` (local helper; no new package).

Real code under test: `useParentController`, `VideoScreen` with the shared UI components,
`ParentLearningUseCases`, `ParentApi`. Replaced: React hooks (the helper), native modules, `fetch`.
The stand-in server checks the mark body against
`backend/tests/contract/golden/story_run_video_openapi_head.json` and answers 400 on a mismatch.

## Results (`apps/ui-mobile`)

| Check | Before | After |
| --- | --- | --- |
| `vitest run tests` | 5 failed, 391 passed (396); all 5 in `parentSrsBehavior.test.ts` | 8 failed, 408 passed (416): the same 5 plus 3 new |
| `npm test` | red | red (exit 1) |
| `node scripts/validate-ui-copy.mjs` (not reached by `npm test` while vitest is red) | not run | `UI_COPY_AND_RECOVERY_VALID` |
| `npm run typecheck` | clean | clean |

New file alone: 17 passed, 3 failed.

Passing: the action is offered on a playable video with requests left and not otherwise; a reason is
required; cancel sends nothing; path, body, bearer and idempotency header; after success the video is not
shown or openable and the run is at script review; stale revision and regeneration limit refusals show an
error, claim no success and use a new identity next time; network failure, 429 and 503 keep the state and
reuse the identity; a changed reason gets a new identity; a failed first read sends no mark.

## Defects found (reported, not fixed)

1. **Reason codes do not match the backend; 3 of the 4 choices are always refused.** The app offers and
   sends `QUALITY_LOW`, `NOT_MATCHING_STORY`, `CONTENT_CONCERN`, `OTHER`
   (`apps/ui-mobile/src/parent/domain/types.ts:864` and `:889`,
   `apps/ui-mobile/src/parent/application/parentPhaseB.ts:434-443`). The backend accepts `SCARY`,
   `WRONG_CONTENT`, `DOES_NOT_MATCH_DRAWING`, `LOW_QUALITY`, `OTHER`
   (`backend/src/sketch2life/contracts/schemas/story_run_video.py:22` and `:64`). Only `OTHER` works. The
   backend and the Teacher web carry the G5 codes; the mobile app was not updated. The old list is still
   the regeneration reason set, so the two uses need separate types.
   Failing tests: "knows exactly the reason codes of the contract", "gets every reason offered on screen
   accepted".
2. **Stale mark form after a lost answer.** If the server applies the mark and the answer is lost, the
   second tap reads the run (now `SCRIPT_REVIEW`) and refuses locally, but `markingUnsuitable` stays set:
   the screen has no video yet still shows the reason list and the mark button
   (`apps/ui-mobile/src/parent/presentation/navigation/useParentController.ts:2596-2625`,
   `apps/ui-mobile/src/parent/presentation/screens/VideoScreen.tsx:92-96`).
   Failing test: "shows no video and no mark form once it learns that a lost answer had marked the video".

## Open conflict for the owner (not a failing test)

The app offers the mark only while video requests remain
(`apps/ui-mobile/src/parent/application/parentPhaseB.ts:582`), so a Parent cannot hide the third video.
The backend applies no cap to the mark and states that G5 and BR-16 hide the video even when the cap is
used up (`backend/src/sketch2life/infrastructure/story_video/repository.py`, `mark_unsuitable`). The test
records the current app behaviour, as the task described it, and `parentPhaseBWiring.test.ts` already
asserts it. The golden 409 description still names a regeneration-limit refusal for this route.

## Tests that drive only the shared reason

All flow tests other than the two contract tests choose `OTHER`, the one code both sides accept. After
defect 1 is fixed they should keep passing; the label constant in the test may need an update.

## Not covered end to end

- No real device or Expo runtime: native primitives, `expo-av` playback and the Android back button are
  replaced. The test host is not React's renderer.
- No real backend, database or authentication: backend playback refusal after a mark is not exercised
  here (backend tests own it).
- `ParentExpoApp` is not rendered; its `VideoScreen` wiring is repeated in the test and checked by source
  text for the unsuitable-flow properties.
- The script review screen after the mark, regeneration after a mark and run deletion are not driven.
- The pre-existing 5 failures in `parentSrsBehavior.test.ts` were not investigated.

## Fixes (2026-12-04)

- The mark and regeneration requests now use their separate backend reason sets; mark labels match Teacher web, and selections are cleared between modes.
- A refreshed run that can no longer be marked closes the mark form and clears playback. Retry identity is retained for uncertain failures while the original video remains markable.
- A playable ready video can be marked at the request cap. The tests that recorded the old restriction were updated; after marking at the cap, another video request is unavailable.
- `parentVideoUnsuitableFlow.test.ts`: 21 passed. Full mobile suite: 412 passed and the same 5 pre-existing `parentSrsBehavior.test.ts` failures; typecheck passed; UI copy validation returned `UI_COPY_AND_RECOVERY_VALID`. The device and real-backend limitations above still apply.
