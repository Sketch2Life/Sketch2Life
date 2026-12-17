# Task approval

- Status: APPROVED
- Approver: Owner
- Approved scope: T03, T04, T07, T08, T09, T12, T13, T20, F01-F07, local working tree only
- Plan revision: 1
- Approved at: 2026-12-13
- Notes: The owner asked for these tasks ahead of T01 (SRS amendment, still blocked by Q118-01). The
  approval does not cover commit, push, deploy, Modal spend, content sign-off or any other task. The
  per-task status column below is superseded by the scope line above.

## How to read the tables

- Paths: `BE` = `backend/src/sketch2life/`, `MOB` = `apps/ui-mobile/`, `WEB` = `apps/web/src/`,
  `WRK` = `deployment/modal/srs_v23/`, `SRS` = the FEAT-063 SRS.
- `D..` and `Q118-..` are open items in `../DECISIONS.md`. "Modal" marks a task that spends the
  owner's Modal credit or deploys to Modal.
- Full changes and test lists are in `../plan/PLAN.md` under the named plan item.
- Every code task except T02 and F-tasks waits for T01 (SRS amendment) as the plan's gate G1.
- Every code task also needs the relevant tests, linter, type checker and the repository validators
  to pass.

## Existing uncommitted work (not a new task)

The `instructions_text` limit fix (1400 -> 700) is already in the working tree, not committed and not
deployed. Files:

- `backend/src/sketch2life/application/services/parent_activity_suggestions.py`
- `backend/tests/unit/test_parent_activity_suggestions.py`
- `backend/tests/unit/test_parent_activity_worker_contract.py`

It is a dependency of T09 and T10 and it is the fix for audit blocker M-01.

## Core tasks

| ID | Plan | Task | File scope | Acceptance | Needs | State |
|---|---|---|---|---|---|---|
| T01 | P2 | Apply the SRS amendment (core part) | SRS, `docs/context/SRS_AUTHORITY.md`, the English SRS copy; draft in `../artifacts/SRS_AMENDMENT_DRAFT.md` | Owner approves the Vietnamese wording; authority record names the new size and SHA-256; validators pass | D3, D6, D17, D18, Q118-01 | NOT APPROVED |
| T02 | P3b | Ship the existing limit fix (commit, deploy branch, check on Parent mobile) | The three files above | Suggestions load on Parent mobile for a lesson instruction longer than 700 characters | Owner's word for commit and push; backend deploy, no Modal | NOT APPROVED |
| T03 | P3, P3b | Teacher direction: no silent cut, help text, 700-character note | `BE/domain/lesson_occurrences/plan.py`, `BE/contracts/schemas/lesson_occurrences.py`, `BE/infrastructure/story_teacher/story_activity.py`, `WEB/modules/teacher/pages/TeacherOccurrencePage.tsx`, `TeacherApiLessonPage.tsx`, `WEB/shared/api/teacherOccurrenceApi.ts`, OpenAPI snapshot, tests | No Teacher field cuts text without a visible limit; 600 accepted and 601 rejected (if D1 = A); old plans stay readable | D1, D2, D19 | NOT APPROVED |
| T04 | P4 | Preschool content rules (backend and web warning) | `BE/domain/preschool_content.py` (new), `learning_script.py`, `knowledge_card.py`, `BE/resources/preschool_content_vi.json`, web lesson editor, tests | Shared case table passes; 36-71 months asks for 4 facts; `PLACE` parses; old scripts still parse | D3, D4, D5, D17, D18, D20 | NOT APPROVED |
| T05 | P5, P14 | Worker returns the 4 ideas (code and local tests) | `WRK/learning_story.py`, `WRK/story_writer/plan.py`, `WRK/story_writer/checks.py`, worker tests | Unit tests in P5 pass in both story modes; ages 72 and up unchanged | T04; D3, D17, D18 | NOT APPROVED |
| T06 | P5 | Deploy the story worker and run one verification story (gate G2); one staging story on an occupation drawing | Modal staging app; evidence in this folder | 4 facts of 4 kinds, no digits; occupation drawing produces a story | **Modal** (deploy and GPU run, cost unknown); T05; T04 deployed to staging first | NOT APPROVED |
| T07 | P6 | Ages 36-71 for lessons and child profiles | Profile and BE1 schemas, `parent_story_runs.py`, lesson library service, `ageBands.ts`, `teacherRosterApi.ts`, `teacherProfileShareApi.ts`, `TeacherSketchDeckPanel.tsx`, `AdminContentPages.tsx`, `profileRules.ts`, `parentFlowV1.ts`, OpenAPI, Bruno, tests | Boundaries 35/36/71/72 pass; stored older data stays readable; no stored row changed | D6; read-only staging count by the owner | NOT APPROVED |
| T08 | P7 | Five occupation recipes | `BE/resources/drawing_recipes/vi.{doctor,teacher,police_officer,firefighter,chef}.simple.json`, `recipe_guide.py`, `test_drawing_recipe_library.py` | `check_recipe` returns nothing for all five; every alias resolves; team review recorded | D7, D8, D12 | NOT APPROVED |
| T09 | P8 | Lesson pack format, loader and apply tool with one sample pack | `BE/infrastructure/lesson_library/lesson_packs.py`, `BE/resources/lesson_packs/`, `backend/tools/apply_lesson_packs.py`, tests | Sample pack passes the P8 tests; dry run is the default; no token in output | T03, T04; D9, D20 | NOT APPROVED |
| T10 | P8 | Write and review the 15 lesson packs (people) | 15 pack files | 15 APPROVED packs pass all tests; reviewer differs from author | T08, T09; D13 | NOT APPROVED |
| T11 | P8 | Apply the packs on staging (gate G5, owner runs) | Staging data only | 15 lessons PUBLIC and readable by the Parent lesson API | T10; backend with T12 deployed first; owner only | NOT APPROVED |
| T12 | P9 | Learning path API | `BE/resources/learning_path_vi_v1.py`, `BE/application/services/parent_learning_path.py`, repository read, new router, OpenAPI, Bruno, tests | 15 lessons in fixed order; non-Parent gets 403; unpublished lesson is unavailable | T09; D10 | NOT APPROVED |
| T13 | P10 | Parent mobile learning path screen | `PreschoolPathScreen.tsx` (new), `LearningPathScreen.tsx`, `learningPathViewModel.ts`, `ParentApi.ts`, `useParentController.ts`, `IdeaScreen.tsx`, `ParentExpoApp.tsx`, `parentFlowV1.ts`, tests | Vitest and typecheck pass; on Android a path lesson opens its own guide; screenshot recorded | T12, T14; D11 | NOT APPROVED |
| T14 | P11 | Path lesson guide pinned to its recipe | Learning path router, `recipe_guide.py`, OpenAPI, tests | 15 keys return the recipe guide with the expected digest; free drawing route unchanged | T08, T12 | NOT APPROVED |
| T15 | P13 | Narration text files, review and generation tool | `BE/resources/guide_narration/`, `tools/generate_guide_narration.py`, tests | 15 APPROVED files; step count and recipe hash match; tool skips unapproved text | T08, T10; D13, D14 | NOT APPROVED |
| T16 | P13 | Generate or record the clips and listen to every one (gate G3) | `MOB/assets/guide-narration/`, clip manifest, review table in `../evidence/` | Every step of the 15 recipes has an approved clip | **Modal** (CPU) if TTS; VieNeu licence checked first; D14 | NOT APPROVED |
| T17 | P13 | Narration playback, mute toggle and new app build (gate G4) | `guideNarration.ts`, `SketchGuideScreen.tsx`, clip map, tests, release build | Right clip at each step, no runtime network call for narration | T14, T16; D15, D16 | NOT APPROVED |
| T18 | P14 | Find which story path staging runs and which produced the two demo videos (no code) | Evidence note only; no secret copied | Finding recorded in `../evidence/` | Owner reads the flag value | NOT APPROVED |
| T19 | P14 | Story quality: flag decision, extra checks, outlines for 15 lessons, read-through | `WRK/story_writer/checks.py`, pack `script_direction` | Team reads 15 pack stories and 2 free drawings against the four questions in P14 | T05, T10, T18; D21; **Modal** | NOT APPROVED |
| T20 | P15 | Subject motion in story videos | `BE/infrastructure/story_video/layers/{renderer,engine,bend}.py`, `BE/domain/layer_rig.py`, tests | Same two stories rendered before and after; team picks "after"; layer tests pass; CPU only | T01 | NOT APPROVED |

## School review tasks

| ID | Plan | Task | File scope | Acceptance | Needs | State |
|---|---|---|---|---|---|---|
| T21 | P17 | Spike: current layer engine against one video model on the same two drawings | Evidence only | Quality, distortion of the drawing, wait time and cost recorded | **Modal** (GPU, approval per run); Q118-02 | NOT APPROVED |
| T22 | P17 | Teacher video settings (web, storage, worker) | To be listed after T21 | To be written after T21 and the SRS text | T21; Q118-02, Q118-03; SRS approval; **Modal** | NOT APPROVED |
| T23 | P18 | Real-world link per drawing step, licensed photo, parent prompt | Narration files, guide screen, photo assets with provenance | One link sentence per step; every photo has recorded rights and visual approval | T15, T17; Q118-04; SRS approval | NOT APPROVED |
| T24 | P19 | Montessori lesson detail in the pack format | Pack schema and 15 packs, lesson views | Each pack has the listed parts; the 4 knowledge ideas unchanged; sources checked by a person | T09; Q118-05; SRS approval; **Modal** only if the worker limit is raised | NOT APPROVED |
| T25 | P20 | School report and Excel testing report | Documents in the school's template | Only executed cases marked Pass; written by team members | Template and guide not yet received | NOT APPROVED |
| T26 | P21 | Demo script | A checklist document | Render starts first; one labelled pre-rendered backup; no deploy during the demo | None; warm-up runs, if any, are **Modal** | NOT APPROVED |

## Audit fix tasks (P16)

The plan records that these are not to be done now. Audit IDs refer to
`../evidence/notes/RV3_AUDIT_20261212.md`. None depends on T01. UI changes are limited to screens
with a listed error. Mobile builds must come from the deploy revision (M-14).

| ID | Audit | Task | File scope | Acceptance | Needs | State |
|---|---|---|---|---|---|---|
| F01 | M-01 | Readable message for the worker rejection; no retry offer on a terminal failure (backend fix is T02) | `MOB/src/parent/presentation/navigation/parentFlowV1.ts` | The code maps to a clear message without retry | Mobile build | NOT APPROVED |
| F02 | M-02, M-03, W-01, W-02 | Upload timeouts and resume | `GenericUploadSessionsApi.ts`, `parentRunUploads.ts`, `WEB/shared/api/backendApi.tsx` | A completion of 30 to 120 seconds succeeds; a retry does not return 409 | Mobile and web builds | NOT APPROVED |
| F03 | M-04 | Custom drawing subject validation on staging | `BE/interfaces/http/routers/parent_topic_suggestions.py`, `useParentController.ts` | A custom subject is validated or gets a fallback decision, with a message | Backend deploy; Modal use follows the existing gate | NOT APPROVED |
| F04 | M-05, M-08, M-11, W-04, W-06, W-09 | Clear error messages and labels, no silent stop of polling | `parentFlowV1.ts`, `CaptureScreen.tsx`, `ParentApi.ts`, teacher pages, `LessonAiAssist.tsx`, `teacherRunCopy.ts`, `SvgAssetList.tsx` | Each listed case shows a specific message and next step | Mobile and web builds | NOT APPROVED |
| F05 | M-07, M-13, W-03, W-05 | Input limits and counters (W-03 overlaps T03) | Parent mobile input screens, teacher pages, backend activity service | No field accepts text that is later rejected or cut without notice | Raising the worker limit for M-13 would need **Modal** | NOT APPROVED |
| F06 | M-09, M-10, M-12, W-07, W-08 | Loading, error and retry states; timeouts; upload progress | `useHomeLessons.ts`, parent controller, `ParentApi.ts`, teacher screens, upload components | No listed screen stays silent or spins forever | Mobile and web builds | NOT APPROVED |
| F07 | M-06, B-01, B-06 | Payment check timeouts and reconciliation backoff | `ParentApi.ts`, `BE/infrastructure/billing/reconciliation_worker.py` | A slow gateway gives no false failure; expired invoices are retried with a cap | Backend deploy, mobile build; no real payment in tests | NOT APPROVED |
| F08 | B-02, B-03, B-04, B-05, B-07 | Generation failures and quota, abort logging, deploy overlap, missing guides, cold start | Story video pipeline, `upload_sessions.py`, service settings, SVG catalog content | Each item has a recorded finding and, where fixed, a test | Settings changes need the owner; reproductions and warm-up are **Modal** | NOT APPROVED |
| F09 | M-14 | Release rule: build mobile from the deploy revision, or merge it first | Release checklist | The next build's revision is recorded and holds the deploy features | Merge needs the owner's word | NOT APPROVED |
