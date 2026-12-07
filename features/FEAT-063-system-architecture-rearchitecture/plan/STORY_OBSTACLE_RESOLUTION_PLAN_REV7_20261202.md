# Plan Rev7: story obstacles must be resolved on screen (fallback templates and layers engine), with run-adaptive pacing and the 35 s band target

Date: 2026-12-02. Supersedes Rev6 (`…_REV6_20261202.md`, uploaded copy hash `3A5EC96B…`, never approved), Rev5 (`…_REV5_20261202.md`, hash `915BD5A0…`, never approved), Rev4 (`…_REV4_20261202.md`, approved with hash `C4297A75…`; its approval line stays as history and does NOT cover Rev7), Rev3 (`B475E26B…`, never approved), Rev2 (`31058857…`, never approved) and Rev1 (approval line pinned to `A1233C9A…`, superseded). Rev7 needs its own owner approval. Rev4 work already done in the working tree (templates, parser, slot rules, engine, wag fix) stays as the base; only the items marked below are added, and no pacing or cap code is written before Rev7 is approved. The template text in the working tree is not recorded as approved until the V3 record exists.

## What Rev7 changes in Rev6

1. **Fourth variant pair removed.** "{name} đặt từng bước chân thật nhẹ." was added in Rev5 only for the dropped "speech ≥ 19.5 s" rule. The Rev6 measurements show "leg part, Na, no facts" passes with the three remaining long variants (30.00 s, silence 32.0 %). Item G has three pairs.
2. **Check 1 carries a measured margin.** The estimate is a letter-rate average; the real voice can run longer. Check 1 and G's shorten direction target the band target minus a margin taken from the parity test (item F).
3. **Check 2 no longer hard-fails at 35 s.** The SRS allows 30–90 s (BR-24, FR-AI-04; storyboard step 5: about 6 s per scene, the planner may adjust). The 35 s total and the 7 s scene come from the FEAT-098 band design (`BANDS` in `domain/learning_script.py`), not from the SRS. Above the band target check 2 logs and alerts and the video renders; it fails only above an owner-set tolerance (proposed 38 s) and never above the SRS maximum of 90 s.
4. **Check 1 runs on every script revision** that can be confirmed (each AI rewrite before adult confirmation), not only when the story is first completed.
5. **Item B no longer claims the total holds by construction**: the nominal script lengths are not the planned video length; the total is handled in item F.
6. **Item B: the fact line ≤ 12 words is tested, not assumed**: the Rev4 implementation note (LESSON fact wrappers can exceed 12 words) is now part of the plan.

## What Rev6 added to Rev4 (kept)

1. **F, the 35 s cap** (a bug found while measuring pacing): the script passes `check_learning_script` at 30 s while the video pipeline re-plans every scene from the real voice length and can reach 35.5 s; nothing after that step checks the band maximum. Rev6 estimates the planned total at script assembly, before video admission (so the parent is not charged for a predictable failure), repairs or fails there, and keeps a post-voice check as the last safety net. It also applies to model-written stories (LENGTH fault and regeneration).
2. **G, run-adaptive pacing, two-way**: short and long approved variants for three optional sentences (Rev7: the fourth pair removed), lengthened to reduce silence and, when the estimate exceeds 35 s, optional sentences dropped in a fixed order.
3. **Measured numbers** for the 16 walker4 cases with short text (planned scene lengths and totals), for the other five families and for the replay of stored scripts.
4. **Owner decisions on the pacing thresholds** (30 s minimum and the 35 s band target, as changed by Rev7 item 3; silence at most 35 %, speech minimum dropped, longest gap at most 1200 ms, gaps over 900 ms at most 3), recorded as owner decisions, not SRS.
5. The walker4 table carries the two chat-approved shortenings; item E notes the wag fix; "Lối này tới bãi cỏ." is an open owner wording choice.

## Owning feature and records

- Owner feature: **FEAT-063** (`features/FEAT-063-system-architecture-rearchitecture/`): plan in `plan/`, approval in `approvals/TASK_APPROVAL.md`, evidence in `evidence/STORY_OBSTACLE_RESOLUTION_EVIDENCE_20261202.md` and frames under `evidence/`.
- Template record: a new approved record `artifacts/STORY_FALLBACK_TEMPLATES_V3_APPROVED_<date>.md` supersedes `STORY_FALLBACK_TEMPLATES_V2_APPROVED_20261201.md` (kept as history), created only after the owner approves the sentence table below.
- Baselines `tmp/day30/modal-final2.txt` (Modal, 13 old failures, 11 expected) and `tmp/day30/backend-r4.lst` (backend focused gate, 37 old failures) are LOCAL-ONLY (`tmp/` is git-ignored); copied to `evidence/` (`MODAL_BASELINE_20261202.txt`, `BACKEND_BASELINE_20261202.lst`) with the evidence record.

## Finding

In the rendered dog story the obstacle "vũng nước" is set in scene 2 and never resolved: scene 3 has no puddle and the dog only "follows the path". Causes:

1. `fallback_templates.md` walker4: `try` has Prop "–" and never mentions the puddle; the resolution lives only in sentence 3 of `obstacle` and sentence 3 of `try`.
2. `story_writer/fallback.py` `approved_rows` (about lines 244-247): with a fact the first candidate is `[lines[0], lines[1], fact_line]`, which always drops sentence 3, the bridge. `no_part` (lines 196-199) addresses replacement sentences by index.
3. `layers/setting.py` `_standing` (about lines 195-210): `puddle` is a "lie" prop, height 0.13, at `_PROP_AT["right"]` = 0.82, mirrored with the facing direction, so it sits at the frame edge; `_BESIDE_AT` applies only to "stand" props; in a `go_to` scene the goal prop takes the right side first, so an obstacle prop (swimmer seaweed) asks for right, finds it taken and falls to `free[0]` = left, behind the subject.

Known failures of the same kind in other families:

- **walker2**: obstacle declares `fallen_leaves`, but `try` and `retry` do not, and no sentence resolves the leaves.
- **flyer**: `cloud` is declared in `obstacle` and `retry` but not in `try`; "bay vòng qua mây" over a straight `cross`.
- **swimmer**: "bơi vòng bên mép rong" with `go_to`, and the engine places the seaweed behind the fish, so the fish cannot pass it today.
- **vehicle**: no-part sentence "Lối vòng vẫn còn hẹp." talks about a detour the engine does not draw.
- **static**: the obstacle `raindrops` is resolved by weather; the retry sentence "Gió đẩy mây ra xa {subject}." has no matching motion today.

## Marker syntax and slot rules (template cell)

Sentences in the Narration cell carry a marker: `[keep]…[/keep]` (bridge/cause/opening: never dropped), `[resolve]…[/resolve]` (the sentence that resolves the obstacle: never dropped), `[part]…[/part]` (the sentence that names the part shown as the learning label; has a no-part replacement), unmarked = optional. The no-part replacement is addressed by the marker (replaces the `[part]` sentence of that beat), not by index; `no_part` in `fallback.py` is removed. The table gains an **Obstacle** column. Markers never reach the child: every marker is stripped from every sentence before formatting, word counting (`_APPROVED_SENTENCE_WORDS = 12`, `_APPROVED_MAX_WORDS = 23`) and the duplicate check; the parser fails with a clear error on an unbalanced or unknown marker.

Slot rules (a scene holds at most 3 sentences, `STORY_KEYS`):

1. Every beat has 1 or 2 mandatory sentences (`keep` or `resolve`), never 0 and never 3. The wish beat's first sentence "{intro} muốn …" is `keep` in all six families (the first mention of the character and of the goal; it cannot be cut by a fact).
2. With a fact line, sentences give way in this order: optional sentences (last first), then the `[part]` sentence (or its no-part replacement); `keep`/`resolve` sentences never. The fact line takes the freed slot.
3. When the `[part]` sentence is dropped, `row["part"]` is cleared, so no part label ("chân", "tai", "cánh", "bánh xe") is shown without its sentence. When the `[part]` sentence stays, `row["part"]` equals the template part. (The fact's own part label comes from the assigned fact, unchanged.)

## Items

### A. Try beat overcomes the obstacle; narration matches the picture

- `try` (walker4): Action `cross` (never `go_to`: the goal prop is placed first and the subject heads to it). Prop declares `puddle`. The resolving sentence is `[resolve]` "{name} bước qua vũng nước.". ("bước qua" is in `ENGINE_TRAVEL_VERBS`.)
- Narration says only what the engine draws (side view, straight `cross`; no go-around, no depth layering): "vòng" sentences become "qua" sentences.
- Scene 2: "dừng bên vũng nước" becomes "dừng trước vũng nước".

### B. Fact merge never drops a mandatory sentence; facts do not move; two-word names

- Candidates follow the slot rules above. Facts do NOT move to another scene: facts are assigned per scene (`plan.assigned[number - 1]`), and the fact coverage checks (`checks.py:264`, `:323`, `:498`, `:752`) and the learning label timing are tied to that scene. Test: with a fact present the label and the sentence that names it are in the scene that owns the fact, in every family.
- Name length: `_adult_name` allows up to 2 words (e.g. "Bông Bông"), and the first-mention `{intro}` can reach 5 words (a label of up to 3 words plus the name). The template test proves, for every scene of every family, with a **two-word name** and a **5-word intro**: (a) each sentence ≤ 12 words; (b) the scene without a fact ≤ 23 words; (c) the mandatory sentences ≤ 11 words, so mandatory + the longest fact line the code can build (≤ 12 words: `_approved_fact_line` shortens the feature so that feature + name + 5 ≤ 12 only for OBSERVATION facts; for LESSON facts of the form "X có …" the wrapped forms such as "Nắng soi rõ {feature} của {name}." can exceed 12 words, so the test exercises every branch of `_approved_fact_line` with the longest feature `_plot_fact_words` allows and a two-word name, and any branch that can exceed 12 words is shortened in that branch (shorter wrapper or the plain fact text)) ≤ 23 words and ≤ 3 sentences. So `LEARNING_FALLBACK_TOO_LONG` is unreachable at runtime for any approved template; if it is still raised (a label longer than 3 words), the run fails with that reason code, nothing dropped or trimmed. A child with a two-word name always gets a video.
- The planned total: the script's nominal scene lengths (`domain/learning_script.py` `scene_seconds_for` line 77, `check_learning_script` about line 249; worker copy `learning_story.py` lines 764 and 799) are not the planned video length, which the pipeline re-plans from the voice. The total is therefore handled in item F (estimate with margin before admission, alert after the voice plan). Test: the whole video of each family with mandatory sentences and a fact, with a two-word name, plans from 30 s to the band target minus the margin (item F).
- Test for slot rule 3: for every family, with and without a fact, with and without the part: `row["part"]` is `None` exactly when the `[part]` sentence is absent from the narration.

### C. Automated check for every fallback template, also after a fact is inserted

- The **Obstacle** column marks which props are obstacles; setting props are not obstacles (flyer: `perch_branch` is the perch, only `cloud` is an obstacle).
- Rule (families with a travel action): each obstacle prop is declared in the Prop column of every beat from the obstacle beat through the beat with the `[resolve]` sentence (so it does not vanish in between); the `[resolve]` sentence names that prop by a fixed code-to-word map (`puddle` → "vũng nước", `fallen_leaves` → "lá rụng", `dry_branch` → "cành khô", `seaweed` → "rong", `cloud` → "mây"); the resolving beat's action is in `TRAVEL_ACTIONS` and is a verb the engine draws (not in `NOT_SHOWN`).
- Static exception: the static family has only `stay`/`bob`. Its obstacle (`raindrops`) is resolved by a weather change: declared in `obstacle` and `try`, absent from the resolving beat (`retry`), the `[resolve]` sentence names the weather change ("Gió đẩy mây ra xa {subject}.") and the replacing prop (`cloud`) is declared there. No travel action is required for static.
- Naming the prop in narration alone does not pass; the Prop column declaration is required. A violation raises a clear error at template-test time and at runtime (no silent render). Tests in `deployment/modal/srs_v23/tests/test_story_writer.py` and `test_story_template_props.py`, over all six families and over fact-inserted rows.
- Also tested (template invariants): slot rule 1 (1-2 mandatory per beat; wish intro is `keep`); the subject word in at least 3 scenes **through mandatory sentences only** (so `LEARNING_SUBJECT_NOT_REPEATED` cannot be reached by a fact line); every approved fact form.
- Marker tests: for every family, with and without a fact, with and without the part, `approved_rows` output (all `STORY_KEYS` fields) contains no "[" or "]" and no marker word, and word counts are measured on the clean text.

### D. Engine: an obstacle prop lies ahead on the path; the subject passes it

- `setting.py` `_standing`: a "lie" prop acting as obstacle (`puddle`, `fallen_leaves`, `dry_branch`) is placed ahead of the character along its facing direction (right when facing right, left when facing left), not mirrored to the frame edge. In a `stay` scene it lies in front of the feet. Minimum width: the character's body length (cutout bounding box); puddle height about 0.13 of frame height or more.
- `cross` scene: the character walks in its facing direction; the prop lies ahead on that path, stays visible in every frame, and the path passes the prop's x-range (drawn under the dog).
- `go_to` scene with an obstacle prop (swimmer `seaweed`, decided now): the obstacle prop is placed between the subject's start and the goal prop (not behind the subject), and the subject passes it on the way to the goal. The goal prop keeps its side; the obstacle takes the middle of the path. Test: both facing directions, the obstacle's x lies strictly between the start and the goal, visible in every frame, and the subject's path crosses its x-range.
- Tests (`backend/tests/unit/test_layer_prop_codes.py`): both facing directions for the `stay`, `cross` and `go_to` scenes.

### E. Narration lines without matching motion, and the repeated appositive

- "Cánh hoa rung nhẹ": the goal flower sways in the success scene (small rotation or shear); engine test.
- Static retry "Gió đẩy mây ra xa {subject}.": the `cloud` prop drifts away from the subject across the scene (monotonic, at least its own width over the scene); engine test. The sentence stays.
- The happy line uses **`wag`** (in `FAMILY_ACTIONS["walker4"]`; "nhảy" is in `NOT_SHOWN`): the success action becomes `wag` and the sentence "{name} vẫy đuôi mừng rỡ." uses a verb from `IN_PLACE_VERBS["wag"]`; engine test that the dog wags (Rev5: the engine's wag was faded out at the start and end of the scene by the scene envelope; it now uses the motion limit instead, with a test at 10 %, 50 %, 90 % and 99 % of the scene, so the long variant "… không ngớt." matches the picture). It is an optional sentence: with a fact in scene 5 it is cut while the dog still wags. Decision: acceptable, because the defect to avoid is narration without a matching picture, not a picture the narration does not mention; the fact line ("{name} vẫy chiếc đuôi." for a tail fact) is itself consistent with the wag.
- Appositive "{name}, {call} {subject} nhỏ, …" appears twice today (scene 2, and the try no-part replacement). The one that goes is the try no-part replacement: becomes "{name} đi bộ thật cẩn thận." The subject word stays in at least 3 scenes through mandatory sentences: wish intro, scene 2 `keep`, scene 5 `keep` "bên {call} {subject} nhỏ". The `approved_rows` walker4 rule (about line 239: scenes 2 and 4 keep the subject word when the template has it) applies to scene 2 (kept by the marker) and not to scene 4 (no subject word in the template).

### F. The 35 s band target: estimate at script assembly (before video admission), check again after the voice plan

- Origin of the limit: the SRS window is 30–90 s (BR-24, FR-AI-04) with about 6 s per scene that the planner may adjust; 35 s (5 scenes x 7 s for ages 36-71 months) is the FEAT-098 band design (`BANDS` in `domain/learning_script.py`), called the **band target** below. It is not an SRS requirement.
- Where it is missed today: the band target is enforced on the script's nominal scene lengths only (`domain/learning_script.py` `scene_seconds_for` line 77, `check_learning_script` about line 249; worker copy `learning_story.py` lines 764 and 799). The video pipeline re-plans every scene from the measured voice (`application/video_pipeline`, planner and `orchestrator.py`) and has no band maximum check (its window is 30-90 s: `age_profile.py:13-14`, `story_timeline.py:352`). Measured: a two-word name, two facts and the long text planned 146, 191, 157, 176 and 183 frames at 24 fps (6.1, 8.0, 6.5, 7.3, 7.6 s, 35.5 s) while the script said 5, 7, 6, 6, 6 s (30 s).
- **Shared estimate (new function):** `planned_scene_seconds(narrations)` and `planned_total_seconds(narrations)` give the planned scene lengths and total with the pipeline's own voice formula (letters and digits divided by 15.74 per second plus the pipeline's lead and margin, floor 30 s). One implementation in the backend domain, a copy in the worker with a parity test that compares both with a real pipeline plan on the 16 cases, the other five families and the stored scripts (tolerance stated in the test).
- **Margin (Rev7):** the parity test records the worst case where the real planned total exceeds the estimate (`ESTIMATE_MARGIN_SECONDS`, the measured maximum rounded up to 0.1 s). Check 1 and item G's shorten direction use `band target − ESTIMATE_MARGIN_SECONDS` as their limit, so a story that passes check 1 does not reach check 2 because of estimate error. The measured value is written into this plan's evidence record before the code is merged; if it is above 1.0 s the owner is asked before the margin is used, because it can drop more optional sentences.
- **Check 1, before video admission (new):** `check_learning_script` (backend, run when the story is completed and again on every script revision that can be confirmed, i.e. each AI rewrite before adult confirmation; always before any video request and quota use) and the worker's assembly call the estimate. A planned total above the band target minus the margin (35 s for 36-71 months, read from the age profile, not hard-coded) is a failure with a fixed code (`LEARNING_PLAN_OVER_BAND_LIMIT`). For a fallback story the assembler repairs first (item G, drop direction); for a model-written story the failure is a LENGTH fault of the writer pipeline: the regeneration note names the scenes to shorten, and when all attempts fail the approved template fallback is used, which item G keeps within the limit. A story therefore never reaches video admission over the limit, and the parent is never charged quota for a failure that was predictable.
- **Check 2, last safety net after the voice plan (Rev7: alert, not fail):** after the voice plan the pipeline compares the planned total with the band target. Above the target it writes a structured log line and an operational alert (`VIDEO_PLAN_OVER_BAND_TARGET`, scene numbers and planned lengths only, no child content) and the video still renders: the SRS allows up to 90 s and failing would cost the parent a quota unit and give no video. It fails with `VIDEO_PLAN_OVER_BAND_LIMIT` only above the hard tolerance `BAND_HARD_MAX_SECONDS` (proposed 38 s for 36-71 months, owner to confirm; read from the age profile) and in no case above the SRS maximum of 90 s. Tests: a 35.5 s plan renders and emits the alert; a plan above the hard tolerance fails with `VIDEO_PLAN_OVER_BAND_LIMIT`; a 34 s plan passes without alert; both limits come from the age profile.
- **Per-scene length is not a hard limit (measured):** with the short text and a two-word name the planner already makes scenes of 7.3 to 8.0 s (the 23-word scene is read in about 7.4 s), and in every other family the scene that carries a fact is planned at 7.9 to 8.8 s while the total stays 30.0 s (the 30 s floor shortens the others). A hard 7 s limit per scene would block those runs, and the SRS sets no per-scene maximum (about 6 s per scene as a target the planner may adjust). Decision proposed to the owner: the hard limit is the planned total (30-35 s); a scene above 7 s is reported in the run log with the scene number and length (no child content), not refused. If the owner wants a per-scene maximum, it must be set with the word cap in mind (for example 9 s).
- **Model-written stories, replay of stored scripts:** only 3 of the 15 stored scripts in `tmp/day30/story-check-*.json` have the 5-scene format and can be replayed (the others are the older opening, middle and ending format with 10 s scenes); of these 3 none plans over 35 s (34.04, 30.00 and 31.58 s) and one has a scene of 7.17 s. This is not a sample of the current band: no model-written story of the current band (5 scenes, 7 s, 23-word cap) has been stored, because every recent run fell back to the template. Therefore check 1 and the LENGTH repair above apply to model-written stories from the start, and the first real model runs (needs the owner's Modal credit) report how many drafts hit the limit.
- Same check over the five other families: planned totals with a one- and a two-word name, with and without a fact, are 30.00 s in all 20 measured cases (none over 35 s); a fact scene reaches 7.75 to 8.79 s. The implementation test repeats this for every approved fact form, and a family that exceeds the total is listed under "needs owner decision" with numbers and the smallest shortening proposed.

### G. Run-adaptive pacing, two-way: lengthen to reduce silence, drop optional sentences to fit the band target minus the margin (walker4)

- Variants (three pairs; each pair is owner-approved text; "short" is the Rev4 text):

| Sentence | Short (Rev4) | Long (for owner approval) |
|---|---|---|
| wish, optional sentence | "Nắng sớm trải khắp khu vườn nhỏ." | "Nắng sớm dịu dàng trải khắp khu vườn nhỏ." |
| try, no-part replacement | "{name} đi bộ thật cẩn thận." | "{name} đi bộ chậm rãi và thật cẩn thận." |
| success, wag line | "{name} vẫy đuôi mừng rỡ." | "{name} vẫy đuôi mừng rỡ không ngớt." (valid because the wag runs for the whole scene, see E) |

- Open owner wording choice: "Lối này tới bãi cỏ." (a `keep` sentence of the try beat, shortened from "Lối này dẫn tới bãi cỏ." to fit 11 mandatory words). The table below keeps the short form; the owner may keep it or choose another wording that stays within the budget.
- Direction 1, lengthen (silence): assemble with all short variants and run the shared estimate. While the estimated silence share is above the threshold (table below), switch ONE more sentence to its long variant in the fixed order scene 1, scene 3, scene 5 (scene 3: the no-part replacement only; the `[part]` sentence has no long variant (Rev7), so with the part shown scene 3 is skipped); skip a sentence already given way to a fact line; never switch if the estimated planned total would exceed the band target minus the margin.
- Direction 2, shorten (cap): if the estimate with the current text (short variants included) is above the band target minus the margin, drop optional (unmarked) sentences in a fixed order: from scene 5 back to scene 1, in each scene the last optional sentence first, re-estimating after each drop, until the total is at most the band target minus the margin. A `keep`, `resolve` or fact sentence is never dropped; a template test proves that with every optional sentence dropped, two-word name, five-word intro and the longest fact line in every scene, the planned total is at most the band target minus the margin for every family. The drop is recorded in the run's fallback log by scene numbers only.
- The choice is deterministic (same input, same text). Tests: the same 16 cases plus every family with a two-word name and every approved fact form: every case ends within 30 s and the band target minus the margin WITHOUT check 1 failing or check 2 alerting, meets the confirmed thresholds, and the chosen variants and drops are asserted; a case that cannot meet a threshold is listed for the owner, not hidden.

### Measured with the short (Rev4) text, walker4, 16 cases (planned by the real pipeline)

Planned scene seconds, total, speech seconds (letters and digits at 15.74 per second), silence share, longest gap and gaps over 900 ms. The "long3" rows use the three owner-wording long variants; "long4" rows (with the leg-part variant removed in Rev7) are kept as measurement history only.

| Case | Text | Planned scenes (s) | Total (s) | Speech (s) | Silence | Longest gap (ms) | Gaps > 900 |
|---|---|---|---:|---:|---:|---:|---:|
| no part, Na, no facts | short | 4.92 6.83 5.50 6.54 6.21 | 30.00 | 18.04 | 35.2 % | 876 | 0 |
| no part, Na, no facts | long3 | 5.58 6.62 5.75 6.33 6.62 | 30.92 | 19.63 | 32.0 % | 1052 | 1 |
| no part, Na, facts | short | 4.92 6.58 6.00 6.42 6.08 | 30.00 | 18.49 | 33.7 % | 876 | 0 |
| no part, Na, facts | long3 | 5.58 6.46 5.54 6.33 6.62 | 30.54 | 19.50 | 31.6 % | 1052 | 1 |
| no part, Bông Bông, no facts | short | 5.42 7.62 5.88 7.33 6.83 | 33.08 | 21.47 | 30.9 % | 995 | 2 |
| no part, Bông Bông, no facts | long3 | 6.08 7.62 6.75 7.33 7.62 | 35.42 | 23.06 | 30.9 % | 1052 | 4 |
| no part, Bông Bông, facts | short | 5.42 7.96 6.54 7.33 6.83 | 34.08 | 22.30 | 30.5 % | 995 | 3 |
| no part, Bông Bông, facts | long3 | 6.08 7.96 6.54 7.33 7.62 | 35.54 | 23.32 | 30.5 % | 1052 | 4 |
| leg part, Na, no facts | short | 4.92 6.83 5.46 6.54 6.25 | 30.00 | 17.98 | 35.4 % | 876 | 0 |
| leg part, Na, no facts | long3 | 5.58 6.62 4.83 6.33 6.62 | 30.00 | 19.00 | 32.0 % | 1052 | 1 |
| leg part, Na, no facts | long4 | 5.58 6.62 5.46 6.33 6.62 | 30.62 | 19.50 | 31.7 % | 1052 | 1 |
| leg part, Na, facts | short | 4.92 6.58 6.00 6.42 6.08 | 30.00 | 18.49 | 33.7 % | 876 | 0 |
| leg part, Na, facts | long4 | 5.58 6.46 5.54 6.33 6.62 | 30.54 | 19.50 | 31.6 % | 1052 | 1 |
| leg part, Bông Bông, no facts | short | 5.42 7.62 5.75 7.33 6.83 | 32.96 | 21.41 | 30.8 % | 995 | 2 |
| leg part, Bông Bông, no facts | long4 | 6.08 7.62 6.46 7.33 7.62 | 35.12 | 22.93 | 30.7 % | 1052 | 3 |
| leg part, Bông Bông, facts | short | 5.42 7.96 6.54 7.33 6.83 | 34.08 | 22.30 | 30.5 % | 995 | 3 |
| leg part, Bông Bông, facts | long4 | 6.08 7.96 6.54 7.33 7.62 | 35.54 | 23.32 | 30.5 % | 1052 | 4 |

Reading: with the short text every planned total is at most 34.08 s, so check 1 would not block any of the 16 cases; the short text for "Na" fails only the silence share (35.2 % and 35.4 % against 35 %); the long text lifts "Na" below 35 % but pushes "Bông Bông" to 35.1-35.5 s, which direction 2 repairs by dropping optional sentences. Rev7: "leg part, Na, no facts" passes with long3 (30.00 s, silence 32.0 %), so the leg-part long variant is not needed. With the short text "Bông Bông, facts" plans 34.08 s, 0.92 s under the target: the margin rule decides whether direction 2 drops an optional sentence there. Scenes above 7 s occur in every two-word-name case even with the short text (7.33-7.96 s).

### Pacing thresholds (owner decisions of the 2026-12-02 review, not SRS)

These numbers are not in the SRS, in `DECISIONS.md` or in an earlier approval record; they come from the owner's render feedback and the coordinator's rounds, and are recorded here as OWNER DECISIONS, to be confirmed by the approval of this plan:

| Threshold | Decision | Origin |
|---|---|---|
| Planned total | 30 s minimum; 35 s band target (alert above); hard tolerance proposed 38 s (fail above) | 30 s: SRS window floor (`MIN_VIDEO_SECONDS`). 35 s: FEAT-098 design target (5 x 7 s), not SRS. 38 s: owner decision proposed in Rev7. SRS maximum 90 s is never exceeded |
| Silence share | at most 35 % | owner feedback on the "Com" render (about 36 % silence, target lower); round 4 relaxation |
| Speech minimum 19.5 s | **dropped** | it was 65 % of the 30 s floor; it coincides with the silence rule only at 30 s and conflicts with it above that |
| Longest gap | at most 1200 ms | coordinator's round 3 instruction after the same feedback |
| Gaps over 900 ms | at most **3** (was 2) | the measured short-text case "Bông Bông with two facts" has 3 |
| Voice rate | 15.74 letters and digits per second | measured on the owner's render (340 in 21.6 s) |
| Estimate margin | `ESTIMATE_MARGIN_SECONDS` = worst measured (real − estimate), rounded up to 0.1 s | parity test of item F; owner asked if above 1.0 s |

The guard test `test_approved_dog_fallback_voice_and_backend_contract` is updated to these rules (speech minimum removed, gaps over 900 ms at most 3, silence at most 35 %, planned total from 30 s to the band target minus the margin, longest gap at most 1200 ms) and its measurements are shared with item G's tests.

## Sentence table, all six families

Counts: name = 2 words (worst case), `{intro}` = 5 words (worst case), `{call} {subject}` = 2 words. Sentence cap 12; scene cap 23; "mand" = mandatory words (must be ≤ 11); "w/o fact" = scene total. Markers: K keep, R resolve, P part, – optional. *Changed vs the approved V2/Rev3 text is in italics.*

### walker4 (dog, cat)

| Beat | Sentences (marker, words) | Action | Prop | Obstacle | Part | mand / w/o fact |
|---|---|---|---|---|---|---|
| wish | K "{intro} muốn tìm một bông hoa." (10); – "Nắng sớm trải khắp khu vườn nhỏ." (7) | enter | – | – | – | 10 / 17 |
| obstacle | K "{name}, {call} {subject} nhỏ, dừng *trước* vũng nước." (9); – *"Lối đi của {name} ngập nước." (6) (was needed, now optional)*; – *"Bờ cỏ bên kia vẫn khô ráo." (7) (chat-approved shortening of "… vẫn còn khô ráo.", 8 words)* | stay | puddle | puddle | – | 9 / 23 |
| try | P "{name} đặt chân thật nhẹ." (6); R *"{name} bước qua vũng nước." (6)*; K *"Lối này tới bãi cỏ." (5)* (was "dẫn tới", 6; old sentence "đi theo lối mòn bên vườn" removed) | cross | *puddle* | – | chân | 11 / 17 |
| try, no part | P replaced by *"{name} đi bộ thật cẩn thận." (6)* | cross | puddle | – | – | 11 / 17 |
| retry | K "{name} đi tới bãi cỏ xanh mát." (7); – "Hoa vàng nở trên bãi cỏ rộng." (7); – *"Bông hoa đợi {name} ở phía trước." (8) (chat-approved shortening of "… ở ngay phía trước.", 9 words)* | go_to | flower | – | – | 7 / 23 |
| success | K "Cánh hoa rung nhẹ bên {call} {subject} nhỏ." (8); – *"{name} đã đến bên bông hoa." (7)*; – *"{name} vẫy đuôi mừng rỡ." (5)* | *wag* | flower | – | – | 8 / 20 |

Rev7 note: the wish optional sentence, the try no-part replacement and the success wag line have a short and a long variant (item G); the `[part]` sentence has none. The cells above show the short (Rev4) text. Counts for the long variants with a two-word name: wish 10 + 9 = 19 words, try no-part 11 + 9 = 20, success 8 + 7 + 8 = 23; all within the caps.

Order of success sentences when all three show: "{name} đã đến bên bông hoa." first, then "Cánh hoa rung nhẹ …", then the wag line (the order in the cell is the spoken order; markers do not reorder).

### walker2 (person)

| Beat | Sentences | Action | Prop | Obstacle | Part | mand / w/o fact |
|---|---|---|---|---|---|---|
| wish | K "{intro} muốn ngắm khóm hoa." (9); – "Hoa nở ở cuối vườn." (5) | enter | – | – | – | 9 / 14 |
| obstacle | K "{Subject} dừng trước đám lá rụng." (6); K "Lá phủ kín lối quen." (5) | stay | fallen_leaves | fallen_leaves | – | 11 / 11 |
| try | R *"{name} bước qua đám lá rụng." (7)*; P "{name} đặt chân thật nhẹ." (6) (old sentence "thử đi qua bãi cỏ" removed) | cross | *fallen_leaves* | – | chân | 7 / 13 |
| try, no part | P replaced by "Cỏ xanh mềm dưới lối đi." (6) | cross | fallen_leaves | – | – | 7 / 13 |
| retry | K "{Subject} thử đi tiếp theo lối thoáng." (7); – "Khóm hoa hiện ra." (4) | go_to | flower | – | – | 7 / 11 |
| success | K "{name} đã đến bên khóm hoa." (7); P "{name} giơ tay vẫy chào." (5) | wave | flower | – | tay | 7 / 12 |
| success, no arms | P replaced by "{name} đứng yên ngắm hoa." (5), action `stay` | stay | flower | – | – | 7 / 12 |

### flyer (bird, butterfly, bee)

| Beat | Sentences | Action | Prop | Obstacle | Part | mand / w/o fact |
|---|---|---|---|---|---|---|
| wish | K "{intro} muốn ngắm cầu vồng." (9); – "Gió nhẹ lay cành cây." (5) | land_on | perch_branch | – | – | 9 / 14 |
| obstacle | K "{Subject} đậu lại trên cành." (5); K "Mây xám che kín trời." (5) | stay | perch_branch, cloud | cloud | – | 10 / 10 |
| try | P "{name} dang rộng đôi cánh." (6); K "{name} thử bay lên cao." (6) | rise | *cloud* | – | cánh | 6 / 12 |
| try, no part | P replaced by "Gió trên cao vẫn lạnh." (5) | rise | cloud | – | – | 6 / 11 |
| retry | R *"{Subject} thử bay qua mây." (5)* (was "bay vòng qua mây"); – "Nắng chiếu qua một khe mây." (6) | cross | cloud | – | – | 5 / 11 |
| success | K "{name} đã thấy cầu vồng rực rỡ." (7); – "Rồi {name} đáp xuống cành cây." (6) | land_on | perch_branch, rainbow | – | – | 7 / 13 |

### swimmer (fish)

| Beat | Sentences | Action | Prop | Obstacle | Part | mand / w/o fact |
|---|---|---|---|---|---|---|
| wish | K "{intro} muốn tìm viên sỏi trắng." (10); – "Nắng soi xuống đáy hồ." (5) | enter | – | – | – | 10 / 15 |
| obstacle | K "{Subject} dừng trước đám rong." (5); – *"Rong che khuất đáy hồ phía trước." (7) (now optional)* | stay | seaweed | seaweed | – | 5 / 12 |
| try | K "{name} thử lặn xuống thấp." (6); – "Đám rong vẫn che tầm nhìn." (6) | descend | seaweed | – | – | 6 / 12 |
| retry | R *"{Subject} thử bơi qua mép rong." (6)* (was "bơi vòng bên mép rong"); – "Viên sỏi trắng hiện ra sau đám rong." (8) | go_to | white_pebble, seaweed | – | – | 6 / 14 |
| success | K "{name} đã tìm được viên sỏi trắng." (8); – "Mặt hồ lấp lánh khi {name} bơi về." (8) | leave | white_pebble | – | – | 8 / 16 |

The swimmer retry now relies on item D (`go_to` with an obstacle between the subject and the goal); no sentence is deferred.

### vehicle (road vehicles)

| Beat | Sentences | Action | Prop | Obstacle | Part | mand / w/o fact |
|---|---|---|---|---|---|---|
| wish | K "{intro} lên đường tới chợ." (9); – "Chợ ở bên kia đồi." (5) | enter | – | – | – | 9 / 14 |
| obstacle | K "{Subject} dừng trước cành cây khô." (6); – *"Cành khô chắn giữa lối đi." (6) (now optional)* | stay | dry_branch | dry_branch | – | 6 / 12 |
| try | R "{name} thử lăn bánh qua cành khô." (8); P "Bánh xe lăn chậm từng vòng." (6) | cross | dry_branch | – | bánh xe | 8 / 14 |
| try, no part | P replaced by *"Lối đi vẫn còn hẹp." (5)* (was "Lối vòng vẫn còn hẹp.") | cross | dry_branch | – | – | 8 / 13 |
| retry | K "{Subject} thử đi tiếp qua đồi." (6); – "Những sạp hàng dần hiện ra." (6) | cross | market_stall | – | – | 6 / 12 |
| success | K "{name} đã tới chợ an toàn." (7); – "Rồi {name} đỗ dưới bóng mát." (6) | stay | market_stall | – | – | 7 / 13 |

### static (flower, tree, house)

| Beat | Sentences | Action (plant / object) | Prop | Obstacle | Part | mand / w/o fact |
|---|---|---|---|---|---|---|
| wish | K "{intro} đứng giữa khu vườn nhỏ." (10); – "Mây xám trôi ngang trời." (5) | stay / stay | cloud | – | – | 10 / 15 |
| obstacle | K "Mưa rơi quanh {subject}." (4); K "Cả khu vườn lạnh và ướt." (6) | bob / stay | raindrops | raindrops | – | 10 / 10 |
| try | K "{name} đứng vững dưới mưa." (6); – "Những giọt nước vẫn rơi." (5) | bob / stay | raindrops | – | – | 6 / 11 |
| retry | R "Gió đẩy mây ra xa {subject}." (6); – "Một vệt sáng dần hé ra." (6) | stay / stay | cloud (raindrops absent) | – | – | 6 / 12 |
| success | K "Nắng ấm chiếu lên {name}." (6); – "Cầu vồng sáng lên trên vườn." (6) | stay / stay | rainbow | – | – | 6 / 12 |

Every mandatory set is ≤ 11 words and every scene without a fact ≤ 23 words in the worst case (two-word name, five-word intro). The subject word appears in mandatory sentences of at least 3 scenes in every family (wish intro, the obstacle scene, and: walker4 scene 5, walker2 scene 4, flyer scene 4, swimmer scene 4, vehicle scene 4, static scene 4).

## Acceptance

- Rev7: tests for item F (estimate at script assembly before admission and on every confirmable revision, the measured margin, `LEARNING_PLAN_OVER_BAND_LIMIT`; post-voice alert `VIDEO_PLAN_OVER_BAND_TARGET` with the video still rendered, and `VIDEO_PLAN_OVER_BAND_LIMIT` only above the hard tolerance; limits from the age profile, model-written LENGTH fault, all six families with a two-word name and every approved fact form) and for item G (16 cases, three variant pairs, both directions, chosen variants and drops, parity test of the shared estimate between backend and worker); the wag-throughout test (tail pose at 10 %, 50 %, 90 % and 99 % of the scene, already in the working tree).
- New unit tests for A, B, C in `deployment/modal/srs_v23/tests`, for D and the sway, drift and wag parts of E in `backend/tests/unit/test_layer_prop_codes.py` (and `test_layer_*` as needed); names describe behaviour.
- Modal suite and backend focused gate stay within the baselines copied into `evidence/`; no new failure.
- Re-render the exact case "dog Na finds a flower" (walker4, ear and nose facts), after the owner's Modal credit report and go. Evidence frames in `evidence/`: scene 2 puddle ahead of the feet and at least body-length wide; scene 3 puddle visible, the dog crosses it, subtitle "{name} bước qua vũng nước." (with a nose fact in scene 3 the `[part]` sentence is dropped and no "chân" label shows); scene 5 flower swaying and dog wagging.
- `python tools/validate_repository_security.py` passes before any commit. Push only to `feature/backend-srs-api-and-fe-integration`, and only when the owner asks.

## Boundaries

- Owner approval for every template sentence (V3 record), a Modal credit report and go for each render, push only when the owner asks.
- Implementation by Codex terra (default ladder), after Rev7 is approved.
