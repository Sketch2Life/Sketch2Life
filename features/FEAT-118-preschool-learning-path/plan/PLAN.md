# Feature plan

- Status: DRAFT
- Plan revision: 1
- Implementation status: NOT_STARTED

Implementation is blocked until `approvals/TASK_APPROVAL.md` says `APPROVED` for this plan revision.

## Goal

Narrow the product to preschool children (36-71 months) with 15 reviewed lessons in three topics, a
fixed learning path, narrated drawing steps and livelier subject motion, and answer the school review.

## Scope

Plan items P2-P11 and P13-P21 below. P12 is dropped. P16 is planned but not to be done now. P17-P21
come from the school review and are proposals with open design questions. Task IDs, file scope,
acceptance and approval state are in `../approvals/TASK_APPROVAL.md`.

## Steps

The order is in "Execution order" below. The school-note priority recorded in the plan is: deploy the
M-01 fix, then the learning path demo (P9-P11), then P17-P19.

## Acceptance criteria

Each item states its own acceptance. The feature is accepted per approved task, with evidence in
`../evidence/`.

## Risks and mitigations

- Editing a signed-off SRS without approval: the amendment stays a draft until the owner approves it.
- A broken recipe file blocks the whole guide library: run the library test before merge.
- A staging edit of a lesson changes its hash and drops it from the path: edit through pack files.
- Modal spend: each deploy or GPU/CPU run needs the owner's explicit approval and a budget.
- A school item may conflict with Rev79 (no image-to-video, no repainting of the drawing): see
  Q118-02.

## Verification plan

Per item tests below, plus `python tools/validate_harness.py`, `python tools/validate_skeleton.py`,
`python tools/validate_repository_security.py`, `python tools/validate_architecture.py` and
`git diff --check`.

## Evidence plan

Test output, screenshots, clip review table, before/after renders and staging checks go under
`../evidence/`. No secrets, child data or raw child media.

## Full plan (version 2)

Line numbers below were read in the working tree on 2026-12-12 and are not re-verified by this
record. "(unverified)" marks a claim not checked in code. `BE` = `backend/src/sketch2life/`,
`MOB` = `apps/ui-mobile/`, `WEB` = `apps/web/src/`, `WRK` = `deployment/modal/srs_v23/`,
`SRS` = the FEAT-063 SRS. Where an item and its "Review changes" block differ, the block wins.

## Decided scope (owner)

| Topic | Lessons (recipe `subject_id`) | Backups |
|---|---|---|
| Animals | cat, dog, fish, chicken, elephant | rabbit, duck |
| Vehicles | car, bicycle, train, boat, airplane | scooter, bus |
| Occupations | doctor, teacher, police_officer, firefighter, chef | astronaut, farmer |

- 15 lessons in total. Product age scope 36-71 months (3 to under 6), child profiles included.
- Each lesson teaches exactly 4 ideas: name, one visible feature, sound or use, where it lives or
  works. No science terms, digits, units or measurements (number rule: D17).
- The guide sound is spoken narration that says what is being drawn, one pre-generated clip per
  recipe step, no model call at runtime. Not sound effects.
- The 15 lessons use fixed, prepared assets: one authored stroke guide (recipe) per lesson plus its
  prepared voice clips, shipped with the app. A path lesson always uses its own recipe guide and never
  a catalog drawing, so steps and clips cannot drift apart. Free drawing outside the 15 works as today,
  without narration. No backend stroke-motion contract is built.
- The owner or team members write and review all lesson content and narration text.
- Lesson knowledge lives in each lesson's `subject_learning_notes` (fact source `LESSON`); no
  knowledge-card work is part of RV3.

## Facts checked in code that shape several items

1. Ages: bands 36-71 / 72-107 / 108-120 in `BE/domain/age_bands.py:5-9`,
   `BE/domain/learning_script.py:74-80`, `BE/domain/knowledge_card.py:23`. Input schemas allow 36-120:
   `BE/contracts/schemas/parent_profiles.py:45` (`CreateParentProfileRequest`), `:59`
   (`PatchParentProfileRequest`), `BE/contracts/schemas/be1_runtime.py:79` (`CreateProfileRequest`),
   `:100` (`EditProfileRequest`). Story start refuses outside 36-120
   (`BE/application/services/parent_story_runs.py:315`). DB check `age_months BETWEEN 36 AND 120`
   (`backend/alembic/versions/20261110_parent_profile_story_context.py:109`); BE1 profile revisions
   allow 36-155 (`20261121_bpr_0001_be1_profile_revisions.py:223`). Mobile `MOB/src/parent/domain/profileRules.ts:1-3`
   (36-120 and message "Tuổi phải nằm trong khoảng 36–120 tháng."). Web teacher bands
   `WEB/modules/teacher/services/ageBands.ts:1-16`.
2. Drawing guides come only from authored recipes (`BE/infrastructure/svg/recipe_guide.py:1-5`).
   Recipe schema and validator: `BE/domain/drawing_recipe.py` (`parse_recipe` L262-303: keys
   `schema_version, subject_id, level, title_vi, aliases, steps`; step keys `part, instruction_vi, strokes`;
   `check_recipe` L341-376: 5-8 steps, <=3 strokes per step, <=20 strokes, instruction <=12 words and
   must contain the part name, forbidden words, frame 4-96, min size 5, no floating stroke, no duplicate,
   biggest part first). One level only, `simple`, "written for about 6 to 10 years" (L42-45).
   The library loader raises on any broken recipe (`recipe_guide.py:74-86`), so a bad file breaks all guides.
3. `backend/tests/unit/test_drawing_recipe_library.py:29-34` requires the recipe files to equal the
   subjects of the 18-topic catalog (`BE/resources/parent_topic_catalog_vi_v2.py`, 150 subjects). The
   catalog has no occupation topic; astronaut (space) is the only person recipe today.
4. Recipes exist for all 10 animal and vehicle lessons and for rabbit, duck, scooter, bus, astronaut.
   None exists for doctor, teacher, police officer, firefighter, chef, farmer. No alias collision found
   for "bác sĩ", "cảnh sát", "công an", "cứu hỏa", "đầu bếp", "giáo viên", "cô giáo".
5. Teacher direction path (Teacher run): plan direction accepted up to 2000
   (`BE/domain/lesson_occurrences/plan.py:30`, schema `BE/contracts/schemas/lesson_occurrences.py:327`,
   web `WEB/shared/api/teacherOccurrenceApi.ts:124`);
   run context keeps 1000 (`BE/domain/story_teacher.py:39`, applied L117); the story receives 600
   (`story_teacher.py:195`, applied L218). Objectives: 12 x 1000 accepted (`plan.py:28-29`),
   12 x 400 in context (`story_teacher.py:37-38`), 6 x 200 to the story (`story_teacher.py:193-194`).
   Activity title: 200 in context, 120 to the story. `teacher_lesson_direction_text`
   (`BE/infrastructure/story_teacher/story_activity.py:181-197`) joins them and clips at 2000; the
   worker accepts `lesson_direction` up to 2000 (`WRK/language_audio_app.py:838-841`). Current maxima
   sum to about 1965 characters, so today only the per-field clips cut text. No warning anywhere.
6. Parent lesson path: the lesson `script_direction` (<=2000, `BE/contracts/schemas/lesson_library.py:58`)
   reaches the worker whole when `script_following_allowed` is true
   (`BE/infrastructure/persistence/parent_story_repository.py:3763-3772`). No silent cut there.
7. Lesson notes become facts with source `LESSON` (`BE/infrastructure/knowledge/learning_request.py:43-46`).
   Fact kinds `WHAT_IT_IS, PART, USE` are fixed in the backend (`BE/domain/learning_script.py:269`,
   `knowledge_card.py:18`) and the worker (`WRK/learning_story.py:34`, `_facts_prompt` L304-345). The
   worker accepts `fact_count` 3..min(7, scenes) (`learning_story.py:31-32,199`), so 4 is valid for old
   workers. The plot-mode LESSON prompt asks for "two or three" facts and to preserve "quantities"
   (L312-318), which conflicts with the new rules.
8. Lessons: platform lessons are created and published only through the platform-admin API:
   `POST /api/platform-admin/v1/lessons`, `PATCH .../{id}`, `POST .../{id}/actions` with `submit`,
   `approve` (independent reviewer, not the author), `publish` (adds PUBLIC VIEW/DOWNLOAD/REUSE grants)
   (`BE/interfaces/http/routers/platform_admin.py:260-293`,
   `BE/infrastructure/lesson_library/platform_publication.py:227-350`). Content shape
   `LessonContentInputV1` (`lesson_library.py:46-61`; activities L20-28). Library rows have no external
   key (`BE/infrastructure/lesson_library/tables.py`: `lesson_id`, `current_version_id`, version
   `structured_content_hash`). The local seed (`backend/tools/seed/data.py:608-682`, `s1_core.py:81-84`)
   is for the local docker demo only.
9. Activity text sent to the activity worker is whitespace-normalised and cut per field
   (`parent_activity_suggestions.py:341-375`; `instructions_text` 700 in the working tree).
10. Guide responses: `SvgTopicStrokeGuideSourceDraftResponseV1` (`BE/contracts/schemas/svg_engine.py:215-234`,
    `extra="forbid"` L18, `stage_count` 4-8), built from recipes (`BE/infrastructure/svg/parent_guide.py:28-63`)
    or the stored catalog (`parent_guide.py:109-151`, hash `guide_sha256`). Recipe stages carry
    `animation_order` only (`drawing_recipe.py:380-420`). Mobile timing is computed in the client
    (`MOB/src/parent/presentation/components/ProgressiveSvgGuide.tsx:59-73`, RN `Animated`, 500-1500 ms,
    delay 65 or 250 ms).
11. Mobile: Expo `~52.0.32`, RN 0.76.9, `expo-av ~15.0.2`, `react-native-svg 15.8.0`; no
    `react-native-reanimated`; a native `android/` folder is checked in; tests run with Vitest
    (`MOB/package.json:10`), not Jest. `LearningPathScreen.tsx:8-14` offers two tiles,
    "Theo chủ đề" and "Theo bài giảng". Parent lessons are read through
    `/api/lesson-library/v1/me/lessons` (mobile API client).
12. Text-to-speech in the repository: VieNeu-TTS v3 Turbo (`pnnbao-ump/VieNeu-TTS-v3-Turbo`, pinned
    revision, `WRK/language_audio_app.py:57-64`), deployed as the CPU-only Modal function
    `synthesize-narration-clause` (L3690-3760: preset adult voice "Hải Đăng", <=100 characters per
    clause, 4 CPU, 12 GiB, no GPU). Backend adapter `BE/infrastructure/story_video/modal_narration.py:78-113`
    (`synthesize`, `synthesize_many`). `ffmpeg` is installed on the owner machine. The model licence
    is not recorded in the repository (unverified).
13. SRS: age 36-120 at L175, L281 (BR-18), L1115, L2500 and L2695 (FR-PL-25), L2566 and L2711 (BR-57),
    L2740 (NFR-38, "3–10 tuổi"), L2760 (AC-62), L3049; video "no music, no sound effects" at L475.
    The revision table ends at Rev82 (the plan input said Rev87; corrected in this record). Each SRS edit is recorded in `docs/context/SRS_AUTHORITY.md` with new
    bytes and SHA-256, and the English copy beside the SRS is updated.

---

## P2. Feature folder FEAT-118 and SRS amendment

- Goal: a governed home for RV3 and an SRS that allows the new scope.
- Current state: last folder is `features/FEAT-116-parent-share-exact-age`; `FEAT-117` is taken on `origin/deploy/staging-cloud` (parent lesson slides), so RV3 uses 118; no `FEAT-118*` exists
  (checked). `tools/new_feature.py <number> <slug>` creates the template (`features/_template`:
  CONTEXT, DECISIONS, approvals, assets, evidence, plan, src, status). SRS facts in "Facts" 13.
- Changes:
  1. `python tools/new_feature.py 118 preschool-learning-path`; fill `CONTEXT.md`, `plan/PLAN.md`
     (this file, P2-P13), `DECISIONS.md` (owner decisions above plus the open decisions below),
     `approvals/TASK_APPROVAL.md` in `AWAITING_APPROVAL`, `status/STATUS.md`.
  2. SRS Rev88 (draft text for owner approval, English record, Vietnamese SRS wording):
     age scope 36-71 months, one band `age-36-71-months-v1` for new profiles, runs and lessons; existing
     72-120 profiles handled per P6; AC-62 boundaries 35/36/71/72; NFR-38 "36–71 tháng (3 đến dưới 6 tuổi)"; new BR:
     preschool lesson knowledge = exactly 4 ideas (name, visible feature, sound or use, place), no
     science terms, no digits, units or measurements; number words follow D17; new FR: Parent guide narration = one pre-generated, reviewed spoken clip
     per drawing step, no runtime model call, with a note that L475 applies to the story video only; new
     FR: preschool learning path (3 topics x 5 lessons, P9); path lessons use their own prepared guide and narration clips (P11, P13).
     Add a revision-history row; update `SRS_AUTHORITY.md` and the English copy.
- Steps: create folder -> write records -> draft SRS diff in the feature folder -> owner approves ->
  apply to SRS + authority record + English copy -> run validators.
- Tests: `python tools/validate_harness.py`, `python tools/validate_skeleton.py`,
  `python tools/validate_repository_security.py`, `git diff --check`.
- Acceptance: folder passes the validators; the SRS Rev88 text is owner-approved and the authority
  record names the new SHA-256; every later item cites an SRS ID.
- Size S. Depends on: nothing. Risk: editing the SRS without the owner's approval (do not); stale
  English copy.

Review changes: the FEAT-118 records must list the uncommitted `instructions_text` 700 fix (three files
under `backend/`) as a dependency of P8, so it is not lost.

## P3. Teacher direction: no silent cut, plus help text

- Goal: what a teacher types either reaches the story or is refused with a visible reason, and the
  teacher is told what each field does.
- Current state: Facts 5 and 6 (verified). The plan form shows "Tối đa 2000 ký tự"
  (`WEB/modules/teacher/pages/TeacherOccurrencePage.tsx:214,817-826`); the lesson editor shows
  `script_direction` up to 2000 (`WEB/modules/teacher/pages/TeacherApiLessonPage.tsx:845`,
  `components/ImportToVersionPanel.tsx:88-89,363-364`). The plan direction is not prefilled from the
  lesson (`TeacherOccurrencePage.tsx:250,387,577`).
- Changes (recommended option A, D1):
  1. Plan direction input cap = 600 for new writes: `plan.py` adds `DIRECTION_STORY_CHARS = 600` used
     by create/update validation; `lesson_occurrences.py:327` `max_length` 600; web `PLAN_LIMITS.directionChars`
     600 with a live counter. DB column and CHECK unchanged (no migration). Stored plans above 600 stay
     readable; the form shows "Chỉ 600 ký tự đầu được dùng cho câu chuyện" and requires trimming at the
     next save. Verify first that no code copies a library lesson direction into a plan (plan.py comment
     L26-27 says limits equal library limits "so a whole library lesson can be copied"; unverified which
     fields are copied).
  2. Objectives: show "6 mục tiêu đầu, mỗi mục 200 ký tự, được dùng cho câu chuyện" beside the field
     and a counter; no cap change (D2).
  3. Help text (Vietnamese, wording reviewed by the team) in the lesson editor and the plan form:
     lesson knowledge decides what the story teaches; direction, objectives and activity title guide how
     it is told and add no facts; when the drawing differs from the lesson subject, lesson facts are not
     used and only direction sentences that name the drawn subject are kept (`WRK/story_writer/plan.py:164-170`,
     `draft_adapter.py:202`); saving creates a new plan revision or lesson version and runs already
     created keep their snapshot (pin holds `plan_revision_id` and `plan_hash`,
     `BE/infrastructure/story_teacher/repository.py:217-229`; lesson pin snapshot,
     `parent_story_repository.py:3757`).
  4. Pack lessons (P8) keep `script_direction` <= 600 so a teacher who copies it never hits the cap.
- Steps: backend constant + schema + validation -> OpenAPI snapshot -> web limit, counter, warning,
  help text -> tests.
- Tests: backend unit: direction of 600 accepted, 601 rejected with the field error code on create
  and update; existing 2000-character plan still readable; `teacher_lesson_direction` output equals
  input for <=600. Contract: OpenAPI snapshot shows `maxLength: 600`. Web Vitest: counter, warning on a
  stored long direction, help text present on both forms.
- Acceptance: no Teacher input field accepts text that is later cut without a visible warning; help
  text visible on both forms; backend and web tests, ruff, mypy, web lint and typecheck pass.
- Size S. Depends on P2 (SRS note optional; technical limit). Risk: released web build sends 601-2000
  characters and gets a 422 (web and API ship together; acceptable).

Review changes: also add a 120-character counter on the activity title and, on the objectives list, the
note that objectives 7-12 are not used. Acceptance reads: every Teacher field whose text can be cut shows
the limit beside it.

Code review changes (P3): today `teacher_lesson_direction_text` returns nothing when the direction is
empty, so objectives and activity title are dropped silently
(`BE/infrastructure/story_teacher/story_activity.py:181-187`). Send them without a direction and test
that case (D19).

### P3b. Parent mobile: activity suggestions fail on a long lesson instruction

- This is the error the owner hit while testing (2026-12-12), on Parent mobile, not the web Teacher
  screen.
- Cause (near certain; the lesson text itself was not read): the backend sent `instructions_text` up to
  1400 characters, the activity worker rejects the whole request above 700
  (`MODAL_INPUT_NOT_ALLOWED`).
- Done, uncommitted, not deployed: the backend limit is 700
  (`BE/application/services/parent_activity_suggestions.py`) with tests. Backend deploy only, no Modal
  deploy.
- Left in P3: (1) ship the fix to the deploy branch (commit and push need the owner's yes);
  (2) the lesson editor tells the writer that AI suggestions read only the first 700 characters of an
  activity instruction, so the cut is not silent; (3) pack lessons (P8) keep activity instructions
  <=700; (4) check on Parent mobile that suggestions load for a lesson longer than 700.

## P4. Preschool content rules (backend)

- Goal: one code rule for preschool lesson knowledge: exactly 4 ideas, the D17 number rule, no science terms.
- Current state: Fact 7. No number or term filter in backend fact checks; band 36-71 asks for 5 facts
  (`learning_script.py:77`) and `_FACTS_BY_AGE` gives 5 (`knowledge_card.py:23`). Worker has a
  quantity pattern for its own checks (`WRK/story_writer/checks.py:120`).
- Changes:
  1. New pure module `BE/domain/preschool_content.py`: `IDEA_KINDS = ("WHAT_IT_IS", "PART", "USE",
     "PLACE")` (name, visible feature, sound or use, place; D3); `check_lesson_notes(text) -> list[code]`
     for structured pack notes (exactly 4 sentences, one per idea in that order, <=10 words each,
     matching the worker's preschool cap at `learning_story.py:330`); `check_fact_text(text) -> list[code]`
     (the D17 number rule below and a short science-term list). Word lists live in the module with a comment that the content reviewer owns them.
  2. `learning_script.BANDS[0]` fact count 5 -> 4; `_FACTS_BY_AGE[0]` 5 -> 4. Scenes stay 5 (D4).
  3. Backend accepts kind `PLACE` in returned facts (`learning_script.py:269`) so P5 can send it; stored
     scripts with old kinds stay valid.
  4. Returned facts for ages 36-71 that break `check_fact_text` are logged with a named code and
     kept; enforcing is the worker's job (P5), so a filter never leaves a story with 3 ideas.
  5. Web lesson editor: soft warning when a 36-71 lesson's notes break `check_lesson_notes` (D5: warn).
     A small TypeScript twin of the word lists, kept equal by a shared JSON file under
     `BE/resources/preschool_content_vi.json` read by both (or a backend validate endpoint; D5).
- Steps: domain module + tests -> band numbers -> PLACE acceptance -> returned-fact check -> web warning.
- Tests (backend unit): 4 valid ideas pass; missing PLACE, a fifth idea, a digit, "km/h", a listed term,
  an 11-word sentence each give their code; "hai tai" and "bốn bánh xe" pass; "sống năm năm" is
  blocked; band for 36 and 71 gives `fact_count` 4; a script with a
  `PLACE` fact parses; old-kind scripts still parse; `build_learning_request` for a 36-71 child with lesson
  notes sends `fact_count` 4 and source `LESSON`. Web Vitest: warning shown and not blocking.
- Acceptance: all tests pass; no change to the learning-request schema name
  (`sketch2life.learning-request.v1`); old worker still accepts requests (fact_count 4 within 3..5).
- Size M. Depends on P2. Risk: the word lists may still block a harmless
  sentence or miss a number, so review the case table with real pack text.

Number rule (D17), the single definition used by the backend, the worker and the web twin:
- A digit is always banned. The abbreviations km, km/h, kg, g, cm, m, l are always banned,
  matched as whole words, ignoring case ("mèo" and "lá" pass).
- "mươi", "chục", "trăm", "nghìn", "ngàn", "triệu", "tỷ" and "tỉ" are banned everywhere ("một trăm con bò" is blocked); only small
  counts are allowed.
- A number word (một, hai, ba, bốn, năm, sáu, bảy, bẩy, tám, chín, mười and compounds) is banned only when the next word is a unit or time word: năm, tháng, tuần,
  ngày, giờ, phút, giây, tiếng, tuổi, mét, cây số, ki-lô, ki-lô-mét, ký, kí, cân, lạng, tấn, phân,
  lít, độ, phần trăm. So "có năm cánh"
  passes and "sống năm năm" is blocked. A unit or time word without a number before it passes.
  One deliberate exception: the story opener "Một ngày nọ" passes.
- Number words before anything else ("hai tai", "bốn bánh xe", "một chú mèo") pass.
- One shared case table is tested by all three implementations. Pass: "mèo", "lá", "hai tai",
  "có năm cánh", "Một ngày nọ". Blocked: "sống năm năm", "một trăm con bò", "5 kg",
  "nặng năm tấn", "chạy năm cây số", "một ngàn con".
- Known side effect of "tiếng": "kêu hai tiếng" is blocked; write the sound without a count
  ("kêu gâu gâu").

The exactly-4-kinds rule applies to source `LESSON`. A free drawing at 36-71 months gets at most
4 facts under the same content rules, with `PLACE` optional (D18).

Code review changes (P4):
- Plot mode: `BE/domain/learning_script.py:417` caps told facts at 3. Raise it to 4 when the fact source
  is `LESSON` and the age is under 72 months; all other cases keep 3. Test both.
- D17 meets an existing age limit: counting stops at 5 under 60 months and at 10 under 72
  (`count_limit`, worker `learning_story.py:111-118`, same table in the backend), so "sáu chân" passes
  D17 but is dropped at 48 months. Pack tests also require every counted number to be at most 5.
- Add the occupation words (bác sĩ, cô giáo, thầy giáo, công an, cảnh sát, cứu hỏa, đầu bếp) to
  `_PERSON_WORDS` in the backend (and in the worker, P5).

## P5. Worker returns the 4 ideas

- Goal: stories for 36-71 months teach exactly the 4 lesson ideas, without numbers or science terms.
- Current state: Fact 7 (prompt kinds, bounds, "preserving counts and quantities").
- Changes: `WRK/learning_story.py`: `_KINDS` adds `PLACE`; for `child_age_months < 72` the facts prompt
  asks for exactly 4 facts, one of each kind, from `lesson_notes` when source is `LESSON`, under the D17 number rule, no
  units or science terms; the facts check rejects a fact that breaks the D17 rule or uses a listed
  term (rule copied into the worker because it cannot import the backend; do not reject with the
  `_QUANTITY` pattern of `story_writer/checks.py:120`, which would block "hai tai") -> retry -> existing fallback. Plot mode keeps its relevance rule
  (lesson facts dropped when the drawing differs).
- Steps: code + worker unit tests -> owner-approved Modal deploy (gate G2) -> one approved verification run.
- Tests (worker unit, no Modal): prompt for 48 months asks for 4 kinds; a draft with "chạy 60 km/h"
  is rejected; 4 valid facts pass; "hai tai" is not rejected, "sống năm năm" is; a free drawing at 48 months
  returns at most 4 facts and does not require `PLACE`; ages >= 72 behave as before.
- Acceptance: unit tests pass; after the approved deploy, one staging story for a 36-71 pack lesson
  shows 4 facts of the 4 kinds and no digits (evidence in the feature folder).
- Size S-M. Depends on P4 (backend accepts `PLACE` first). Risk: until deploy, old workers return 4 facts
  of the old kinds (no PLACE); acceptable interim.

Review changes: a `LESSON` draft that does not hold 4 facts of 4 kinds is retried, then goes to the
existing fallback (whether the fallback yields 4 kinds is unverified; check before coding). Gate G2 needs
P4 deployed to staging, not only written, because the backend must accept `PLACE` first.

Code review changes (P5), plot (pipeline) mode, for source `LESSON` under 72 months only:
- `story_writer/plan.py` `_plot_facts`: return up to 4 (today `min(3, fact_count)`), and do not drop a
  lesson `PART` fact because the part is not visible in the drawing. A drawing of another subject still
  drops lesson facts, as today.
- `learning_story.py` plot drafting accepts 2 facts today (L503-504): for this case it needs 4, retries,
  then keeps the existing fallback. The plot prompt asks for 4, not "two or three".
- Worker test: each pack's 4 notes survive `_plot_facts` (other filters there, such as sentence length
  and undrawable actions, must not drop an approved note). Lane F adds `story_writer/plan.py`.
- Whether staging runs the plot pipeline is not confirmed (`settings.py:102`, default off); both modes
  are tested.

## P6. Ages 36-71 for lessons and child profiles

- Goal: new lessons and new or edited child profiles are 36-71 months; nothing stored breaks.
- Current state: Fact 1. Lesson age band is an opaque ref, not checked against a list
  (`BE/infrastructure/lesson_library/service.py:192-215`, from the first draft; re-check line numbers).
- Changes:
  1. Lessons: web teacher and admin editors offer only `age-36-71-months-v1`; lesson create and new
     version reject other refs with a field error; existing older-band lessons stay readable
     ("Nhóm tuổi khác", already in `ageBands.ts:18-20`).
  2. Profiles: request schemas `CreateParentProfileRequest`, `PatchParentProfileRequest`,
     `CreateProfileRequest`, `EditProfileRequest` -> `le=71`. Response and snapshot schemas
     (`parent_story_runs.py:51,74`, `profile_sharing.py:93`) keep 120 so stored data still reads.
     Story start: `parent_story_runs.py:315` -> 36..71 with a named code (`PROFILE_AGE_OUT_OF_SCOPE`).
     Same rule for Teacher runs (class child age; check the BE1/teacher child path, unverified).
     Mobile `profileRules.ts` 36-71 and message "Tuổi phải nằm trong khoảng 36–71 tháng."; mobile band
     types keep the three values for reading old data.
  3. Existing profiles 72-120 (proposal, D6): no migration, no deletion. They stay listed, readable and
     deletable; finished stories stay viewable; a new story is refused with a clear message
     ("Ứng dụng hiện dành cho bé 36–71 tháng (3 đến dưới 6 tuổi)"); editing the age down into 36-71 is allowed. DB CHECKs stay
     36..120 / 36..155. Count of such profiles on staging is unknown (read-only query by the owner).
- Steps: SRS Rev88 approved -> backend schemas and checks -> OpenAPI snapshots -> web band lists ->
  mobile rules and message -> Bruno request bodies that use ages > 71 updated (bulk; owner-run `agy`
  allowed).
- Tests: backend unit/API: create profile 36 and 71 ok, 35 and 72 rejected; patch 72 rejected; reading
  a stored 100-month profile ok; story start for 100 months -> 422 named code; lesson create with
  72-107 band rejected, update of an existing 72-107 lesson ok. Web Vitest: one band offered. Mobile
  Vitest: `profileRules` boundaries 35/36/71/72.
- Acceptance: AC-62 (as amended) boundaries pass; no stored row changed; contract snapshots updated.
- Size L (many schemas, three clients). Depends on P2. Risk: released mobile builds still offer up to
  120 and get a 422 (shown through the existing error path; verify the message is readable).

Review changes: the range is "36-71 months" (3 to under 6); messages and SRS text say that, not "3-6".
Before D6 is closed, the owner runs a read-only count of profiles aged 72-120 months on staging.

Code review changes (P6), more places with the old 120-month limit:
`MOB/src/parent/presentation/navigation/parentFlowV1.ts:756` (message),
`WEB/shared/api/teacherRosterApi.ts:31` (the Teacher child path, so that item is now verified),
`WEB/shared/api/teacherProfileShareApi.ts:36`,
`WEB/modules/teacher/components/TeacherSketchDeckPanel.tsx:46`,
`WEB/modules/platform-admin/pages/AdminContentPages.tsx:44,120`. Reading stored or shared older profiles
must keep working where the check is on incoming data.

## P7. Occupation recipes

- Goal: five new reviewed recipes: doctor, teacher, police officer, firefighter, chef.
- Current state: Facts 2-4. Shapes allowed: circle, oval, arc, line, dot, triangle, rect, curve,
  polyline (`drawing_recipe.py:40-45`). Astronaut (`vi.astronaut.simple.json`, 8 steps) is the person
  precedent: big round head first, body polyline, arms, legs, one identifying item.
- Changes:
  1. Files `BE/resources/drawing_recipes/vi.{doctor,teacher,police_officer,firefighter,chef}.simple.json`
     in schema `sketch2life.drawing-recipe.v1`. Same simple body for all five: head circle (biggest
     part, first), eyes and smile, body, arms, legs, then ONE identifying prop or garment:
     doctor = stethoscope loop and round end (no needle, no syringe); teacher = book held or small
     board; police officer = peaked cap and badge (no gun, no baton); firefighter = helmet with front
     shield and a hose coil (no flames); chef = tall chef hat and apron. Target 5-7 steps, <=14 strokes.
  2. Aliases (reviewed): e.g. "bác sĩ", "cô bác sĩ", "chú bác sĩ"; "cô giáo", "thầy giáo", "giáo viên";
     "chú công an", "cảnh sát", "công an"; "lính cứu hỏa", "chú lính cứu hỏa", "cứu hỏa"; "đầu bếp",
     "chú đầu bếp", "cô đầu bếp". Add "xe cứu hỏa" style phrases to `_OTHER_THINGS` only if a test shows
     a wrong match.
  3. Catalog binding (D7, recommended a): (a) keep the 18-topic catalog unchanged and add a
     `PATH_ONLY_SUBJECTS` set to `test_drawing_recipe_library.py` (expected files = catalog subjects +
     path-only subjects); or (b) add an "Nghề nghiệp" topic to the catalog (changes `CATALOG_REVISION`,
     which released clients rotate).
  4. Content safety: add "kim tiêm", "súng", "dùi cui", "lửa" to a recipe word check for these files
     (instruction text) as a test, not a domain rule change.
- Steps: draft shapes (Codex terra medium) -> render previews (existing guide build) -> team review of
  pictures and aliases -> tests.
- Tests: existing parametrized `test_every_stored_recipe_passes_every_check` covers each file;
  new cases in `test_common_names_find_the_subject` for every alias; a test that no instruction holds the
  banned words; `build_recipe_guide(["bác sĩ"])` returns a guide with 5-8 stages.
- Acceptance: `check_recipe == []` for all five; every alias finds its recipe and no existing alias test
  changes result; team review recorded in the feature evidence.
- Size M. Depends on P2 (D8 on level). Risk: people are harder to read at 3-4 years; keep one prop only.
  A broken file blocks the whole recipe library (Fact 2), so the library test must run before merge.

Review changes: the 10 reused recipes have 7-8 steps and the validator allows 5-8. Judge them with one
child trial or team review; shorten only the ones that prove too long (D8).

Code review changes (P7): occupation subjects are people; the story code does not know these words and
scene prompts say "Add no person" (`learning_story.py:643`). After the `_PERSON_WORDS` change is
deployed, run one approved staging story on an occupation drawing (part of gate G2) before writing the
five packs.

## P8. 15 lesson packs

- Goal: 15 complete, reviewed, versioned lesson packs that pass every downstream input check and are
  published on staging.
- Current state: Fact 8 (creation path), Fact 9 (activity limits). No pack format exists.
- Changes:
  1. Pack files `BE/resources/lesson_packs/vi.rv3.<subject_id>.json` (D9 on location):
     `schema_version: "sketch2life.lesson-pack.v1"`, `pack_key`, `topic_key`, `order`, `subject_id`,
     `content` (exactly the `LessonContentInputV1` shape: title, topic, `target_age_band_ref`
     `age-36-71-months-v1`, version 1, objectives <=6 x <=200, `drawing_subject` that resolves to the
     recipe, `drawing_steps_text`, `subject_learning_notes` = the 4 ideas, `script_direction` <=600,
     `script_following_allowed: true`, one `outdoor` activity), and `review`
     (`status` DRAFT|APPROVED, `author`, `reviewer`, `reviewed_at`, `approved_sha256` of `content`), the
     same pattern as knowledge cards.
  2. Loader `BE/infrastructure/lesson_library/lesson_packs.py`: parse, validate, canonical hash
     (`canonical_content_hash`, `BE/domain/lesson_library/model.py:19`), APPROVED + hash match required.
  3. Apply tool `backend/tools/apply_lesson_packs.py`: dry run by default; with `--apply` it calls the
     platform-admin API (create -> submit as author; approve -> publish as a second, independent admin),
     skipping a pack whose published version already has the same content hash. Tokens come from
     environment variables, never printed or logged. The owner runs it on staging (gate G5).
  4. Writing: team writes the Vietnamese text (D13); an AI draft may be used only as a starting point and
     is marked as such until a named reviewer approves it.
- Steps: format + loader + tests (with 1 sample pack) -> team writes 15 packs (needs P4 rules, P7
  recipes) -> review and approve -> apply dry run -> owner applies on staging.
- Tests (backend unit, parametrized over the 15 files): parses into `LessonContentInputV1`;
  `validate_content` passes; APPROVED and hash matches; `check_lesson_notes` == []; `check_fact_text`
  == [] for objectives and direction; `find_recipe([drawing_subject]).subject_id == subject_id`;
  every activity field, after `" ".join(text.split())`, is within the worker limits of Fact 9 (no
  truncation, `instructions_text` <= 700); `teacher_lesson_direction_text` of the pack equals the
  unclipped join; `build_learning_request` for 48 months gives `fact_count` 4 and source `LESSON`;
  3 topics x 5 packs, unique `order`. Tool: unit test with a fake HTTP client (create/submit/approve/publish
  order, idempotent skip, no token in output).
- Acceptance: 15 APPROVED packs pass all tests; dry run lists 15 creates; after the owner's staging run
  the 15 lessons are PUBLIC and readable through `/api/lesson-library/v1/me/lessons`.
- Size L (content is the long pole). Depends on P3 (600 cap), P4, P7. Risk: an edit made in the admin
  UI on staging changes the hash and the path no longer finds the lesson (P9); edits go through the files.

Review changes: the pack hash must be taken over the same normalised content the server stores
(`LessonContentInputV1` dump, not the raw file). Each pack keeps `previous_approved_sha256`, a list (empty on the first
release), so an older published version still matches. Order on staging: deploy the backend (new and previous hashes) first, while
the server still holds the old content, then run the apply tool (G5). On the first release there is
no previous hash, so lessons show "Sắp có" until the apply run.

Code review changes (P8): the stored hash is verified:
`canonical_content_hash(content.model_copy(update={"illustration": None}).stored_dict())`
(`platform_admin.py:65-67`, `platform_publication.py:156`). The pack loader uses the same steps.

## P9. Learning path API

- Goal: the Parent app gets the fixed path: 3 topics x 5 lessons, in order, each linked to its published
  lesson.
- Current state: no path resource or endpoint (checked `BE/resources`, routers). Topic catalog is a
  different grouping (Fact 3).
- Changes:
  1. Resource `BE/resources/learning_path_vi_v1.py`: revision `learning-path-vi-2026-12-v1`; topics
     `animals` "Động vật", `vehicles` "Phương tiện", `occupations` "Nghề nghiệp" (titles reviewed by the
     team); each lesson = `pack_key`, `subject_id`, Vietnamese title, order.
  2. Service `BE/application/services/parent_learning_path.py` + repository read: for each pack, the
     published PUBLIC platform lesson whose current version `structured_content_hash` equals the pack's
     approved hash or one of its `previous_approved_sha256` (current one first) (D10; alternative is a mapping table, which needs a migration).
  3. `GET /api/parent/v1/learning-path` (Parent auth) -> `ParentLearningPathV1`: `revision`, `topics[]`
     of `{topic_key, title_vi, lessons[] of {pack_key, order, title_vi, subject_id, lesson_id | null,
     version_id | null, available}}`. Plain ordered list, no locking, no progress (D11). New router file
     registered in the app; OpenAPI snapshot updated; one Bruno request (owner-run `agy` allowed).
- Tests: unit: resource has 3 x 5 unique keys matching the 15 pack files; service with a fake repository
  returns `available: false` for an unpublished pack and the ids for a published one; a previous approved hash ->
  available; unknown hash -> unavailable. Contract: schema `extra="forbid"`, OpenAPI golden updated; auth: non-Parent -> 403
  (pattern of existing Parent routers). `python tools/validate_architecture.py` passes (domain/application
  layering).
- Acceptance: endpoint returns 15 lessons in fixed order; with the packs applied on staging all 15 are
  available.
- Size M. Depends on P8 (pack hashes). Risk: none for old clients (new endpoint only).

Code review changes (P9): each lesson in the response also carries `topic_vi` and `drawing_subject` from
the pack, so the app can prefill the story flow.

## P10. Mobile learning path screen

- Goal: a parent picks a topic and a lesson in order and lands in the existing lesson session.
- Current state: Fact 11 (two tiles; lessons via `/api/lesson-library/v1/me/lessons`).
- Changes: API client method `getLearningPath()`; new screen `MOB/src/parent/presentation/screens/PreschoolPathScreen.tsx`
  (3 topic sections, 5 lesson cards each, unavailable lessons shown greyed with "Sắp có"); a third tile
  "Lộ trình cho bé" on `LearningPathScreen.tsx` (D11: added tile, not a replacement); choosing a lesson
  starts a path entry with that `lesson_id` (see the code review changes below) (navigation in
  `MOB/src/parent/presentation/navigation/parentFlowV1.ts`; exact handoff function unverified).
  Pure view-model `MOB/src/parent/application/learningPathViewModel.ts` for testability.
- Tests (Vitest): view model orders topics and lessons, marks unavailable, keeps Vietnamese titles
  verbatim; API client parses the contract and rejects a malformed body; `node scripts/validate-ui-copy.mjs`
  passes. Manual on Android: open path -> "Con mèo" -> lesson session starts -> guide plays.
- Acceptance: tests and typecheck pass; manual check recorded with a screenshot in the feature evidence.
- Size M. Depends on P9. No native change (ships with any build). Risk: touches navigation also touched
  by P13 only if the guide screen changes; keep P10 to path files and the start tile.

Review changes: the guide is opt-in today (`IdeaScreen` switch, then `createGuide()` in
`useParentController.ts`, which calls `generateSketchGuide`). For a lesson opened from the path, P10 keeps
its `pack_key` through the flow, turns the guide on by default and makes `createGuide()` call the P11
route instead. Lane H owns this. Vitest: path lesson calls the P11 route; free drawing and other lessons
call today's route.

Code review changes (P10): the existing lesson flow cannot be reused. `chooseLesson` only accepts a
lesson already in the loaded list of 50 and then opens the 18-topic picker, which has no occupations;
skipping it leaves the topic empty and `createGuide()` returns without opening a guide. P10 adds its own
entry function: fetch the lesson by id, set the lesson, `topic` (`topic_vi`) and the intended drawing
subject (`drawing_subject`), turn the guide on, keep `pack_key` and `subject_id`, and go to step `idea`.
`ParentExpoApp.tsx` passes `subject_id` to `SketchGuideScreen` for P13. Vitest covers the entry
function, including an occupation lesson and a lesson not in the first 50.

## P11. Path lesson guide pinned to its recipe

- Goal: a path lesson always shows the recipe guide its clips were made for.
- Current state: `BE/interfaces/http/routers/parent_ai.py` (`generate_sketch_guide`) returns an approved
  catalog drawing first and falls back to the bundled recipe (`parent_guide.py`, `build_parent_svg_guide`).
  The recipe response already carries the recipe digest in `derivation.source_guide_sha256`
  (`recipe_guide.py`), so no new response field is needed.
- Changes: `GET /api/parent/v1/learning-path/{pack_key}/guide` (Parent auth) returns
  `build_parent_svg_guide` for the pack's subject, without any catalog lookup, using the existing response
  model; unknown `pack_key` -> 404. OpenAPI snapshot updated. Timing stays computed in the app as today.
- Tests (backend unit): all 15 pack keys return a recipe guide whose digest equals
  `recipe_file_sha256(file bytes)` (SHA-256 after CRLF -> LF; new helper in `recipe_guide.py`, used by
  the library loader too);
  a catalog drawing for the same topic does not change the result; unknown key 404; non-Parent 403.
- Acceptance: tests pass; existing free-drawing guide route unchanged.
- Size S. Depends on P7, P9. Risk: low (new route only).

## P12. Dropped

Stroke-drawing effects in the Parent app (Reanimated, pen tip, confetti). Dropped by the owner on
2026-12-12: note item 4 means subject motion in the story video (P15). The number is not reused.

## P13. Spoken narration per drawing step

- Goal: when a drawing step starts, the app plays a short reviewed clip that says what is being drawn.
- Current state: Fact 12 (TTS exists, CPU-only, preset voice); no guide audio anywhere; `expo-av` present.
- Changes:
  1. Narration text files `BE/resources/guide_narration/vi.<subject_id>.json`: `subject_id`,
     `recipe_sha256`, `steps[]` of `{step_index, text_vi}`, `review` block (as packs). Text <=100
     characters (TTS clause limit), says what is drawn ("Mình vẽ cái đầu tròn thật to nhé."),
     passes P4 `check_fact_text`. 15 files, one per lesson recipe (about 15 x 5-8 = up to 120 clips).
  2. Generation tool `tools/generate_guide_narration.py` (owner-run, gate G3): for APPROVED text only,
     calls the deployed `synthesize-narration-clause` through `ModalNarrationSynthesizer.synthesize_many`
     (`BE/infrastructure/story_video/modal_narration.py:103`), converts WAV -> AAC `.m4a` mono 22.05 kHz
     about 48 kbit/s with `ffmpeg`, writes `MOB/assets/guide-narration/<narration_key>.m4a`, where `narration_key` is
     `<subject_id>.<recipe_sha256[:12]>.<step:02d>`, and a generated
     manifest `MOB/src/parent/presentation/components/guideNarrationClips.ts` (static `require` map plus
     SHA-256 per clip). No new Modal function, no deploy. Alternative (D14): a team member records the
     clips; same file names and manifest, no Modal spend.
  3. Review: a team member listens to every clip; a review table in the feature evidence lists key,
     text, SHA-256, reviewer, OK/redo. Asset path follows the existing generated -> approved -> applied
     rule (AGENTS.md rule 6 applied to audio). Only approved clips enter the manifest.
  4. Shipping: clips are bundled in the app (no storage, no CDN, works offline), so they need a new
     app build (`expo-av` is already a dependency; no new native module). Total size estimate 2-3 MB (about 120 clips x 20 kB; unverified).
  5. Playback `MOB/src/parent/presentation/components/guideNarration.ts`: on stage start, stop the
     previous clip, play the clip for the key built from the lesson's `subject_id`, the guide's
     `derivation.source_guide_sha256` and the step number, if the manifest has it, else silence;
     stop on unmount, replay restarts; a mute toggle on the guide screen, default on, remembered on the
     device with `expo-file-system` (no storage library in `package.json`; D15).
  6. Test that each narration file's `recipe_sha256` equals the current recipe file hash, so a recipe
     edit forces new text review and new clips. The hash is `recipe_file_sha256` from P11 (CRLF -> LF);
     the generation tool imports the same helper and does not compute it itself.
- Tests: backend unit: 15 files parse, APPROVED, step count equals recipe steps, text rules pass, hash
  equals `recipe_file_sha256` (SHA-256 after CRLF -> LF). Mobile Vitest: key -> clip map, unknown key silent, mute stops playback, replay
  restarts. Tool unit test with a fake synthesizer (skips unapproved text, writes manifest, deterministic
  names). Manual Android: volume, no overlap on fast replay, mute remembered.
- Acceptance: every step of the 15 lesson recipes has an approved clip; the build plays the right clip at
  each step; no runtime network or model call for narration (check device network log).
- Size M. Depends on P7 and P8 (final recipes), P11 (pinned guide). Risks: VieNeu licence for
  bundled redistribution is not recorded (D14, checked before G3); `expo-av` is deprecated from
  Expo 53 (move to `expo-audio` at the next SDK upgrade); a recipe edit after recording invalidates its clips.

Review changes:
- One clip per step, not per stroke. Steps advance only when the adult presses "Bước tiếp"
  (`SketchGuideScreen.tsx`), so stroke timing does not change. A clip plays to its end; only pressing
  another step or leaving the screen stops it; "Xem lại cách vẽ" replays it. Add a Vitest for these rules.
- Gate G3 does not open until the VieNeu licence for bundled redistribution is checked.

## P14. Story quality for ages 36-71 months

- Goal: a preschool story reads as one story, every sentence can be seen on screen, and the 4 ideas
  are part of what the character does.
- Evidence of the problem (two demo videos reviewed on 2026-12-12, `demo-cho.mp4`, `demo-thuyen.mp4`):
  the dog story inserts "Chó là động vật có vú." and "Chó con bú sữa mẹ." while the dog is walking,
  and says the ears move and the tail wags while the picture stands still. Which story path produced
  these two videos is unknown.
- Current state (read in code): the plot pipeline writer prompt
  (`WRK/story_writer/prompts/writer.txt`) already asks for 5 scenes (wish, obstacle, try, success,
  ending), facts woven into actions, only movement verbs the engine can draw, and at most 12
  syllables per sentence for ages 3-5. The pipeline is behind a flag that is off by default
  (`staging_story_pipeline_enabled`, `BE/infrastructure/config/settings.py:173`). The other script
  prompt (`WRK/learning_story.py`) asks for one continuous story but has no obstacle and resolution
  shape. The dog sentences break the writer prompt rules, so they probably came from another path or a
  fallback (inference).
- Steps:
  1. Before any code: find which path staging runs and which path produced the two videos (owner reads
     the flag value; no secret is copied into the folder).
  2. If the plot pipeline is off: decide whether to turn it on (D21). Its cost per story is unknown.
  3. If it is on and the sentences above still appear: find which of its prompt rules has no code check,
     and add checks in `WRK/story_writer/checks.py` for a standalone fact sentence and for a sentence
     that names a movement or body part the scene does not draw.
  4. For the 15 pack lessons, the team writes `script_direction` (<=600) as a short outline: wish,
     obstacle, what the character does, ending. The model still rewrites the sentences, so adult review
     stays.
- Acceptance: the team reads one staging story for each of the 15 packs and two free drawings against
  four questions: is there one goal and an ending; can every sentence be seen; is each of the 4 ideas
  tied to an action; is any sentence longer than 12 syllables or written like a textbook. Results go in
  the feature folder.
- Depends on P5 and P8. Lane F (worker) and the content writers. A worker change needs a Modal deploy
  under the G2 rule. Size S if the flag is the only change, M if checks are added.

## P15. Subject motion in story videos

- Goal: the drawn subject looks alive in the story video. This is what note item 4 means
  (clarified on 2026-12-12); Stroke drawing in the app does not answer it.
- Evidence (frames of `demo-cho.mp4` and `demo-thuyen.mp4`, rendered by the `layers` engine, CPU):
  - The dog slides as one rigid body; only the legs and tail swing a little; head and ears are fixed.
  - The boat slides flat; rocking and bobbing are too small to notice.
  - The subject leaves the screen and walks back in at scene changes, also when the sentence is about
    looking or stopping.
  - While standing, the whole picture is still (about 15 of 30 s in the dog video, ffmpeg
    `freezedetect` at -55 dB), also while the sentence says the tail wags.
- Current state (read in code, `BE/infrastructure/story_video/layers/`): walk rise `_WALK_BOB` 2.5 px
  at 720 lines; boat rock 2 degrees and 2 px on a crossing (`renderer.py`); the tail wags on a standing
  subject only for stage action `wag`; consecutive scenes with the same traveller and facing always
  cross (`engine.py`, `_prepare_crossings`).
- Changes, in this order:
  1. Cross only when the next sentence moves on; otherwise keep the subject in place.
  2. Idle motion whenever the subject stands: breathing, gentle tail swing; boat always rocks.
  3. Stronger walk and boat motion: larger rise, slight body tilt, ease in and out, larger rock and
     bob, short wake lines. Exact values are chosen from rendered before/after clips.
  4. Narrated action becomes motion: wag, hop over an obstacle. An action the engine cannot draw (ear
     movement) is not written by the story (P14).
  5. Head and ear motion only if the part cutter already returns those parts (not verified).
- Tests: layer engine unit tests for the crossing rule and for "no two identical frames longer than
  0.5 s while a subject is on screen"; existing layer tests stay green.
- Acceptance: the same two stories rendered before and after; the team picks "after". No GPU.
  Rendering real assets may need the stored run files (not verified).
- Depends on P2. New lane I: `layers/renderer.py`, `layers/engine.py`, `layers/bend.py`,
  `BE/domain/layer_rig.py`. Size M.

## P16. Error fixes and UI on Parent mobile and web Teacher (later, not started)

- Goal: fix the errors found on both surfaces and the UI of the screens where they appear.
- Owner decision (2026-12-12): put it in the plan; do not do it now.
- Audit done (2026-12-12): `tmp/rv3-audit/AUDIT.md`; 1 blocker, 12 major, 17 minor. No app was run.
- Proposed order: (1) M-01 backend deploy; (2) uploads M-02, M-03, W-01, W-02 and the custom subject
  gate M-04; (3) error messages, input limits and silent polling (M-05, W-04, minors); (4) VNPay
  reconcile B-01, M-06 and the rest. M-14: build mobile only from the deploy revision.
- Scope: UI changes are limited to screens with a listed error unless the owner names more screens.
- Depends on the audit and on approval (G1). Size unknown until the audit is read.

## P17-P21. School review notes (2026-12-12), added by the owner

- P17 Video model and teacher video settings. Spike first: current layer engine vs one video model on
  the same two drawings (quality, distortion of the child's drawing, wait time, cost). Modal spend needs
  the owner's approval per run. Then teacher settings (candidates: length, motion level, voice speed,
  setting), stored by the backend and passed to the worker. Size unknown. Needs SRS text.
- P18 Real-world link per drawing step: one sentence per step tying the part to the real thing (merged
  into P13 narration), a licensed real photo after the drawing, a parent prompt.
- P19 Montessori lesson detail in the P8 pack format: aim, real objects or photos, three-period lesson,
  practical activity, self-check, parent observation. The 4 knowledge ideas stay. Activity
  `instructions_text` stays <=700 unless fields are split or the worker limit is raised (Modal deploy).
  Reuse FEAT-002 and ADR-0012; sources are checked by a team member.
- P20 Reports and the Excel testing report in the school's template (template not yet received). Only
  executed cases are marked Pass. Team members write the documents in their own words.
- P21 Demo script: start the video render first, demo the path and activities while it runs, keep one
  clearly labelled pre-rendered backup, check activity suggestions before the demo, no deploy during it.
- Priority: M-01 deploy, then learning path demo (P9-P11), then P17-P19.

## Execution order

1. P2 (folder, SRS draft). Owner approves SRS Rev88 and TASK_APPROVAL.
2. In parallel: P3, P4, P6 (backend + web + mobile profile parts), P7, P15.
3. P5 code after P4; deploy at gate G2 only after P4 is deployed to staging.
4. P8 after P3, P4, P7 (format and tests can start with P4; content needs P7 pictures).
5. P9 after P8 format exists (hash source); P10 after P9.
6. P11 after P7 and P9, then the P10 guide wiring. P13 text after P7/P8; clips after text approval (G3); ships with a new app build (G4).
7. Staging: deploy the backend with P8 and P9, then apply packs (G5).
8. P14 step 1 can run at any time before code; its acceptance read-through runs after step 7.

## Parallel lanes (no two lanes edit the same file)

| Lane | Items | Files owned |
|---|---|---|
| A backend content | P4 -> P8 -> P9 -> P11 | `BE/domain/preschool_content.py`, `learning_script.py`, `knowledge_card.py`, `lesson_packs*`, path resource/service/router |
| B teacher direction | P3 | `plan.py`, `lesson_occurrences.py` schema, `story_activity.py`, web `TeacherOccurrencePage.tsx`, `teacherOccurrenceApi.ts`, `TeacherApiLessonPage.tsx` help text |
| C ages | P6 | profile/be1 schemas, `parent_story_runs.py`, lesson library service, `ageBands.ts`, `profileRules.ts` |
| D recipes | P7 | `resources/drawing_recipes/vi.<5 new>.json`, `test_drawing_recipe_library.py`; `recipe_guide.py` helper (lane A does P11 after it) |
| E guide player | P13 (mobile) | guide component, `SketchGuideScreen.tsx`, narration player and assets |
| H path mobile | P10 (after P9, P11) | path screen, view model, `ParentApi.ts`, `useParentController.ts`, `IdeaScreen.tsx`, `ParentExpoApp.tsx` |
| F worker | P5 | `WRK/learning_story.py`, `WRK/story_writer/checks.py`, `WRK/story_writer/plan.py` |
| G narration content | P13 (text, tool) | `resources/guide_narration/`, generation tool |

Shared-file conflicts to sequence: P3 and P6 both touch web teacher lesson editor files (P3 help text,
P6 band list): run P3 first or give both to one implementer. P4 web warning and P3 help text are in the
same lesson editor: same rule. P6 and P9/P11 both regenerate the OpenAPI snapshot: regenerate in the later
one. P10 should not add a mobile dependency.
Default implementer: Codex `gpt-6.1-terra` medium per the model ladder; content writing (P8 text, P13 text,
P7 picture review) stays with people.

## Approval gates

| Gate | What | Basis / note |
|---|---|---|
| G1 SRS | Rev88 text (ages, 4 ideas, narration, path) and TASK_APPROVAL | Owner only; before any code |
| G2 Modal deploy (P5) | Redeploy the story worker app on the staging workspace | Deploy uses no GPU. One verification story run uses the story LLM worker on GPU; per-run cost not recorded in the repo: unknown. Explicit OK and budget per step; Modal cap rule applies |
| G3 Modal CPU spend (P13) | Generate up to 120 clips with `synthesize-narration-clause` | CPU only (4 CPU, 12 GiB); rough basis: under one container-hour including cold starts; price: unknown. Precondition: VieNeu licence checked. Not needed if clips are recorded by a person (D14) |
| G4 App build | New release build with the bundled narration clips | P13 only |
| G5 Staging data | Run `apply_lesson_packs.py --apply` with two platform-admin accounts | Owner runs; tokens never handled by an agent |
| G6 Push | Any push | Owner's explicit yes per push (harness rule); commits are out of scope here |

## Open decisions (recommended default in brackets; status is tracked in `../DECISIONS.md`)

- D1. Teacher direction: cap input at 600 with a counter (A), or raise the story limit to 1000 and shrink
  the objectives budget to stay under the 2000 worker cap (B)? [A: no worker change, simplest]
- D2. Objectives: help text only, or also cap input to 6 x 200? [help text only]
- D3. Kinds for the 4 ideas: reuse WHAT_IT_IS / PART / USE ("sound or use") and add one new kind PLACE?
  [yes, one new kind]
- D4. Preschool video: 5 scenes with 4 facts, or 4 scenes? [5 scenes; one scene carries no new fact]
- D5. Teacher notes for 36-71 that break the 4-idea rule: warn or block? [warn]
- D6. Existing profiles aged 72-120: keep read-only for new stories, editable down into range, no
  migration (proposal in P6)? [yes]
- D7. Occupation recipes: path-only subjects with the catalog unchanged (a), or a new catalog topic (b)? [a]
- D8. Recipe level: keep `simple` (written for 6-10) for all 15 lessons and keep new recipes at 5-7 steps,
  or add a stricter preschool level? [keep `simple`; new recipes at the low end]
- D9. Pack files under `BE/resources/lesson_packs/`, or in the feature folder? [backend resources, tested]
- D10. Path-to-lesson link: by content hash (no migration), or a mapping table (migration)? [content hash]
- D11. Path screen: a third tile beside the two existing ones, plain ordered list, no lock or progress?
  [yes]
- D12. Art: reuse the 10 existing animal and vehicle recipes and author only the 5 occupations, or
  redraw all 15? [reuse; redraw only what the team finds poor]
- D13. Named author and independent reviewer for each pack and narration file? [owner assigns]
- D14. Clips: VieNeu TTS preset voice "Hải Đăng" (needs G3 and a licence check), or a recorded human
  voice? [TTS, same voice as story videos, after the licence check]
- D15. Narration mute toggle: default on and remembered on the device? [yes]
- D16. Web Teacher player: stays stage-based without narration in RV3? [yes, Parent mobile only]
- D17. Number rule as written in P4: digits and unit abbreviations always banned; number words banned
  only before a unit or time word; large-number words ("mươi", "chục", "trăm", "nghìn", "ngàn",
  "triệu", "tỷ") banned everywhere; "Một ngày nọ" allowed? [yes]
- D18. Free drawing at 36-71 months: at most 4 facts, `PLACE` optional, same content rules? [yes]

- D19. Empty teacher direction: still send objectives and activity title? [yes]
- D20. Cuts proposed by the code review, not applied: drop the web
  twin of the number rule and its warning (P4 step 5); add `previous_approved_sha256` only when a
  pack is first revised? [owner and teammates
  choose]
- D21. Turn on the plot story pipeline on staging if it is off? [yes, after one approved test story;
  cost per story unknown]
- D22. Closed on 2026-12-12: P12 is dropped.

## Differences from the RV3 notes and the older learning-path page (accepted for now)

- The test document and test-case list (note item 3) are not planned here; write them after the
  plan is approved, if the owner still wants them.
- No backend stroke-motion model in OpenAPI (note item 4). The item lists stroke fields, but it means
  motion of the subject in the story video (clarified 2026-12-12): see P15.
- The older learning-path page (12 lessons, kitchen and school topics, sound effects, 4 strokes)
  is superseded by this plan and has not been edited.

## Not verified in code

- Whether staging runs the plot story pipeline (P5).
- Lesson-library band validation line numbers (`service.py:192-215`, from the first draft).
- Clip sizes, VieNeu licence, Modal prices (P13, gates).
- Whether the story worker's fallback yields 4 kinds (P5).
- Which story path produced the two demo videos, and which prompt rules of the plot pipeline are
  also checked in code (P14).

Checked after the review: `source_guide_sha256` of a recipe guide is the SHA-256 of the recipe
file with CRLF normalised to LF (`recipe_guide.py`), so P13 must hash the same way.
