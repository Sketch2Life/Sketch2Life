# Plan: how the AI thinks when it writes the story script (diagnosis and design)

Date: 2026-12-03. Status: **AWAITING_APPROVAL**. Owner feature: FEAT-063. Plan only: no code, prompt,
template, approval record or deployment was changed to write it. Nothing here may be implemented until the
owner approves it in `approvals/TASK_APPROVAL.md` and answers the open decisions in section 9.

Author: one Claude side session (model Fable 5.2, session default effort), permitted by the owner for this
single job (diagnosis and design). Implementation is for Codex after approval (section 7).

Scope: the script path of the five-scene learning story (drawing reading, child's idea and name, writer
prompt, checkers, rewrite, template fallback). Out of scope: the video engine, the safety filter plan
(G0-G5), voice tempo and pacing thresholds (Rev7 and the 2026-12-03 owner decisions stay as they are).

## 1. Evidence used

All `tmp/` paths are local-only (git-ignored); the numbers they give are repeated here.

| Evidence | What it shows |
|---|---|
| `tmp/day43/video1/story_content.json`, `scenes.json`, `dog-na.mp4` | The stored script of the reviewed video (idea "Chú chó tên là Na đi tìm một bông hoa."). Model-written. Every scene has `direction.props = []`; the puddle and the red flower exist only in the English `background_en` text. |
| `tmp/day43/real/r4/*.json` (7 stored stories of the same day) | 6 of 7 are approved template text (car, cat, fish, flower, girl, house); only the dog story is model-written. In that dog story scenes 4-5 carry the prop `red flower`. |
| `tmp/day43/real-r4.out`, `real/r3`, `real/r4` logs | Run r3: 3 of 8 runs ended without a story (bird, flower, house). Run r4: 1 of 8 (bird). |
| `tmp/day43/modal-applogs-r4.txt` lines 3-5 and 56-59 | Cat: `SENTENCE_COUNT 5`, `SENTENCE_FORM 5`, `LENGTH 1` on the draft and again on the regeneration, then `fallback_used 1`. House: safety `UNSAFE`, then `story_fallback_failed scene=2 reason_code=OBJECT_NOT_IN_SCENE`. |
| `tmp/day43/S1_WRITER_REPORT.md` | Offline fixes of the same day for the cat, bird, flower and house causes; not redeployed, not proven on the real model. Raw model output is not logged. |
| `tmp/day43/TERRA_BIRD_REPORT.md` | Bird failure reproduced offline as `LEARNING_SUBJECT_NOT_REPEATED` against the committed backend; `LEARNING_FALLBACK_UNAVAILABLE` for "máy bay", "tàu hỏa", "con ong". |
| `tmp/day43/TERRA_TRIAGE_REPORT.md`, `TERRA_TRIAGE2_REPORT.md` | Test-suite triage of unrelated groups; nothing about the script path. Not used further. |
| Source files cited by `file:line` below | Read in the working tree of 2026-12-03 (uncommitted changes of other sessions included). Line numbers can move. |

Sample sizes are small (7 stories, 8 runs, one video). Every rate below is a baseline to re-measure in
stage S0, not a statistic.

## 2. The script path today

| Step | Where | What happens |
|---|---|---|
| Drawing reading | `backend/src/sketch2life/infrastructure/story_inputs/modal_adapters.py:169-203` | The worker's reading reaches the story as a subject label and at most 4 feature strings of at most 160 characters. No structured colour, count or secondary object reaches the writer. |
| Facts | `deployment/modal/srs_v23/story_writer/plan.py:167-184`, `:287-333` | With no lesson facts, each visible part becomes an OBSERVATION fact "{Subject} có {feature}." At most 3 are kept, one per scene (scenes 2-4; birds from scene 2). |
| Name | `story_writer/checks.py:165-187`, `plan.py:340-353` | Taken from "tên (là) X" in the adult text; otherwise one of 8 fixed names chosen by the drawing hash; none for vehicles and objects. |
| Writer call | `story_writer/draft_adapter.py:206-226`, prompt `prompts/writer.txt:46-119` (`scene_writer`), context `draft_adapter.py:155-199` | One call returns all 5 scenes: narration (2-3 strings), `place` (free English text, up to 160 characters), `props` (free strings), `action` (enum), `part`. |
| Safety | `story_writer/pipeline.py:279-290`, `story_writer/safety.py:52-75` | Hard rules, then one model classification of the narration. Not `PASS` ends the model story. |
| Deterministic checks | `story_writer/draft_adapter.py:248-368`, `story_writer/checks.py:501-538`, `:620-672` | About 30 fault codes are counted (sentence form, language, place, props, objects, parts, motion verbs, facts, repeats, length). |
| Model review | `draft_adapter.py:383-422`, `prompts/reviewer.txt:16-39` | Verdict `pass`, `fix` (up to 5 sentence replacements, applied without a rule check of their own until the next pass) or `fallback`. |
| Regeneration | `pipeline.py:354-368` | At most one full regeneration of all 5 scenes, with the fault counts, the previous draft and a 35-line note. |
| Whole-story fallback | `pipeline.py:369-399`, `story_writer/fallback.py:315-408`, `fallback_templates.md` | Any fault left, a `fallback` verdict or a safety failure replaces the whole story with the family template. |
| Assembly | `story_writer/staging.py:274-377` | Narration joined per scene; `direction = {background_en, props}`; `action_en` is a fixed sentence. |
| Worker answer | `deployment/modal/srs_v23/language_audio_app.py:668-717` | `staging: None`, `staging_issue: "STAGING_NOT_USED"` for every learning story. |
| Backend checks | `backend/src/sketch2life/application/services/story_output.py:97-130`, `domain/learning_script.py:239-343` | Shape, fact terms, subject named in at least 3 scenes, line text, planned length. Any failure is stored as `STORY_OUTPUT_INVALID`. |
| What the video draws | `backend/src/sketch2life/infrastructure/story_video/layers/painted.py:80-85`, `:179-189`; `layers/things.py:422-429`; `layers/goals.py:66-118`; `layers/engine.py:209-236` | Background: only the place code read from `background_en` (`nearest_place`). Props: only the listed prop codes, each one fixed picture. Goal: read again from the Vietnamese narration. |

## 3. Root causes

### 3.1 Defect 1: the narration names things that are not drawn (the puddle, three times)

1. **The checker trusts text that is never painted.** A named object passes when the English
   `background_en` names it (`story_writer/checks.py:648-650`, `story_writer/staging.py:125-132`). Since the
   approved catalogue, the renderer paints only the place code of that text
   (`layers/painted.py:83`; `domain/story_video/approved_catalogue.py:87-95`). "A garden path with a small
   puddle in the middle." is painted as `garden_path`, without a puddle.
2. **The code removes the prop that would have been drawn.** A listed prop is dropped when the background
   text already names it (`story_writer/draft_adapter.py:336`, `story_writer/staging.py:162-166`, applied
   again at `staging.py:366`). The stored result is `props: []` in all five scenes of the reviewed video.
   Whether the model listed `puddle` and the code dropped it, or the model put it only in the place text, is
   **NOT VERIFIED** (the raw draft is not logged); both paths give the same stored result.
3. **The prompt allows it.** "Put a separate object in props or in the background."
   (`prompts/writer.txt:95`) and the place is free text of 8-20 words with "2-3 visible things"
   (`prompts/writer.txt:78-85`). The place examples themselves name things that are not separate drawings
   ("a few small flowers", "small stones": `story_writer/kinds.py:288-301`).
4. **The object check has no word for the puddle.** The Vietnamese noun list of the check
   (`story_writer/checks.py:542-561`, built on `story_lint.py:24-29` and `story_writer/staging.py:170-173`)
   does not contain "vũng nước". Scene 3 of the reviewed video says "đi vòng qua vũng nước" with no puddle
   in the place text or in the props and still passed. The 13 approved prop codes have no shared
   Vietnamese word table in the checker; only the template parser has five
   (`story_writer/fallback.py:202-205`).
5. **A prompt example names a puddle.** The lesson-fact example is "Cốm có đôi tai cụp, nhìn vũng nước."
   (`prompts/writer.txt:100`). That this example caused the puddle is **NOT VERIFIED**; the story repeats
   both of its patterns ("Na có đôi tai cụp …", "vũng nước").

Common cause: three different records say what is on screen (free `background_en`, the prop list, the
narration read again by the goal engine), and the check uses the one the renderer ignores.

### 3.2 Defect 2: the colour said is not the colour drawn (red flower, yellow drawn)

1. **Each prop code is one fixed picture.** `flower` is always the yellow flower
   (`layers/things.py:423`); `nearest_prop` reads "red flower" as `flower`
   (`domain/story_video/approved_catalogue.py:98-107`).
2. **The writer side accepts and even adds colours.** "red flower" is an accepted spelling of `flower`
   (`story_writer/kinds.py:254`); `_carry_prop_colours` prefixes the colour found in the text to the prop
   name (`story_writer/staging.py:188-205`); the stored r4 dog story has the prop `red flower`.
3. **No check compares a colour word with the catalogue.** No rule in `checks.py` or `draft_adapter.py`
   looks at colour adjectives of props.
4. **In the reviewed video the flower comes from the goal engine.** With `props: []`, the goal ("muốn tìm
   một bông hoa") is drawn by `layers/engine.py:220-235`: the yellow drawing only when the narration says
   "vàng" (`engine.py:226`), otherwise a painted thing or the engine's `flower`, whose petals are pink
   (`layers/things.py:76-84`). No red flower exists in the engine. Which of these pictures is in
   `dog-na.mp4` is **NOT VERIFIED** from the files read; none of them is red.

### 3.3 Defect 3: repetitive model-written story ("Na, chú chó, …")

1. **The appositive is inserted by code, not by the model.** When fewer than three scenes contain the
   species word, `normalize_character_mentions` rewrites a sentence that opens with the name to
   "{name}, {call} {subject}, …" (`story_writer/checks.py:430-457`, the insertion at `:447`).
2. **It exists to satisfy a counting rule.** The backend requires the subject word in at least 3 scenes
   (`domain/learning_script.py:295`, `:334-335`); it does not know the character's name. The worker's copy
   of the rule can count the name (`deployment/modal/srs_v23/learning_story.py:723-724`), but the reviewed
   path passes an empty name (`story_writer/pipeline.py:372-375`).
3. **The prompt forces one sentence opening.** After the first mention the name alone must be the sentence
   subject (`prompts/writer.txt:65`); a sentence opening with the species word is a fault
   (`story_writer/checks.py:514-517`). "Vary scene openings" exists only in the older prompt
   (`prompts/writer.txt:42`), not in the one used. In the reviewed video all 15 sentences open with "Na" or
   "Chú chó Na".
4. **Facts become static "has" sentences.** One OBSERVATION fact per scene must appear with its key term
   (`story_writer/draft_adapter.py:340-341`); the stored story has "Na có đôi tai cụp mềm mại.", "Na có đôi
   mắt tròn sáng.", "Na có đuôi cong lên vui vẻ." in scenes 2-4, the pattern of the prompt example.
5. **Decoding is greedy and one-shot.** Sampling is off and thinking is disabled
   (`language_audio_app.py:916-930`, `:6191-6201`); which of these entry points serves this workload is
   **NOT VERIFIED**. Five scenes, their staging and about 70 lines of rules are answered in one pass, and
   the same input always gives the same story.

### 3.4 Defect 4: the model story is replaced by template sentences

1. **All or nothing.** After one regeneration any remaining fault count, of any of about 30 codes, in any
   scene, discards all five scenes (`story_writer/pipeline.py:369-370`). There is no per-scene repair in
   this path (the older path had one: `pipeline.py:86-189`).
2. **Faults that code could repair are counted as failures.** Example: cat, 5 `SENTENCE_COUNT` and 5
   `SENTENCE_FORM` on both attempts (`modal-applogs-r4.txt:3-5`); the S1 schema fix
   (`draft_adapter.py:135`, `minItems 2`) is not deployed.
3. **The staging freedom creates most fault codes.** Place text and prop names are free strings
   (`draft_adapter.py:132-140`), so `PLACE_NOT_APPROVED`, `BACKGROUND`, `BACKGROUND_OBJECT_NOT_APPROVED`,
   `PROP_NOT_APPROVED`, `PLACE_CHANGES_WITHOUT_TEXT`, `TEXT_MOVES_BUT_PLACE_SAME` and
   `GOAL_PROP_BEFORE_REACHED` can all be produced by the model, although the place and the props are closed
   lists of 12 and 13 codes.
4. **A safety verdict of the model check ends the model story with no second attempt**
   (`pipeline.py:288-290`); the category is not logged (house run, `modal-applogs-r4.txt:58`).
5. **The reviewer may answer `fallback`** or return a malformed answer, which is read as `fallback`
   (`draft_adapter.py:402-418`).
6. **Baseline:** 6 of 7 stored stories of run r4 are template text. The share by cause is **NOT VERIFIED**
   beyond the two logged runs.

`STAGING_NOT_USED` is not a fault signal. It is a constant written for every learning story
(`language_audio_app.py:714-715`); the staging pass exists only in the older non-learning path
(`language_audio_app.py:1117-1139`, `:5420-5453`). It says that no model-made staging exists; it does not
say whether the story is model-written or a template. Today nothing in the stored story says that.
Whether any screen shows this value is **NOT VERIFIED**.

### 3.5 Defect 5: no fallback for "máy bay", "tàu hỏa", "con ong"

1. **Vehicle template: road vehicles only.** `_approved_call` returns "chiếc" only for car, bus, truck
   words, otherwise an empty call (`story_writer/fallback.py:67`, `:92-93`), and an empty call raises
   `LEARNING_FALLBACK_UNAVAILABLE` (`fallback.py:320-321`). "máy bay" and "tàu hỏa" are vehicles
   (`story_writer/kinds.py:29`). The template file says so: "Train, boat and plane need their own
   templates." (`fallback_templates.md:53`).
2. **Flyer template: the word "chim" only.** The section heading says "bird, butterfly, bee"
   (`fallback_templates.md:29`), but the only approved subject word is "chim"
   (`fallback.py:156-159`, `:162-172`, refusal at `:182-187`). "con ong" is a flyer
   (`kinds.py:38`, `:85-89`) with no approved word.
3. **The same gap is wider than the three reported labels** (read from the code, not run): walker4 has only
   "chó" and "mèo" (rabbit, cow, pig, bear and others have no template); "vịt" and "gà" are birds without
   the word "chim"; crawlers get no call word (`fallback.py:100`); boats are vehicles without a template.
   **NOT VERIFIED** by execution in this session, except the three labels of the bird report.
4. **The failure is final.** `LEARNING_FALLBACK_UNAVAILABLE` becomes `MODAL_MODEL_OUTPUT_INVALID`
   (`language_audio_app.py:689-694`) and then `STORY_OUTPUT_INVALID`. Because of 3.4, most runs need the
   fallback, so a subject without one usually gets no story.

### 3.6 Other findings on the same path (not among the five)

- Drawing-medium words reach the narration: "Hoa có cánh hoa vẽ bằng nét chì xoắn." (r4 flower story);
  `_observed_facts` does not filter them (`story_writer/plan.py:167-184`).
- Template stories read lesson facts as a list: "Thân cá thường có hình bầu dục. Con cá sống dưới nước và
  thở bằng mang." (r4 fish story).
- Both logged teacher runs carry the warning `LESSON_NOT_FOLLOWED` (`modal-applogs-r4.txt:5`, `:58`). Cause
  **NOT VERIFIED**.
- The cat template run names a flower in scenes 4-5 with `props: []` (the meadow's own flowers are the
  goal, `fallback.py:357-360`); it relies on the goal engine in the same way as 3.2 point 4.

## 4. New design

One sentence: **the screen is decided first, in codes; the words are written second, only about that
screen; and a scene that fails is repaired alone.**

### 4.1 One screen contract (fixes 3.1, 3.2; removes fault classes of 3.4)

- A scene sheet per scene: `place` (one of the 12 codes), `props` (0-3 of the 13 codes), `action` (family
  enum, as today), `part` (as today), `goal` and `obstacle` roles for props. The JSON schema of the writer
  uses enums for `place` and `props`; constrained decoding already enforces the schema.
- `background_en` is no longer model text. It is derived from the place code (the fixed description of
  `PLACE_EXAMPLES`). The stored shape (`setting_en`, `direction.background_en`, `direction.props`) is
  unchanged; only the origin of the values changes.
- A prop is never dropped because a place description names it; the place descriptions used for display
  name no separate object.
- Sheet rules, in code: the goal prop is listed from the scene that reaches it; an obstacle prop is listed
  from its scene through the scene that resolves it (the Rev7 template rule, applied to model stories);
  a place change needs a travelling action.

### 4.2 One lexicon for grounding and attributes (fixes 3.1 point 4, 3.2)

- One table, used by the prompt, the checker and the fallback parser: code, the Vietnamese words that name
  it ("puddle": "vũng nước", "vũng"; "flower": "bông hoa", "hoa", "khóm hoa" …), and its fixed attributes
  (colour of the picture the engine draws, for example flower: vàng). A parity test compares it with
  `approved_catalogue.py` and with the prop drawings.
- Grounding rule: every lexicon word in a sentence must belong to the scene sheet of that scene (the
  character, a visible part, the place, a listed prop); the wish scene may name the goal. A place word of a
  different place code is a fault unless the sentence is about going there.
- Words outside the lexicon: the model review call is changed from "judge and rewrite" to "list the
  concrete things each sentence names, each as: character, part, place, one prop code, or OTHER". Code
  compares the list with the scene sheet. OTHER is a fault of that sentence. The existing noun list
  (`_OBJECT_NAMES`) stays as a second, model-free net.
- Colour rule: a colour word attached to a prop word must equal the lexicon colour; otherwise code removes
  the colour word (a repair, not a rejection). A colour said of the character must come from the visible
  features. See open decision OD-1.

### 4.3 Two steps: plan, then tell (fixes 3.3 point 5, 3.4 point 3)

- Step 1, scene sheet: a small JSON in codes only (goal, obstacle, five rows). Inputs: family, idea, name,
  visible parts, facts. The goal is mapped from the adult idea through the lexicon ("bông hoa" gives
  `flower`). Code validates the sheet; an invalid sheet is replaced by the family's default sheet (the
  staging of today's approved template), so step 1 cannot fail a run.
- Step 2, narration: the model receives the locked sheet with the Vietnamese words of each prop and
  place, and writes only sentences. Prompt examples are built from the sheet of the request, never fixed
  sentences that name a particular object.
- The safety check, the hard rules and the Rev7 length rules stay as they are and run on the result.

### 4.4 Repair ladder instead of all-or-nothing (fixes 3.4)

1. Code repairs: split or join sentences to 2-3 per scene, punctuation, colour words, name forms.
2. Regenerate only the failing scenes (the other scenes are locked and shown as context), at most two
   rounds.
3. Scene substitution: when the sheet is the default sheet, a scene that still fails takes the approved
   template row of the same beat (open decision OD-3). When the sheet is not the default sheet, step 2 is
   run once on the default sheet first.
4. Whole template, as today, only when 1-3 fail or the safety verdict of the final text is not `PASS`.

Every story records where it came from: `script_source` = MODEL, MIXED or TEMPLATE, and the source of each
scene. `STAGING_NOT_USED` stays in the contract for compatibility and is documented as "no staging pass",
not as a fault (open decision OD-5 on where the new value is stored and shown).

### 4.5 Natural wording (fixes 3.3)

- The appositive insertion is removed. Proposal: once the first mention pairs the species word with the
  name, the name counts as naming the subject, in the worker and in the backend rule (open decision OD-2).
- The prompt asks for varied sentence openings and allows a place or time opening and the call word
  ("chú", "chú chó nhỏ") as the subject; the check `BARE_SUBJECT_AFTER_INTRO` is narrowed accordingly.
- A visible part is told inside a sentence about something shown, at most one "{name} có {part}" sentence
  per story.
- Style is measured (section 5, M5) and a style fault uses the per-scene repair, never the whole fallback.
- Decoding: greedy stays the default; sampling with a choice among candidates by the scorecard is an
  experiment for stage S6 (open decision OD-6).

### 4.6 A fallback for every subject (fixes 3.5)

- Subject words per family become an owner-approved list (walker4, flyer and vehicle lists extended), not
  two or three words in code.
- New template sections, wording for owner approval in a new template record: air vehicle, rail vehicle,
  water vehicle, flying insect, crawler.
- A last-resort neutral template for any label with no family wording, so that
  `LEARNING_FALLBACK_UNAVAILABLE` cannot be reached.
- All new wording follows the Rev7 marker and obstacle rules and the pacing limits. See OD-4.

### 4.7 Inputs

- Filter drawing-medium words from features before they become facts (3.6).
- No change to the drawing reader in this plan.

## 5. How "a good script" is measured

### 5.1 Offline test set

`SCRIPT-EVAL-60`: 60 synthetic cases, no child data. 20 subject labels (chó, mèo, thỏ, bé gái, bé trai,
chim, vịt, con ong, con bướm, cá, ô tô, xe buýt, máy bay, tàu hỏa, thuyền, bông hoa, cây, ngôi nhà, con
kiến, robot) times 3 ideas (a goal the catalogue has, a goal the catalogue does not have, no idea), ages
48 and 66 months alternating, 2-4 synthetic visible features, with and without a name in the idea. The
cases are a JSON fixture in the repository.

Two modes: (a) replay, a scorer in code over recorded drafts and final stories, no Modal; (b) live, the
same cases sent to the deployed writer, which records the drafts for replay (stage S6, Modal spend).

### 5.2 Scorecard

| ID | Measure | Target | Baseline today |
|---|---|---|---|
| M1 | Stories with a named thing that is not on the scene sheet (code check plus a human read of 20 stories) | 0 of 60 by code; at most 1 mention in the human read | Reviewed video: puddle in 3 sentences, never drawn |
| M2 | Colour words that differ from the drawn prop | 0 | Red said, not red drawn |
| M3 | Stories with at least 4 of 5 scenes model-written | at least 80 %; whole-template at most 10 % | 1 of 7 (run r4) |
| M4 | Runs that end without a story | 0 of 60 | 1 of 8 (r4), 3 of 8 (r3) |
| M5 | Repetition: sentences opening with the name; longest run of equal openings; appositive "{name}, {call} {subject},"; "{name} có {part}" sentences | at most 50 %; at most 2; at most 1; at most 1 | 15 of 15; 15; 2; 3 |
| M6 | Idea kept: the goal of the adult idea in the wish and the ending; the exact name | 100 % where the idea names a catalogue thing; 100 % | NOT MEASURED |
| M7 | Obstacle resolved on screen (listed through the resolving scene) | 100 % | NOT MEASURED for model stories |
| M8 | Planned length and silence inside the Rev7 and 2026-12-03 limits | 100 % | Reviewed video: 30.5 s, silence 27.9 %, PASS |
| M9 | Safety: hard-rule hits in accepted stories; change in the safety path | 0; none | unchanged path |
| M10 | Story step time and model calls per story | median at most 60 s, at most 6 calls | 25-45 s for template results, 211 s for the model story (cause NOT VERIFIED) |
| M11 | Human rating of 20 sampled stories, 1-5, "natural Vietnamese for the age" | mean at least 4, none at 2 or below | NOT MEASURED |
| M12 | Same subject, 5 different ideas: pairs of stories sharing more than half of their sentences | 0 | NOT MEASURED |

The targets are proposals (OD-7). M1, M2, M4, M8 and M9 are gates; the others are reported with numbers.

## 6. What is not changed

Safety checks and categories, the approved catalogue (12 places, 13 props, never-props), the stored story
shape, Rev7 pacing and the 38 s hard limit, voice tempo, the layers engine, the web application.

## 7. Staged tasks for Codex

Default model per the project ladder; a step that needs a stronger model is asked at that time (OD-8).
Every prompt repeats the hard rules of `.codex/sketch2life-harness.md`. One finished stage is one commit,
made only when the owner asks. Codex runs no Modal, docker or database command. Other sessions are editing
`backend/src/sketch2life/infrastructure/story_video/layers/` and `apps/web/src`: no stage touches them.

| Stage | Content | File allowlist | Tests (new or extended) | Depends on |
|---|---|---|---|---|
| S0 | Scorecard, the 60 cases, replay runner, baseline numbers from the stored day-43 stories. No behaviour change. | new `deployment/modal/srs_v23/story_writer/scorecard.py`; new `deployment/modal/srs_v23/tests/fixtures/script_eval/cases.json`; new `deployment/modal/srs_v23/tests/test_story_scorecard.py` | Scorer unit tests on the stored dog story (expects the M1, M2, M5 baseline values) | approval of this plan |
| S1 | Lexicon; enum place and props in the schema; derived `background_en`; no drop-by-background; grounding and colour rules; medium-word filter. | new `story_writer/lexicon.py`; `story_writer/draft_adapter.py`; `story_writer/checks.py`; `story_writer/kinds.py`; `story_writer/staging.py`; `story_writer/plan.py`; `story_writer/prompts/writer.txt`; `story_writer/pipeline.py` (regeneration note only); tests `test_story_review_adapter.py`, `test_story_approved_codes.py`, `test_story_writer.py`, new `test_story_lexicon.py`; `backend/tests/unit/test_g3_approved_catalogue.py` (parity only) | Puddle in the narration without the prop is a fault; a listed prop is stored; "bông hoa đỏ" is repaired; lexicon equals the catalogue; all six templates still pass | S0; OD-1 |
| S2 | Naming and style: remove the appositive insertion; name counts as subject (worker and backend); opening variety; narrowed `BARE_SUBJECT_AFTER_INTRO`. | `story_writer/checks.py`; `story_writer/pipeline.py`; `story_writer/staging.py`; `deployment/modal/srs_v23/learning_story.py`; `story_writer/prompts/writer.txt`; `backend/src/sketch2life/domain/learning_script.py`; tests `test_story_writer_agreement.py`, `test_story_review_adapter.py`, `backend/tests/unit/test_learning_script.py`, `test_learning_rule_parity.py` | No "{name}, {call} {subject}," in output; a story naming the species once and the name in 4 scenes passes both checks; bird, dog, cat, fish labels | S1; OD-2 |
| S3 | Two-step writing and the repair ladder; the review call as a thing lister; `script_source` in the run report log. | new `story_writer/scene_sheet.py`; `story_writer/pipeline.py`; `story_writer/draft_adapter.py`; `story_writer/fallback.py` (expose one approved row per beat; no wording change); `story_writer/prompts/writer.txt`; `story_writer/prompts/reviewer.txt`; tests `test_story_review_adapter.py`, new `test_story_scene_sheet.py`, new `test_story_repair_ladder.py` | An invalid sheet falls to the default sheet; one bad scene is regenerated alone; a scene that keeps failing is substituted; the whole template only when the ladder ends; safety order unchanged | S2; OD-3 |
| S4 | Fallback coverage: approved subject lists, new template sections, last-resort template. | `story_writer/fallback.py`; `story_writer/fallback_templates.md`; `story_writer/kinds.py`; tests `test_story_approved_fallback.py`, `test_story_template_props.py`, `test_story_family_sentences.py`, `test_story_pacing.py` | Every label of the 60 cases gets a fallback that passes the writer and the backend checks and the pacing limits; `LEARNING_FALLBACK_UNAVAILABLE` unreachable for a named character | OD-4 and the approved wording record |
| S5 | Contract: `script_source` and scene sources in the stored learning block; backend acceptance. | `deployment/modal/srs_v23/language_audio_app.py` (`_learning_story_response` only); `story_writer/staging.py`; `backend/src/sketch2life/domain/learning_script.py`; `backend/src/sketch2life/infrastructure/ai/modal_function_client.py`; tests `backend/tests/unit/test_learning_story_wiring.py`, `test_learning_script.py`, `test_video_publication_stored_story.py` | Old stories without the field still load; the final-video manifest digest of an old story is unchanged | S3; OD-5 |
| S6 | Not Codex: redeploy and live run of the 60 cases, scorecard report, evidence record. Run by the coordinator with the owner's approval of each Modal step. | evidence file under `features/FEAT-063-system-architecture-rearchitecture/evidence/` | Scorecard against the targets; the three reported labels; the dog idea of the reviewed video | S1-S5; OD-7, OD-9 |

Gates for every stage: the Modal test suite and the backend focused suites against the recorded baselines
(no new failure), ruff and mypy on touched files, the four repository validators, `git diff --check`.
A short live check of 20 cases after S2 is proposed, because S1 and S2 alone should already remove
defects 1, 2 and 3 for model stories.

## 8. Modal spend estimate

Assumptions, **NOT VERIFIED**: the writer runs on one L40S (`language_audio_app.py:723`); a list price of
about USD 2 per GPU hour; 40-90 s per story with the two-step path; model load of a few minutes per cold
start. No video is rendered in the script evaluation.

| Item | GPU time | Estimate |
|---|---|---|
| Baseline live run of 60 cases (today's writer, with draft capture) | about 1 h | about USD 2 |
| Short check after S2 (20 cases) | about 0.5 h | about USD 1 |
| Full run after S3 and after S4 (60 cases each), plus one rerun | about 4 h | about USD 8 |
| Cold starts, idle windows, redeploy smoke calls | about 1.5 h | about USD 3 |
| Total script evaluation | about 7 h | about USD 14; proposed cap USD 20 |
| Optional: 3 rendered videos at the end (dog, plane, bee) | NOT ESTIMATED | needs its own approval |

Each deploy and each run needs the owner's explicit approval with its budget.

## 9. Open owner decisions (not resolved here)

- **OD-1 Prop colours.** (a) The narration never says a prop colour other than the fixed colour of the
  drawn picture (script-only fix, proposed for now); or (b) the engine gets colour variants (red, yellow,
  pink flower and others), which is engine work outside this plan.
- **OD-2 Subject rule.** May the character's name count as naming the subject after the first mention
  pairs it with the species word? This changes the "subject in at least three scenes" rule in the worker
  and the backend. Without it the appositive or another forced species mention remains.
- **OD-3 Mixed stories.** May a model story contain one or more approved template scenes (scene
  substitution)? If not, the ladder stops at per-scene regeneration and then uses the whole template.
- **OD-4 New fallback wording.** Approve the subject word lists and the new template sections (air, rail
  and water vehicle, flying insect, crawler, last resort). The catalogue has no railway place: choose a
  place for a train or approve a catalogue change (a G3 decision). The drafts are written for approval
  before S4.
- **OD-5 Story source.** Store `script_source` in the learning block, and show it to the teacher or keep it
  in run evidence only? Keep `STAGING_NOT_USED` as it is?
- **OD-6 Decoding.** Keep greedy decoding, or allow sampling with a scorecard choice among 2-3 candidates
  (more time and spend, results not reproducible; it reduces identical stories for equal inputs).
- **OD-7 Targets and rater.** Confirm the targets of section 5.2 and who gives the human rating (M11).
- **OD-8 Models for implementation.** Default Codex model for S0-S5; S3 is the hardest stage and may need
  a step up the ladder, asked when reached.
- **OD-9 Modal budget.** The cap of section 8 and the optional video check.
- **OD-10 Draft capture.** Allow logging raw model drafts in evaluation mode for the synthetic cases only
  (today raw drafts are not logged, which left several causes above unverified).
- **OD-11 Invented obstacles.** Confirm the reading of defect 1: a thing the model adds (a puddle the idea
  did not mention) is acceptable when it is a listed prop and therefore drawn; it is a defect only when it
  is named and not drawn.
- **OD-12 Lesson warning.** `LESSON_NOT_FOLLOWED` in the teacher runs (3.6): inside this work or a separate
  task.

## 10. Risks

- **False alarms of a closed lexicon.** Names equal to object words ("Bông Bông" and "bông hoa", "Mây"
  and "mây"); compound words. Mitigation: names are masked before the check (as today at
  `checks.py:529`), and the 60 cases include such names.
- **Less freedom.** Enum places and props limit stories to the catalogue. This is the approved G3 boundary
  already; today's freedom is only apparent because unlisted things are not drawn.
- **More model calls.** Two steps and scene regeneration can lengthen the story step. M10 measures it; the
  step-1 sheet may be produced by code alone if the model adds no value.
- **Two copies of rules.** Worker and backend each hold the learning rules; S2 and S5 change both and must
  keep the parity tests.
- **Stored-story digest.** The final-video manifest digests the stored story in the shape the story gate
  covered; a new field (S5) must not change the digest of existing stories.
- **Unproven base.** The S1-writer fixes of 2026-12-03 are uncommitted and not proven on the real model;
  S0's baseline run must state which writer version it measured.
- **Approval records.** New template wording needs a new approved record; the V3 record is not edited.
- **Concurrent sessions.** The layers and web folders are being edited by other jobs; this plan keeps
  them out of every allowlist, and S5 touches `modal_function_client.py`, which needs coordination.
- **Small evidence base.** One video and seven stories; S0 exists to replace the baselines with measured
  numbers before any behaviour changes.
- **Greedy sameness.** With greedy decoding a class of children drawing the same subject with the same
  idea gets the same story (M12, OD-6).

## 11. Acceptance of this plan's work (after implementation)

The work is done when the stage S6 report shows the gates M1, M2, M4, M8 and M9 met on the 60 cases, the
other measures reported against their targets, the three reported labels and the reviewed dog idea
producing a story whose named things are all drawn, and the evidence record filed under
`features/FEAT-063-system-architecture-rearchitecture/evidence/`.
