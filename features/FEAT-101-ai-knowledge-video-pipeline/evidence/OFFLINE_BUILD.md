# FEAT-101: what the offline build was tested with (2026-11-28)

Windows PC, branch `feature/feat099-cpu-video-engine`, uncommitted work on top of the last commit (it also holds
FEAT-099, FEAT-100 and other sessions' changes). No GPU, deploy or lookup was used. Models were replaced by fakes in
every test.

## Later runs (2026-11-29, after the SAM change and the fixes from P0a)

| Suite | Result |
|---|---|
| Modal worker tests | 794 passed, 5 skipped |
| Backend unit tests | 10798 passed, 72 failed, 4 errors; the same failing tests as below |
| Backend contract tests | 2373 passed, 57 failed, 1 error; the same failing tests as below |
| After that full run: painted scenes, picture adapters, trial scripts and renderer tests | 136 passed |
| 100 faulty scripts | 90 stories, 7 stopped as unsafe, 3 stopped for an incomplete answer; no broken promise |
| 10 videos, each with another forced failure (`offline_10_videos/`) | 10 built and passed the technical check |

The backend full run came before two small backend changes (the cut bound and what the trial script reads), which the
136 tests cover. The sections below describe the first offline build.

## Test runs

| Suite | Result |
|---|---|
| Modal worker tests (`deployment/modal/srs_v23/tests`) | 739 passed, 5 skipped |
| Backend unit tests (`backend/tests/unit`) | 10777 passed, 72 failed, 4 errors, 10 skipped |
| Backend contract tests (`backend/tests/contract`) | 2373 passed, 57 failed, 1 error |
| App tests (`apps/ui-mobile/tests`) | 328 passed, 5 failed (all in `parentSrsBehavior.test.ts`) |
| App type check and copy check | pass |
| Repository security validator | `REPOSITORY_SECURITY_VALID` |

## The backend failures

The files that failed were run again on a copy of the last commit.

| Failures | What the comparison showed |
|---|---|
| Most unit and contract failures and all collection errors | the same tests fail on the last commit |
| 6 in `test_settings_security.py`, 1 in `test_assistance_requests_api.py`, 7 in `test_story_run_lite_main_composition.py` | they pass with the current code in a copy without this machine's local env file |
| `test_story_video_migration.py` (head count) | fails on the last commit at a later line; now it fails earlier, because the FEAT-100 knowledge migration adds one head (10 and 7, pinned 9 and 6) |
| `test_openapi_contract_catalog.py` (operation count, 2 tests) | fails on the last commit by 1; now by 3: the two FEAT-100 topic routes are not in the pinned count |

The last two rows are FEAT-100 leftovers and were not changed here.

The app failures are in a file that reads screens and a controller this work did not edit; they were not run on the
last commit.

One break made by this work was found by these comparisons and fixed: the story rewrite route passed the knowledge
service to a runner that does not take it when none is composed.

## Whole pipeline, once

`offline_e2e.py`, results in `offline_e2e/` (`bee.mp4`, `bee.vtt`, `frames.png`, `report.json`).

Real code from the knowledge lookup to the MP4: five facts with quote and page, director and review, story checks of
worker and backend, the adult's view, painting gates with one repaint, the renderer in six processes, assembly,
captions and the technical check. Result: 41.6 s of video, drawn and assembled in under 10 s here, technical check
passed, only finding `VIDEO_VISION_CHECKS_PENDING`.

Stand-ins: the encyclopedia page and all model answers were written in the script, pictures were drawn by code in place
of the painting model, the voice is a tone, no part was cut. **It does not show how good real facts, stories, pictures,
voice or waits will be.**

## Not tested

- Anything on a GPU: the Director, the knowledge reading, painting, the picture check, the voice set, warm-ups.
- The trial app `pipeline_trials_app.py` was only loaded, not run; the diffusers class it uses is not checked here.
- The app screens on a device.
- A real Wikipedia lookup.
- The whole path through the HTTP routes and database with the switch on.
