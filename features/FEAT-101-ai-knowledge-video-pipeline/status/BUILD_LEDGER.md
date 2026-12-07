# FEAT-101 build ledger

Plan: `../plan/PLAN_REV2.md`, approved to build on 2026-11-28. Branch `feature/feat099-cpu-video-engine` over the
uncommitted FEAT-099 and FEAT-100 work. No commit, deploy, GPU run or real lookup. Test first, then code, except
the director's tests (`test_video_director.py`), which were first run after its code was written.

## Design chosen from the code

- The story route, storage and review stay. The learning request gets a `direction` block; the worker's story workload
  answers the same story shape with a per-scene direction and review flags in the learning block.
- Facts are chosen by the backend (checked card, else wider group, else observation sentences made by code) and passed
  to the worker as given facts, so their words cannot change.
- Painting and voice are asked for while the adult reviews; the workers keep results by a hash of the input for two
  hours (the FEAT-098 pattern), so the video run asks again and finds them.
- Parts of the child's drawing: the existing reading from the drawing and the existing cut routes stay.
- The renderer takes a painted background and painted props through its existing picture and thing inputs.
- Every new step falls back to what works today (drawn place, drawn thing, one clause per call, plain script).

## Rulings

| # | Ruling | Why | Cost if wrong |
|---|---|---|---|
| 1 | Part names come from the existing drawing reading, not from subject resolution (plan stage 1) | it already reads the drawing itself and feeds the same cut routes | none seen; cutting still starts during review |
| 2 | S8 (render each scene as soon as its voice exists) is not built | with one voice call all voice arrives together | a few idle seconds when voice was not made ahead |
| 3 | S6: all clips are joined unchanged or all are re-encoded | a join without re-encoding needs every part encoded alike | one held scene costs the full second encoding |
| 4 | A pipeline story with no looked-up card uses observation sentences, also when lookups are switched off; never AI drafts | plan section 4 | stories are plainer until the contact address is set |
| 5 | Looked-up facts longer than half the scene's word cap are not chosen | two facts must fit one scene | a few long sentences are unused |
| 6 | **Replaced by ruling 18.** Props are cut from their white paper on the CPU; SAM for props waits for the P0a trial | the cut worker only knows body-part names | a prop that cannot be cut from paper is left out |
| 7 | A painted background stays one flat layer (no SAM depth layers yet) | no measured clean fill exists; trial first | less depth in camera moves |
| 8 | A picture the check cannot look at is not used (drawn place instead) | unfit pictures must not ship | fewer painted scenes when the checker is down |
| 9 | Drawn things are replaced only when at least one painted prop survived; painted props stand on the ground | a story's goal always has something to go to | a drawn thing may stand on a painted background |
| 10 | No ground strip over the feet on painted water or sky | nothing grows there | none seen |
| 11 | A prop is painted once in day light and graded to the scene's light; a prop picture covering 97% of the frame is refused | the same thing looks the same in every scene | a very large single thing is left out |
| 12 | Two props asked for one side take free sides | they must not cover each other | a prop stands on another side than asked |
| 13 | The look-ahead of a confirmed subject assumes age 60 months and runs only when no story starts at that moment | the child's age is not at hand there | a second lookup at story time for other ages |
| 14 | Warm-up of painter and voice uses the existing warm-up switch | it costs GPU time | cold start if switched off |
| 15 | The screen shows the AI review's doubts only, no "đạt" marks | the backend sends doubts only | the adult cannot tell reviewed from unreviewed scenes without doubts |
| 16 | **Replaced by rulings 18 and 20.** P0 trials built: quality runner (Director, painting, picture check) and a FLUX.2 klein painting trial. Not built: review hit rate, SAM 3 on props, Q4, Q6, C2, K2 (`../evidence/p0/README.md`) | they need changes to GPU code that cannot be checked offline | one more build round after the first GPU report |
| 17 | The video screen's AI notice is shown for every engine | the app does not know the engine; both use AI voice or pictures | none seen |
| 18 | **Amended by ruling 43.** Props are cut by SAM 3, asked for by English name; the paper cut is the fallback, and also wins when the named mask holds under 80% of a good paper cut (60% until P0a). Ruling 6 was against the approved plan; the owner saw it and asked for SAM | plan stage 5 | one more GPU call per video (L4); the 80% bound rests on seven props |
| 19 | A scene the reviewer did not answer counts as not checked: it is rewritten, and if still unanswered its added sentences are dropped | the 100-script run kept an unchecked false claim | a correct scene is told more plainly when the reviewer is silent |
| 20 | The review has its own request (`video.script.review`, switched off in the workload list) so its hit rate can be measured on 50 planted false sentences | P0a | one more workload name to keep |
| 21 | The cutting app accepts every prop name the backend lets through | one refused name refused the whole list | a strange name reaches the cutting model as words |
| 22 | The FLUX.2 trial image imports its pipeline while it is built, and skips the single-file copy of the weights | a wrong version should fail on a CPU; the copy is never read | none seen |
| 23 | The writer's sentences are handled one by one: room for a whole sentence, a cut-off tail dropped, repeats of the facts dropped, other letters refused, a too long first sentence rewritten | faults of the first real scripts | a story may be shorter than asked |
| 24 | The writer names the subject and its parts in English; such props and picture frames are not painted | a second wheel or rocket was painted beside the drawing | a wanted prop with the same last word is left out |
| 25 | A background that shows no place becomes fixed scenery of the stage's place | "flat ground with crayon strokes" paints nothing to look at | less matched to the sentence |
| 26 | The painting prompt asks for ground outdoors or a floor indoors | rooms had grass floors | not run yet |
| 27 | **Amended by ruling 41 (no exception).** A prop whose last word the background names is dropped, unless the scene's movement goes to a thing | a second fence and plant in the first video | a different thing with the same last word is left out |
| 28 | No drawn thing stands on a painting; "go to" becomes "cross" and "land on" becomes "come in" when no prop is there | a flat drawn flower on a crayon painting | the movement tells less than the words |
| 29 | A painting is zoomed no further than a medium view and is never blurred | blurred third scene of the first video | close and medium scenes differ less |
| 30 | Arriving at a painted prop the subject ends at 65 % of its size, not 30 % | it ended too small to see | less sense of distance |
| 31 | No sparkles, stars, clouds or leaves over a painting | read as noise | a painted night sky gets no twinkle |
| 32 | A label's places are chosen from the whole way of the subject: one place, else one move; places beside the subject first | the label jumped between three places | one visible hop in close crossing scenes |
| 33 | **Replaced by ruling 35 (removed).** The cutter is warmed when pictures with props are asked for and stays 300 s | the video waited for its cold start | up to about 5 idle L4 minutes a video (about USD 0.07) |
| 34 | Every scene is prepared at once | the fifth scene queued behind four | more calls in flight |
| 35 | SAM 3 cuts props on the painting worker; the separate cutter is not warmed for props and idles 120 s again (`../plan/SAM_IN_PAINTER.md`) | the cutter's GPU was minutes away | measured 2026-11-29: at most 25.8 of 44.4 GB, about 0.3 s a prop (`../evidence/sam_in_painter/RESULTS.md`) |
| 36 | Painter out of memory: SAM 3 is released for the rest of the container and the painting repeated; a SAM 3 that fails to load is not tried again there | painting must not fail because of the cut | later props of that container go to the separate cutter |
| 37 | The part cutter of the moving subject is also bounded (90 s) and cancelled | its calls queued the same way | a slow GPU means the subject moves whole more often |
| 38 | A cut call is cancelled whenever it is left without an answer, the container is not killed | abandoned calls ran later and cost money | tried 2026-11-29: of two queued calls one ran anyway, one still started a container (`../evidence/sam_in_painter/RESULTS.md`) |
| 39 | Without a card, a sentence about the picture is a fact only to reach three; up to one more part is taught instead | 12 of 12 real stories turned into rooms and picture frames | a story without a closing fact |
| 40 | Story sentences naming the picture, its frame, paper or viewer are dropped by a word list; a scene left empty is rewritten, then tells its facts | a video cannot show them | a story sentence about a friend called "bạn nhỏ" is lost; other wording slips through |
| 41 | A prop is never scenery or sky (list, by last word) and never one the background names, also when the subject goes to it | paper pieces of grass and sun; a second table | the movement tells less than the words until the writer keeps its goal out of the background |
| 42 | "về phía" and "về hướng" are not going home | the butterfly left the video | a rare "về phía tổ" is not read as home |
| 43 | A prop is cut from both: SAM's mask plus the drawn pixels joined to it; a SAM mask holding under 80% of the drawn pixels is not used | a lost stem and white between fence rails | something painted against a prop (a ground line) comes with it; 0.3 s more CPU a prop |

## Steps

| Step | State |
|---|---|
| S1, S2 voice in one call and ahead | built, offline tests |
| S4 to S7, S9 drawing, encoding, assembly | built, offline tests; S8 not built (ruling 2) |
| P1 knowledge into the script | built, offline tests; no real lookup |
| P2 Director, review, review screen data | built, offline tests with a fake model; 100 faulty scripts (`../evidence/offline_100_scripts.json`) |
| P3 painting, cutting, gates, fallbacks | built, offline tests with fake painter, checker and cutter; every forced failure ends in a video (`../evidence/offline_10_videos/`) |
| P4 renderer reads the direction | built, offline tests; no depth layers (ruling 7) |
| P5 overlaps and kept results | built, offline tests; waits not measured |
| App review screen | built, app tests and type check; not seen on a device |
| P0 trials | quality, review, cut and FLUX.2 run once (`../evidence/p0/P0A_RESULTS.md`); speed variants not built |
| Offline end to end | `../evidence/offline_e2e/` and ten videos in `../evidence/offline_10_videos/` |
