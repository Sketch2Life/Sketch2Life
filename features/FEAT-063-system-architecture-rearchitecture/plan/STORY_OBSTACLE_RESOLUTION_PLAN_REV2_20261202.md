# Plan Rev2: story obstacles must be resolved on screen (walker4 fallback and layers engine)

Date: 2026-12-02. Supersedes `plan/STORY_OBSTACLE_RESOLUTION_PLAN_20261202.md` (Rev1, kept as history; its approval line in `approvals/TASK_APPROVAL.md` is pinned to the Rev1 hash and does not cover Rev2). Rev2 needs its own owner approval. Nothing is implemented; the two Codex runs started under Rev1 were stopped and their partial edits reverted (diff kept outside Git at `tmp/day37/aborted-terra-S-D.patch`).

## Owning feature and records

- Owner feature: **FEAT-063** (`features/FEAT-063-system-architecture-rearchitecture/`). It already holds the story writer records (`artifacts/STORY_FALLBACK_TEMPLATES_V2_APPROVED_20261201.md`, `artifacts/SAFETY_FILTER_PLAN_SIGNED_20261201.md`) and the layers engine decisions. Plan: `plan/` (this file). Approval: `approvals/TASK_APPROVAL.md`. Evidence: `evidence/STORY_OBSTACLE_RESOLUTION_EVIDENCE_20261202.md` and frames under `evidence/`.
- Template record: any template change needs a new approved record that supersedes the V2 copy: `artifacts/STORY_FALLBACK_TEMPLATES_V3_APPROVED_<date>.md`, created only after the owner approves the sentence list below. V2 stays as history.
- Baselines: `tmp/day30/modal-final2.txt` (Modal suite, 13 old failures, 11 expected now) and `tmp/day30/backend-r4.lst` (backend focused gate, 37 old failures) are LOCAL-ONLY (`tmp/` is git-ignored). They are copied into `evidence/` (`MODAL_BASELINE_20261202.txt`, `BACKEND_BASELINE_20261202.lst`) with the evidence record, so others can check the gate.

## Finding (unchanged)

In the rendered dog story the obstacle "vũng nước" is set in scene 2 and never resolved: scene 3 has no puddle and the dog only "follows the path". Causes:

1. `fallback_templates.md` walker4: `try` has Prop "–" and never mentions the puddle. The resolution lives only in sentence 3 of `obstacle` ("Bờ cỏ bên kia vẫn còn khô ráo") and sentence 3 of `try` ("Lối này dẫn tới bãi cỏ").
2. `story_writer/fallback.py` `approved_rows` (about lines 247-250): with a teaching fact the first candidate is `[lines[0], lines[1], fact_line]`, which always drops sentence 3, the bridge.
3. `layers/setting.py` `_standing` (about lines 206-210): `puddle` is a "lie" prop, height 0.13, at `_PROP_AT["right"]` = 0.82, mirrored with the facing direction, so it sits at the frame edge; `_BESIDE_AT` applies only to "stand" props.

## Items (revised)

### A. Template: the try beat overcomes the puddle with `cross`, narration matches the picture

- walker4 `try`: Action `cross` (never `go_to`: in `_standing` the goal prop is placed first and the subject heads to it, so `go_to` would walk the dog into the puddle; the puddle is an obstacle prop and never the stage goal). Prop column declares `puddle`.
- Narration matches what the engine draws. Decision: the engine draws a side view where `cross` walks straight across the frame; there is no "go around" path. So the sentence says what is drawn: **"{name} bước qua vũng nước."** ("bước qua" is in `ENGINE_TRAVEL_VERBS`, `kinds.py:149`). "đi vòng qua" is not used. (Depth layering to show a pass behind or in front is not built; it is a possible later item.)
- Scene 2 (`obstacle`): "dừng bên vũng nước" becomes "dừng trước vũng nước", because D puts the puddle right in front of the feet.
- The other families (walker2, flyer, swimmer, vehicle, static) are reviewed with the same rule: the obstacle prop is declared in the Prop column of the beat that resolves it, a resolving sentence names that prop, and the action verb is one the engine draws (not in `NOT_SHOWN`, `kinds.py:151`). Every changed sentence is listed for the owner (table below, filled per family during the review).

### B. Fact merge never drops the bridge sentence

- The template marks each sentence as `must` (bridge/resolve, cause and effect) or `optional` (decoration such as "Nắng sớm trải khắp khu vườn nhỏ.", "Hoa vàng nở trên bãi cỏ rộng."). Parsed in `fallback.py`.
- `approved_rows` builds candidates from the `must` sentences first, then adds optional ones, then `fact_line`, within `_APPROVED_MAX_WORDS = 23` (`fallback.py:55`) and the 35 s total.
- Markers never reach the child: every marker (`[keep]`, `[/keep]`, `[resolve]`, `[/resolve]`, or the final syntax chosen) is removed from every sentence before formatting, word counting (`_APPROVED_SENTENCE_WORDS`, `_APPROVED_MAX_WORDS`) and the duplicate check. The template parser fails with a clear error on an unbalanced or unknown marker. Tests: for every family, with and without a fact line and with and without the part, `approved_rows` output (all `STORY_KEYS` fields) contains no "[" or "]" and no marker word, and word counts are measured on the clean text.
- When the `must` sentences plus the fact line do not fit in a scene (rule): (1) the fact line moves to the nearest other scene of the same story that has room; (2) if no scene has room, the fact is omitted for the story and the run records a fixed reason code (`FACT_NO_ROOM`) in its logs, no child content; (3) a template whose `must` sentences alone exceed 23 words fails its template test with a clear error. Dropping a `must` sentence is never an option.

### C. Automated check for every fallback template, also after a fact is inserted

- Every prop declared in the Prop column of the `obstacle` beat must also be declared in the Prop column of the beat that resolves it (`try`, or `retry` when `try` has none).
- The resolving beat must contain a sentence that names that prop (a fixed code-to-word map: `puddle` → "vũng nước", `fallen_leaves` → "lá rụng", `dry_branch` → "cành khô", and so on for the approved codes) and an action from `TRAVEL_ACTIONS` that the engine draws.
- Violation raises a clear error at template test time and at runtime (no silent render). Tests in `deployment/modal/srs_v23/tests/test_story_writer.py` and `test_story_template_props.py`, run over all six families and over fact-inserted rows.
- Naming the prop in narration alone does not pass; the Prop column declaration is required.

### D. Engine: an obstacle "lie" prop blocks the path and the dog crosses it

- `setting.py` `_standing`: a "lie" prop acting as obstacle (`puddle`, `fallen_leaves`, `dry_branch`) in a `stay` scene is placed in front of the character's feet along its facing direction (not mirrored to the frame edge).
- Concrete minimum size: **the prop's width is at least the character's body length** (measured from the character cutout bounding box), height keeps the engine style (puddle about 0.13 of frame height or more). Test asserts width ≥ body length and that the prop overlaps the foot position in both facing directions.
- `cross` scene with that prop: the prop stays visible for the whole scene and the character's path passes the prop's x-range (the dog walks over it; the dog is drawn over the puddle). Test asserts visibility in every frame and that the path crosses the prop range. Tests in `backend/tests/unit/test_layer_prop_codes.py`.
- No "go around" path and no depth layering in this plan.

### E. Two narration lines without matching motion in the same video

- "Cánh hoa rung nhẹ": the goal flower really sways in the success scene (small rotation or shear animation); engine item with a test.
- "Na vui lắm ...": the success beat uses **`wag`** (in `FAMILY_ACTIONS["walker4"]`, `kinds.py:77`), not a hop ("nhảy" is in `NOT_SHOWN`). The sentence uses a wag verb from `IN_PLACE_VERBS["wag"]` ("vẫy đuôi"). The engine part (the dog wags in that scene) is verified by a test.
- Reduce the repeated "Na, chú chó nhỏ, ..." (twice today): the appositive stays in at most one scene beyond the first mention while the subject word still appears in at least 3 scenes (`LEARNING_SUBJECT_NOT_REPEATED` stays satisfied).

## Template sentences proposed for owner approval (walker4, dog; other families added after the review)

| Beat | Sentence | Old | New |
|---|---|---|---|
| obstacle s1 | `{name}, {call} {subject} nhỏ, dừng bên vũng nước.` | beside | `{name}, {call} {subject} nhỏ, dừng trước vũng nước.` |
| try (Prop `puddle`, Action `cross`) | resolving sentence | none (Prop "–") | `{name} bước qua vũng nước.` |
| try | existing "{name} đi theo lối mòn bên vườn." | kept as `optional` | `optional` (gives way to the fact line) |
| try | "Lối này dẫn tới bãi cỏ." | `must` | `must` (bridge) |
| success | wag line | "{name} vui lắm vì đã tìm được hoa." (stay) | `{name} vẫy đuôi vui vẻ vì đã tìm được hoa.` (wag) |
| marking | decorative sentences ("Nắng sớm trải khắp khu vườn nhỏ.", "Hoa vàng nở trên bãi cỏ rộng.") | unmarked | `optional` |

The exact final list (including the other families) goes to the owner after the review, before any text is final; the owner approves each sentence.

## Acceptance

- New unit tests for A, B, C in `deployment/modal/srs_v23/tests`, for D and the sway/wag engine part of E in `backend/tests/unit/test_layer_prop_codes.py` (and `test_layer_*` files as needed); names describe behaviour.
- Modal suite and backend focused gate stay within the baselines copied into `evidence/`; no new failure.
- Re-render the exact case "dog Na finds a flower" (walker4, ear and nose facts). Evidence frames in `evidence/`: scene 2 shows the puddle in front of the feet and at least the dog's body length wide; scene 3 still shows the puddle and the dog crosses it with the subtitle "{name} bước qua vũng nước."; the success scene shows the flower swaying and the dog wagging.
- `python tools/validate_repository_security.py` passes before any commit. Push only to `feature/backend-srs-api-and-fe-integration`, and only when the owner asks.

## Boundaries (unchanged)

- Owner approval for template text (every sentence), a Modal credit report and go for each render, push only when the owner asks.
- Implementation by Codex terra (default ladder), after Rev2 is approved.
