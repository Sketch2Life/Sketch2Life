# Plan Rev4: story obstacles must be resolved on screen (fallback templates and layers engine)

Date: 2026-12-02. Supersedes Rev3 (`…_REV3_20261202.md`, hash `B475E26B…`, never approved), Rev2 (`31058857…`, never approved) and Rev1 (approval line pinned to `A1233C9A…`, superseded). Rev4 needs its own owner approval; until then no code job runs and the working tree holds no code change for this task.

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
- Name length: `_adult_name` allows up to 2 words (e.g. "Bông Bông"), and the first-mention `{intro}` can reach 5 words (a label of up to 3 words plus the name). The template test proves, for every scene of every family, with a **two-word name** and a **5-word intro**: (a) each sentence ≤ 12 words; (b) the scene without a fact ≤ 23 words; (c) the mandatory sentences ≤ 11 words, so mandatory + the longest fact line the code can build (≤ 12 words by construction: `_approved_fact_line` shortens the feature so that feature + name + 5 ≤ 12) ≤ 23 words and ≤ 3 sentences. So `LEARNING_FALLBACK_TOO_LONG` is unreachable at runtime for any approved template; if it is still raised (a label longer than 3 words), the run fails with that reason code, nothing dropped or trimmed. A child with a two-word name always gets a video.
- Where the 35 s total is enforced: backend `domain/learning_script.py` (`scene_seconds_for` line 77, sum ≤ 35 by construction; `check_learning_script` about line 249) and the worker copy `learning_story.py` (`scene_seconds_for` line 764, `assemble` about line 799). Test: the whole video of each family with mandatory sentences and a fact, with a two-word name, stays within 30-35 s.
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
- The happy line uses **`wag`** (in `FAMILY_ACTIONS["walker4"]`; "nhảy" is in `NOT_SHOWN`): the success action becomes `wag` and the sentence "{name} vẫy đuôi mừng rỡ." uses a verb from `IN_PLACE_VERBS["wag"]`; engine test that the dog wags. It is an optional sentence: with a fact in scene 5 it is cut while the dog still wags. Decision: acceptable, because the defect to avoid is narration without a matching picture, not a picture the narration does not mention; the fact line ("{name} vẫy chiếc đuôi." for a tail fact) is itself consistent with the wag.
- Appositive "{name}, {call} {subject} nhỏ, …" appears twice today (scene 2, and the try no-part replacement). The one that goes is the try no-part replacement: becomes "{name} đi bộ thật cẩn thận." The subject word stays in at least 3 scenes through mandatory sentences: wish intro, scene 2 `keep`, scene 5 `keep` "bên {call} {subject} nhỏ". The `approved_rows` walker4 rule (about line 239: scenes 2 and 4 keep the subject word when the template has it) applies to scene 2 (kept by the marker) and not to scene 4 (no subject word in the template).

## Sentence table, all six families

Counts: name = 2 words (worst case), `{intro}` = 5 words (worst case), `{call} {subject}` = 2 words. Sentence cap 12; scene cap 23; "mand" = mandatory words (must be ≤ 11); "w/o fact" = scene total. Markers: K keep, R resolve, P part, – optional. *Changed vs the approved V2/Rev3 text is in italics.*

### walker4 (dog, cat)

| Beat | Sentences (marker, words) | Action | Prop | Obstacle | Part | mand / w/o fact |
|---|---|---|---|---|---|---|
| wish | K "{intro} muốn tìm một bông hoa." (10); – "Nắng sớm trải khắp khu vườn nhỏ." (7) | enter | – | – | – | 10 / 17 |
| obstacle | K "{name}, {call} {subject} nhỏ, dừng *trước* vũng nước." (9); – *"Lối đi của {name} ngập nước." (6) (was needed, now optional)*; – "Bờ cỏ bên kia vẫn còn khô ráo." (7) | stay | puddle | puddle | – | 9 / 22 |
| try | P "{name} đặt chân thật nhẹ." (6); R *"{name} bước qua vũng nước." (6)*; K *"Lối này tới bãi cỏ." (5)* (was "dẫn tới", 6; old sentence "đi theo lối mòn bên vườn" removed) | cross | *puddle* | – | chân | 11 / 17 |
| try, no part | P replaced by *"{name} đi bộ thật cẩn thận." (6)* | cross | puddle | – | – | 11 / 17 |
| retry | K "{name} đi tới bãi cỏ xanh mát." (7); – "Hoa vàng nở trên bãi cỏ rộng." (7); – "Bông hoa đợi {name} ở ngay phía trước." (8) | go_to | flower | – | – | 7 / 22 |
| success | K "Cánh hoa rung nhẹ bên {call} {subject} nhỏ." (8); – *"{name} đã đến bên bông hoa." (7)*; – *"{name} vẫy đuôi mừng rỡ." (5)* | *wag* | flower | – | – | 8 / 20 |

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

- New unit tests for A, B, C in `deployment/modal/srs_v23/tests`, for D and the sway, drift and wag parts of E in `backend/tests/unit/test_layer_prop_codes.py` (and `test_layer_*` as needed); names describe behaviour.
- Modal suite and backend focused gate stay within the baselines copied into `evidence/`; no new failure.
- Re-render the exact case "dog Na finds a flower" (walker4, ear and nose facts), after the owner's Modal credit report and go. Evidence frames in `evidence/`: scene 2 puddle ahead of the feet and at least body-length wide; scene 3 puddle visible, the dog crosses it, subtitle "{name} bước qua vũng nước." (with a nose fact in scene 3 the `[part]` sentence is dropped and no "chân" label shows); scene 5 flower swaying and dog wagging.
- `python tools/validate_repository_security.py` passes before any commit. Push only to `feature/backend-srs-api-and-fe-integration`, and only when the owner asks.

## Boundaries

- Owner approval for every template sentence (V3 record), a Modal credit report and go for each render, push only when the owner asks.
- Implementation by Codex terra (default ladder), after Rev4 is approved.
