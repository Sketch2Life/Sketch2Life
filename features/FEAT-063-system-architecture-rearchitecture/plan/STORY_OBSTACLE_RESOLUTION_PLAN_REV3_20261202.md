# Plan Rev3: story obstacles must be resolved on screen (fallback templates and layers engine)

Date: 2026-12-02. Supersedes Rev2 (`plan/STORY_OBSTACLE_RESOLUTION_PLAN_REV2_20261202.md`, hash `31058857…`, never approved) and Rev1 (`plan/STORY_OBSTACLE_RESOLUTION_PLAN_20261202.md`, approval line pinned to `A1233C9A…`, superseded). Rev3 needs its own owner approval; until then no code job runs, and the working tree holds no code change for this task.

## Owning feature and records

- Owner feature: **FEAT-063** (`features/FEAT-063-system-architecture-rearchitecture/`): plan in `plan/`, approval in `approvals/TASK_APPROVAL.md`, evidence in `evidence/STORY_OBSTACLE_RESOLUTION_EVIDENCE_20261202.md` and frames under `evidence/`.
- Template record: a new approved record `artifacts/STORY_FALLBACK_TEMPLATES_V3_APPROVED_<date>.md` supersedes `STORY_FALLBACK_TEMPLATES_V2_APPROVED_20261201.md` (kept as history), created only after the owner approves the sentence table below.
- Baselines `tmp/day30/modal-final2.txt` (Modal, 13 old failures, 11 expected) and `tmp/day30/backend-r4.lst` (backend focused gate, 37 old failures) are LOCAL-ONLY (`tmp/` is git-ignored); they are copied to `evidence/` (`MODAL_BASELINE_20261202.txt`, `BACKEND_BASELINE_20261202.lst`) with the evidence record.

## Finding

In the rendered dog story the obstacle "vũng nước" is set in scene 2 and never resolved: scene 3 has no puddle and the dog only "follows the path". Causes:

1. `fallback_templates.md` walker4: `try` has Prop "–" and never mentions the puddle; the resolution lives only in sentence 3 of `obstacle` and sentence 3 of `try`.
2. `story_writer/fallback.py` `approved_rows` (about lines 244-247): with a teaching fact the first candidate is `[lines[0], lines[1], fact_line]`, which always drops sentence 3, the bridge. `no_part` (lines 196-199) addresses replacement sentences by index.
3. `layers/setting.py` `_standing` (about lines 206-210): `puddle` is a "lie" prop, height 0.13, at `_PROP_AT["right"]` = 0.82, mirrored with the facing direction, so it sits at the frame edge; `_BESIDE_AT` applies only to "stand" props.

Known failures of the same kind in other families (found by reading the templates):

- **walker2**: obstacle declares `fallen_leaves`, but `try` ("thử đi qua bãi cỏ") and `retry` do not, and no sentence resolves the leaves. Fixed in the table below (try declares `fallen_leaves`, resolving sentence "{name} bước qua đám lá rụng.").
- **flyer**: `cloud` is declared in `obstacle` and `retry` but not in `try` (the cloud disappears for one scene); the retry sentence says "bay vòng qua mây" but the cross action draws a straight pass.
- **swimmer**: retry says "bơi vòng bên mép rong" with a go_to action (no go-around path exists).
- **vehicle**: try no-part sentence "Lối vòng vẫn còn hẹp." talks about a detour the engine does not draw.
- **static**: obstacle prop `raindrops` is resolved by weather, not motion (see rule C exception).

## Marker syntax (template cell)

Sentences in the Narration cell carry a marker: `[keep]…[/keep]` (bridge/cause: never dropped), `[resolve]…[/resolve]` (the sentence that resolves the obstacle; also never dropped), `[part]…[/part]` (the sentence that names the part shown as the learning label; has a no-part replacement), unmarked = optional (gives way to a fact line). The no-part replacement is addressed by this marker (replaces the `[part]` sentence of that beat), not by index; `no_part` in `fallback.py` is removed. Markers never reach the child: every marker is stripped from every sentence before formatting, word counting (`_APPROVED_SENTENCE_WORDS = 12`, `_APPROVED_MAX_WORDS = 23`) and the duplicate check. The parser fails with a clear error on an unbalanced or unknown marker. The table gains an **Obstacle** column listing which of the beat's props are obstacles.

## Items

### A. Try beat overcomes the obstacle; narration matches the picture

- `try` (walker4): Action `cross` (never `go_to`: the goal prop is placed first and the subject heads to it, so `go_to` would walk the dog into the puddle). Prop declares `puddle`. The resolving sentence is `[resolve]` "{name} bước qua vũng nước." marked must. ("bước qua" is in `ENGINE_TRAVEL_VERBS`.)
- Narration says only what the engine draws (side view, straight `cross`; no go-around, no depth layering in this plan): "vòng" sentences become "qua" sentences (flyer, swimmer, vehicle no-part line).
- Scene 2: "dừng bên vũng nước" becomes "dừng trước vũng nước".

### B. Fact merge never drops a bridge; facts do not move

- Candidates are built from `keep`/`resolve` sentences first, then `part`, then optional ones, then the fact line, within 3 sentences per scene (`STORY_KEYS`), `_APPROVED_SENTENCE_WORDS = 12`, `_APPROVED_MAX_WORDS = 23`.
- Facts do NOT move to another scene. Facts are assigned per scene (`plan.assigned[number - 1]`), and the fact coverage checks (`checks.py:264`, `:323`, `:498`, `:752`) and the learning part label ("tai", "mũi", "chân") are tied to that scene's assigned fact and to the scene's spoken sentence (label and timing stay with the scene that owns the fact). Moving a fact would break those checks and the label timing. Test: with a fact present, the label and the sentence that names it are in the scene that owns the fact, in every family.
- When `keep` + `resolve` sentences plus the fact line exceed the limits, the run fails with the existing `LEARNING_FALLBACK_TOO_LONG` (clear reason code, nothing dropped, nothing rendered silently). A template test proves that for every family and every approved fact form, the mandatory sentences plus the longest fact line fit in 3 sentences and 23 words; a template that cannot fit fails that test.
- Where the 35 s total is enforced: backend `backend/src/sketch2life/domain/learning_script.py` (`scene_seconds_for`, line 77, sum ≤ 35 by construction; `check_learning_script`, about line 249) and the worker copy `deployment/modal/srs_v23/learning_story.py` (`scene_seconds_for` line 764, `assemble` about line 799). Test: the whole video of each family with mandatory sentences and a fact stays within 30-35 s.

### C. Automated check for every fallback template, also after a fact is inserted

- The template's **Obstacle** column marks which props are obstacles; setting props are not obstacles (flyer: `perch_branch` is the perch, only `cloud` is an obstacle).
- Rule (all families with a travel action): each obstacle prop is declared in the Prop column of every beat from the obstacle beat through the beat that carries the `[resolve]` sentence (so it does not vanish in between), and the `[resolve]` sentence names that prop by a fixed code-to-word map (`puddle` → "vũng nước", `fallen_leaves` → "lá rụng", `dry_branch` → "cành khô", `seaweed` → "rong", `cloud` → "mây"), and the resolving beat's action is in `TRAVEL_ACTIONS` and is a verb the engine draws (not in `NOT_SHOWN`).
- Static exception (stated explicitly): the static family has only `stay`/`bob` (no `TRAVEL_ACTIONS` member). Its obstacle (`raindrops`) is resolved by a weather change: the obstacle prop is declared in `obstacle` and `try`, is absent from the resolving beat (`retry`), the `[resolve]` sentence names the weather change ("Gió đẩy mây ra xa {subject}."), and the prop that replaces it (`cloud`) is declared there. No travel action is required for static.
- Naming the prop in narration alone does not pass; the Prop column declaration is required. A violation raises a clear error at template-test time and at runtime (no silent render). Tests in `deployment/modal/srs_v23/tests/test_story_writer.py` and `test_story_template_props.py`, over all six families and over fact-inserted rows.
- Marker tests: for every family, with and without a fact line and with and without the part, `approved_rows` output (all `STORY_KEYS` fields) contains no "[" or "]" and no marker word, and word counts are measured on the clean text.

### D. Engine: an obstacle "lie" prop lies ahead on the path; the dog crosses it

- `setting.py` `_standing`: a "lie" prop acting as obstacle (`puddle`, `fallen_leaves`, `dry_branch`) is placed ahead of the character along its facing direction (right when facing right, left when facing left), not mirrored to the frame edge. In a `stay` scene it lies in front of the feet.
- Minimum size: width at least the character's body length (from the cutout bounding box); puddle height about 0.13 of frame height or more.
- `cross` scene: the character walks in its facing direction (right to left when facing left); the prop lies ahead on that path, stays visible in every frame, and the path passes the prop's x-range (the dog walks over it; the dog is drawn over the prop).
- Tests (`backend/tests/unit/test_layer_prop_codes.py`): both facing directions for the `stay` scene AND for the `cross` scene: prop ahead of the feet, width ≥ body length, visible in every frame, path crosses the prop range.

### E. Narration lines without matching motion, and the repeated appositive

- "Cánh hoa rung nhẹ": the goal flower sways in the success scene (small rotation or shear animation); engine test.
- The happy line uses **`wag`** (in `FAMILY_ACTIONS["walker4"]`; "nhảy" is in `NOT_SHOWN`): the success action becomes `wag` and the sentence "{name} vẫy đuôi vì đã tìm được hoa." uses a verb from `IN_PLACE_VERBS["wag"]`; engine test that the dog wags in that scene.
- Appositive "{name}, {call} {subject} nhỏ, …" appears twice today (scene 2, and the try no-part replacement). The one that goes is the try no-part replacement: "{name}, {call} {subject} nhỏ, đi bộ thật cẩn thận." becomes "{name} đi bộ thật cẩn thận." The subject word stays in at least 3 scenes: wish intro ("Chú chó Na"), scene 2 appositive, scene 5 "bên {call} {subject} nhỏ" (marked keep so a fact line cannot cut it). Re-check: the `approved_rows` walker4 rule (about line 239) that scenes 2 and 4 keep the subject word applies to scene 2 (kept by the marker) and not to scene 4 (the template has no subject word there); `LEARNING_SUBJECT_NOT_REPEATED` (at least 3 scenes, `fallback.py` about lines 258-262) is covered by a test per family.

## Sentence table, all six families

Word counts use name = 1 word, `{intro}` = 3 words, `{call} {subject}` = 2 words; sentence cap 12, scene cap 23. "Old → new" shows only changed sentences. Markers: K keep, R resolve, P part, – optional.

### walker4 (dog, cat; Prop / Obstacle columns)

| Beat | Sentences (marker, words) | Action | Prop | Obstacle | Part | Scene words |
|---|---|---|---|---|---|---|
| wish | – "{intro} muốn tìm một bông hoa." (8); – "Nắng sớm trải khắp khu vườn nhỏ." (7) | enter | – | – | – | 15 |
| obstacle | K "{name}, {call} {subject} nhỏ, dừng trước vũng nước." (8) *(old: "dừng bên")*; K "Lối đi của {name} ngập nước." (6); – "Bờ cỏ bên kia vẫn còn khô ráo." (7) | stay | puddle | puddle | – | 21 (with fact: 8+6+fact 6 = 20) |
| try | P "{name} đặt chân thật nhẹ." (5); R "{name} bước qua vũng nước." (5) *(new)*; K "Lối này dẫn tới bãi cỏ." (6); old sentence 1 "{name} đi theo lối mòn bên vườn." removed | cross | puddle *(new)* | – | chân | 16; with fact: R+K+fact = 5+6+6 = 17 |
| try, no part | P is replaced by "{name} đi bộ thật cẩn thận." (6) *(old: "{name}, {call} {subject} nhỏ, đi bộ thật cẩn thận.")* | cross | puddle | – | – | 17 |
| retry | K "{name} đi tới bãi cỏ xanh mát." (6); – "Hoa vàng nở trên bãi cỏ rộng." (7); – "Bông hoa đợi {name} ở ngay phía trước." (8) | go_to | flower | – | – | 21 |
| success | K "{name} đã đến bên bông hoa vàng." (7); K "Cánh hoa rung nhẹ bên {call} {subject} nhỏ." (8); – "{name} vẫy đuôi vì đã tìm được hoa." (8) *(old: "{name} vui lắm vì đã tìm được hoa." (7))* | wag *(old: stay)* | flower | – | – | 23; with fact: 7+8+fact 6 = 21 |

### walker2 (person)

| Beat | Sentences | Action | Prop | Obstacle | Part | Scene words |
|---|---|---|---|---|---|---|
| wish | – "{intro} muốn ngắm khóm hoa." (7); – "Hoa nở ở cuối vườn." (5) | enter | – | – | – | 12 |
| obstacle | K "{Subject} dừng trước đám lá rụng." (6); K "Lá phủ kín lối quen." (5) | stay | fallen_leaves | fallen_leaves | – | 11 |
| try | R "{name} bước qua đám lá rụng." (6) *(new; old "{name} thử đi qua bãi cỏ." removed)*; P "{name} đặt chân thật nhẹ." (5) | cross | fallen_leaves *(new; old "–")* | – | chân | 11 |
| try, no part | P replaced by "Cỏ xanh mềm dưới lối đi." (6) (unchanged text) | cross | fallen_leaves | – | – | 12 |
| retry | – "{Subject} thử đi tiếp theo lối thoáng." (7); – "Khóm hoa hiện ra." (4) | go_to | flower | – | – | 11 |
| success | K "{name} đã đến bên khóm hoa." (6); P "{name} giơ tay vẫy chào." (5) | wave | flower | – | tay | 11 |
| success, no arms | P replaced by "{name} đứng yên ngắm hoa." (5), action `stay` | stay | flower | – | – | 11 |

### flyer (bird, butterfly, bee)

| Beat | Sentences | Action | Prop | Obstacle | Part | Scene words |
|---|---|---|---|---|---|---|
| wish | – "{intro} muốn ngắm cầu vồng." (7); – "Gió nhẹ lay cành cây." (5) | land_on | perch_branch | – | – | 12 |
| obstacle | K "{Subject} đậu lại trên cành." (5); K "Mây xám che kín trời." (5) | stay | perch_branch, cloud | cloud | – | 10 |
| try | P "{name} dang rộng đôi cánh." (5); – "{name} thử bay lên cao." (5) | rise | cloud *(new; old "–")* | – | cánh | 10 |
| try, no part | P replaced by "Gió trên cao vẫn lạnh." (5) (unchanged text) | rise | cloud | – | – | 10 |
| retry | R "{Subject} thử bay qua mây." (5) *(old: "bay vòng qua mây")*; – "Nắng chiếu qua một khe mây." (6) | cross | cloud | – | – | 11 |
| success | K "{name} đã thấy cầu vồng rực rỡ." (7); – "Rồi {name} đáp xuống cành cây." (6) | land_on | perch_branch, rainbow | – | – | 13 |

### swimmer (fish)

| Beat | Sentences | Action | Prop | Obstacle | Part | Scene words |
|---|---|---|---|---|---|---|
| wish | – "{intro} muốn tìm viên sỏi trắng." (7); – "Nắng soi xuống đáy hồ." (5) | enter | – | – | – | 12 |
| obstacle | K "{Subject} dừng trước đám rong." (5); K "Rong che khuất đáy hồ phía trước." (7) | stay | seaweed | seaweed | – | 12 |
| try | K "{name} thử lặn xuống thấp." (5); – "Đám rong vẫn che tầm nhìn." (6) | descend | seaweed | – | – | 11 |
| retry | R "{Subject} thử bơi qua mép rong." (6) *(old: "bơi vòng bên mép rong")*; – "Viên sỏi trắng hiện ra sau đám rong." (8) | go_to | white_pebble, seaweed | – | – | 14 |
| success | K "{name} đã tìm được viên sỏi trắng." (7); – "Mặt hồ lấp lánh khi {name} bơi về." (8) | leave | white_pebble | – | – | 15 |

Note: the retry action is `go_to` toward the goal pebble; Item D/E tests must show the fish passes the seaweed on the way, otherwise the sentence is changed again (reported to the owner).

### vehicle (road vehicles)

| Beat | Sentences | Action | Prop | Obstacle | Part | Scene words |
|---|---|---|---|---|---|---|
| wish | – "{intro} lên đường tới chợ." (7); – "Chợ ở bên kia đồi." (5) | enter | – | – | – | 12 |
| obstacle | K "{Subject} dừng trước cành cây khô." (6); K "Cành khô chắn giữa lối đi." (6) | stay | dry_branch | dry_branch | – | 12 |
| try | R "{name} thử lăn bánh qua cành khô." (7); P "Bánh xe lăn chậm từng vòng." (6) | cross | dry_branch | – | bánh xe | 13 |
| try, no part | P replaced by "Lối đi vẫn còn hẹp." (5) *(old: "Lối vòng vẫn còn hẹp.")* | cross | dry_branch | – | – | 12 |
| retry | – "{Subject} thử đi tiếp qua đồi." (6); – "Những sạp hàng dần hiện ra." (6) | cross | market_stall | – | – | 12 |
| success | K "{name} đã tới chợ an toàn." (6); – "Rồi {name} đỗ dưới bóng mát." (6) | stay | market_stall | – | – | 12 |

### static (flower, tree, house)

| Beat | Sentences | Action (plant / object) | Prop | Obstacle | Part | Scene words |
|---|---|---|---|---|---|---|
| wish | – "{intro} đứng giữa khu vườn nhỏ." (8); – "Mây xám trôi ngang trời." (5) | stay / stay | cloud | – | – | 13 |
| obstacle | K "Mưa rơi quanh {subject}." (4); K "Cả khu vườn lạnh và ướt." (6) | bob / stay | raindrops | raindrops | – | 10 |
| try | K "{name} đứng vững dưới mưa." (5); – "Những giọt nước vẫn rơi." (5) | bob / stay | raindrops | – | – | 10 |
| retry | R "Gió đẩy mây ra xa {subject}." (6); – "Một vệt sáng dần hé ra." (6) | stay / stay | cloud (raindrops absent) | – | – | 12 |
| success | K "Nắng ấm chiếu lên {name}." (5); – "Cầu vồng sáng lên trên vườn." (6) | stay / stay | rainbow | – | – | 11 |

Every sentence above is within the 12-word cap and every scene within 23 words for one-word names; a longer name is covered by the template test (it fails clearly, never trims a `keep`/`resolve` sentence).

## Acceptance

- New unit tests for A, B, C in `deployment/modal/srs_v23/tests`, for D and the sway/wag part of E in `backend/tests/unit/test_layer_prop_codes.py` (and `test_layer_*` as needed); names describe behaviour.
- Modal suite and backend focused gate stay within the baselines copied into `evidence/`; no new failure.
- Re-render the exact case "dog Na finds a flower" (walker4, ear and nose facts). Evidence frames in `evidence/`: scene 2 puddle ahead of the feet and at least body-length wide; scene 3 puddle visible and the dog crosses it with the subtitle "{name} bước qua vũng nước."; success scene shows the flower swaying and the dog wagging.
- `python tools/validate_repository_security.py` passes before any commit. Push only to `feature/backend-srs-api-and-fe-integration`, and only when the owner asks.

## Boundaries

- Owner approval for every template sentence (V3 record), a Modal credit report and go for each render, push only when the owner asks.
- Implementation by Codex terra (default ladder), after Rev3 is approved.
