# FEAT-099 build test results (2026-11-27, branch `feature/feat099-cpu-video-engine`, base `f8eaaa89`)

All runs are offline. No GPU or Modal run was made.

| Run | Result |
|---|---|
| Backend tests of the changed code (engine, interests, learning script and age limit, drawing guides, activity suggestions), after the last edit, with `SKETCH2LIFE_AI_PROVIDER=disabled` and `SKETCH2LIFE_STORY_VIDEO_ADAPTERS=unconfigured` | 504 passed |
| Story worker tests (deployment) | 554 passed, 5 skipped |
| App tests (`vitest run tests`) | 318 passed, 5 failed in `parentSrsBehavior.test.ts`; the same 5 fail on a copy of the committed version |
| App `typecheck` and `validate-ui-copy` | pass |
| Whole backend suite | 12515 passed, 1647 skipped, 158 failed, 19 errors (27 min 38 s) |
| Engine previews, rendered again after the last edit (`engine_demo.py`) | report identical to the earlier one apart from timings |

## Whole backend suite against the committed version

The test files that failed in the whole run were run again, once on a copy of `f8eaaa89` and once on the branch, both
with the same file list and the local settings loaded. Compared by test name:

- **Fail on the branch only: 3**, all `test_sketch_guide_api_answers_every_level_with_the_one_guide`. They replace
  `test_sketch_guide_api_passes_the_requested_level`, which fails on the committed version in the same way: the local
  settings select the remote AI provider. They pass with the two settings above (part of the 504).
- **Failed only in the whole run on the branch: 1 collection error**, `preset_automation/test_owned_sql.py`. Four test
  folders have a file of that name, so which one fails to load depends on what is collected first. The branch does not
  change these folders.
- Every other failing test also fails on the committed version.

Limit: the committed version was run on the failing files only, not on the whole suite.

## S7, parts that move (2026-11-28, same branch, nothing committed)

| Run | Result |
|---|---|
| Engine, interests, learning, drawing guide and activity tests, after the last code edit | 534 passed |
| `ruff check` on the engine files and their tests | pass |
| `test_workflow_dependencies.py` | 1 failure in `parent_svg_guide.py`, an import that is already in the committed version |
| `parts_demo.py` | 22 of 35 drawings move at least one part; nothing leaves the frame |
| `engine_demo.py` with moving parts | 0 gate violations, 14 fallbacks as before |

The whole backend suite and the app and worker tests were not run again: S7 changes only files of the new engine, which
nothing else calls yet.

## Not checked

- The app was not rebuilt or tried on a device.
- The story worker was not deployed, so the age rules have not run against the real model.
- The engine has not run on a real child's drawing, and the app does not call it yet.

## Rev 8, P0 to P5 (2026-11-28, same branch, nothing committed, no GPU or Modal run)

| Run | Result |
|---|---|
| Every test of the changed code (engine, part scoring and cutting, wiring, scene pictures and their route, interests, learning, drawing guides, activity suggestions), last run, after the last code edit | 996 passed (44 files; verified by collecting the same list again) |
| Modal worker tests (`deployment/modal/srs_v23/tests`) | 607 passed, 5 skipped |
| App tests (`vitest run tests`) | 322 passed, 5 failed in `parentSrsBehavior.test.ts` (fail on the committed version too) |
| App `typecheck` and `validate-ui-copy` | pass |
| Backend unit tests, whole folder, in four parts | 10,173 passed, 78 failed, 10 skipped, 7 errors; 17 files do not load when run from `backend/` (they import `tools`) |
| Backend contract tests, in three parts, without `test_app_composition.py` (does not load on the committed version either) | 2,373 passed, 57 failed, 10 errors |
| `ruff check` | new backend files pass; new lines in changed files pass in `backend/`; worker files have long lines only, like the files around them |
| `tools/validate_repository_security.py` | valid |
| `bend_demo.py` | 78 of 105 synthetic drawings move their parts with true masks (`bend/README.md`) |
| `engine_demo.py` | report the same as before apart from timings |
| One 10 s scene at 1280x720 with the bending rig, on this machine, one run each | dog 11.0 s, car 8.8 s, butterfly 6.4 s (limit 18 s); preparing the drawing 1.4 to 6.1 s |

**Failures compared with the committed version** (`f8eaaa89`, by test name; against the earlier run on it, with
the names new to that list run on it again):

- Unit: one failure came from this work, `test_a_learning_script_brings_the_confirmed_narration_of_every_scene` (the
  source reader added an empty `facts` list). Fixed and passing. The other names that were new against the earlier list
  (settings security, one video planner test, three whiteboard tests) fail the same way on the committed version.
- Contract: no failure comes from this work. Eight names failed on the branch and not on the committed copy; all
  eight pass when the machine's root `.env` is not read (the copy has none). The API catalog test was already off by
  one operation; the new route is listed in it and the difference stays one.
- The unit run was made before the last small edits (source reader, line wrapping, import order, the counting scene's
  line) and the contract run before the last of them; the 996-test run covers the edited code.

## Rev 9 (2026-11-28, same branch, nothing committed, no GPU or Modal run)

| Run | Result |
|---|---|
| Tests of the changed code (layers engine, stages, legs, learning, parts, video pipeline and assembler; 69 files), after the last code edit | 1,707 passed, 2 failed: `test_story_video_migration` (fails on the committed version too) and one `test_story_video_planner` test that imports the repository's `tools` and passes only in the whole unit run |
| Modal worker tests (`deployment/modal/srs_v23/tests`) | 614 passed, 5 skipped |
| Backend unit tests, whole folder | 10,428 passed, 78 failed, 10 skipped, 4 errors (10 min). Five of the failures came from this work (a script without scene numbers broke the pipeline; 3 orchestrator and 2 prepare-ahead tests): fixed test first, those files pass (109) |
| Backend contract tests, whole folder | 2,373 passed, 57 failed, 1 error (`test_app_composition.py` does not load) — the same counts as the Rev 8 run |
| `ruff check` on the engine, domain and new test files | pass; older changed files keep long lines they had |
| `tools/validate_repository_security.py` | valid |
| `bend_demo.py` measure, run to a temporary file | 86 of 105 recipe drawings move (78 before); legs 35 (27), wheels 27, wings 15, swimming 9 |
| `rev9_video.py` | 42 s video, technical check passed, 66 s to make, 1.8 to 10.5 s a scene (limit 30 s), nothing outside the frame, no camera cut |
| `rev9_animals.py` | dog and horse walk, rabbit hops, cat refused |

**Compared with the committed version:** the other unit failures were run on a copy of `f8eaaa89` by file. The names
that differ are settings-security tests (they read the machine's root `.env`; all 17 pass on a copy of the branch
without it) and one knowledge-video source-count test, which could not run on the copy; no knowledge-video file is
changed here. Contract failures were compared by count only.

The whole unit run was made before the last two code edits (scene numbering, room under a bobbing subject); the 69-file
run covers them. App tests were not run: Rev 9 changes no app file.

## Rev 10 (2026-11-28, same branch, nothing committed, no GPU run or deploy)

Each change had its test written first and seen failing.

| Run | Result |
|---|---|
| Backend unit tests, whole folder, after the last code edit (14 min) | 10,459 passed, 73 failed, 10 skipped, 4 errors. No test fails that did not fail in the Rev 9 whole run (compared by name, parameters ignored); the five fixed then are gone from the list |
| Modal worker tests | 616 passed, 5 skipped |
| `bend_demo.py` counting, nothing written to the evidence | 86 of 105 recipe drawings move, as in Rev 9 (legs 35, wheels 27, wings 15, swimming 9) |
| `ruff check` on the files changed here | pass |
| `tools/validate_repository_security.py` | valid |
| `rev10_video.py` | 41.5 s video, technical check passed; cut: 4 legs, 2 antennae, 2 wings, body; new sentences spoken by the CPU narration function on `dev` |

Backend contract tests and app tests were not run again: no contract test reads the layers engine or the knowledge
cards, and Rev 10 changes no app file.

## Not checked

- Rev 10: antennae named by a model (the workers are not redeployed; the engine's rule did the naming, on the saved
  masks of one painted bee); other insects; the video watched with sound.
- Rev 9: the writer's stage has run only with fake model answers; the picture-library job has not been run; the `chain`
  route has run only on saved answers; no video went through the video worker, the API or the app; the stage stills were
  not seen on a device; the videos were not watched with sound by the builder.
- Since the build, the measuring batch ran SAM 3 by name, FLUX painting and 15 part readings on `dev`
  (`parts_bench/README.md`). The second batch ran SAM 2.1 and the box routes, and one video called the backend's reader and cutter
  (`full_video/`). After the video the assembler stopped adding a second part label; the layers engine, stills and
  pipeline tests with the orchestrator tests (64) pass.
- After the batch the box form of `part_request.py` changed: the part request, SAM 3 and cutting-app worker tests (56)
  and the part reading and scoring backend tests (65) pass. The whole suites were not run again.
- Docker images were not rebuilt; no video was made through the video worker or the app with `layers`.
- The scene pictures were not seen on a device or emulator; the app was not rebuilt.
- The 105 drawings are synthetic and their masks exact; painted and real drawings are not measured.
