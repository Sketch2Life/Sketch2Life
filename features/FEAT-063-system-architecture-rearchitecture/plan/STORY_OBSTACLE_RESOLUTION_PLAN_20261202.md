# Plan: story obstacles must be resolved on screen (walker4 fallback and layers engine)

Date: 2026-12-02. Owner request: direct message of 2026-12-02 (finding from the render of the dog story "Na", fallback template walker4).

## Finding

In the rendered dog story the obstacle "vũng nước" is set in scene 2 and never resolved. In scene 3 the puddle is gone and the dog only "follows the path". A child watching sees a broken story.

Confirmed causes:

1. `deployment/modal/srs_v23/story_writer/fallback_templates.md`, walker4: the `try` beat has Prop "–" and its narration never mentions the puddle. The resolution lives only in sentence 3 of `obstacle` ("Bờ cỏ bên kia vẫn còn khô ráo") and sentence 3 of `try` ("Lối này dẫn tới bãi cỏ").
2. `story_writer/fallback.py`, `approved_rows` (about lines 247-250): when a scene carries a teaching fact, the first candidate is `[lines[0], lines[1], fact_line]`, which always drops sentence 3, the bridging sentence. In the real video scene 2 became "... dừng bên vũng nước. Lối đi của Na ngập nước. Na khẽ động đôi tai cụp." and scene 3 lost "Lối này dẫn tới bãi cỏ".
3. `backend/src/sketch2life/infrastructure/story_video/layers/setting.py`, `_standing` (about lines 206-210): `puddle` is a "lie" prop of height 0.13 at `_PROP_AT["right"]` = 0.82, mirrored when the character faces left, so it sits far at the frame edge. The `_BESIDE_AT` rule applies only to "stand" props, so the puddle never blocks the character's feet.

## Scope (items)

- A. Template: walker4 `try` declares `puddle` and has one sentence that states the crossing action, for example "{name} đi vòng qua vũng nước." The action verb must be in `FAMILY_ACTIONS` (`cross` or `go_to`); not "lội" (blocked by `unlisted_motion`). Review the other families (walker2, flyer, swimmer, vehicle, static) with the same rule: an obstacle prop is still present in the beat that resolves it, and a clear resolving sentence exists.
- B. Fact merge: the bridge/resolve sentence is never dropped. Mark in the template which sentence is mandatory (a marker or column). Only an optional sentence may give way to `fact_line`. If space is short, cut decorative sentences ("Nắng sớm...", "Hoa vàng nở...") and never the causal sentence.
- C. Automated check for every fallback template, including after a fact is inserted: every prop present in the obstacle beat is mentioned or still shown in the try or retry beat, and the narration after the obstacle has a resolving sentence. A violation raises a clear error; nothing renders silently.
- D. Engine: a "lie" prop acting as an obstacle (`puddle`, `fallen_leaves`, `dry_branch`) in a `stay` scene is placed right in front of the character's feet along its facing direction and is large enough to read as blocking (consider more height or width for `puddle`). In a `cross` scene with that prop the character walks across or around its position.
- E. Two narration lines without matching motion in the same video: "Cánh hoa rung nhẹ" (the flower must really sway) and "Na vui lắm" (needs a wag or hop action, not `stay`). Reduce the repeated "Na, chú chó nhỏ, ..." (appears twice).

## Acceptance

- New unit tests for A, B, C in `deployment/modal/srs_v23/tests` (`test_story_writer.py`, `test_story_template_props.py`) and for D in `backend/tests/unit/test_layer_prop_codes.py`; names describe behaviour.
- Modal suite and backend focused gate stay within the recorded baselines (`tmp/day30/modal-final2.txt`, `tmp/day30/backend-r4.lst`); no new failure.
- Re-render the exact case "dog Na finds a flower" (walker4 with ear and nose facts). Evidence frames in `evidence/`: scene 2 shows the puddle blocking in front of the feet; scene 3 still shows the puddle and the dog goes around or across it; the subtitles carry the resolving sentence.
- `python tools/validate_repository_security.py` passes before any commit. Push only to `feature/backend-srs-api-and-fe-integration`, and only when the owner asks.

## Boundaries

- Templates are owner-approved text: any changed sentence goes back to the owner for approval before it is final.
- Implementation by Codex terra (default ladder); a render needs the owner's Modal credit report and go (one render per approval).
- Evidence: `evidence/STORY_OBSTACLE_RESOLUTION_EVIDENCE_20261202.md` plus frames, written after the render.
