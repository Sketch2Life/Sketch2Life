# FEAT-099 decisions taken while building (2026-11-27)

| # | Decision | Why | Cost if wrong |
|---|---|---|---|
| D1 | One drawing guide: the recipe level `simple`; an old `beginner` request is answered with it; 150 beginner recipes deleted | owner's choice; old app builds keep working | children of 3 to 5 get 5 to 8 steps |
| D2 | New interest tags (vehicles, space, dinosaurs, sports, stories, cooking, machines) go to the story only; the activity request is filtered to the 11 old tags | the deployed activity worker rejects unknown tags | activity ranking ignores the new tags until the worker lists them |
| D3 | A note without accents ignores short words that mean several things ("cho", "ve", "ca", "may") | a wrong interest is worse than none | some unaccented notes give no tag |
| D4 | Age rules live in the worker's prompts, chosen from the age it already receives | no change to the request contract, so deploy order does not matter | backend cannot see which rule was used |
| D5 | The "let us count" invitation is made by the engine's count scene, not written by the story model | only there is the number checked against what was found | the current video-model path has no invitation |
| D6 | A number is shown only on parts marked as separate pieces, and only when the pieces found equal the number | a shell drawn with two strokes is one shell | fewer count scenes |
| D7 | Compare, use and change need an approved picture; there is no generic child outline | showing sizes with an unknown scale would state something unchecked | more name scenes until pictures exist |
| D8 | Only round things spin as a whole; windmills, fans and clocks stand still until parts can turn | spinning the whole drawing turns the tower too | those subjects look static |
| D9 | The engine uses Pillow and FFmpeg only and is written to run in the backend's video worker, not on a GPU container | rendering needs no GPU; Pillow is already a backend dependency | wiring (S8) must install fonts and FFmpeg there (the image has both) |
| D10 | One ring per explained part, labels off the drawing when there is room, subject feet at 80% height | seen on the first previews | — |

## S7, parts that move (2026-11-28)

| # | Decision | Why | Cost if wrong |
|---|---|---|---|
| D11 | Windmills, fans and clock hands are not moved, although Rev 4 lists "spin" | in the drawings the pole or frame runs through the circle the part sweeps, so boxes cannot separate them | those subjects stay static until a mask of the blades exists |
| D12 | An animal walks only when its head box says which way it faces | walking the wrong way looks worse than standing | front views (cat, owl, rabbit, sparrow, peacock) stand still |
| D13 | Legs (2 or 4) and wings move all together or not at all; wheels, tails and fins one by one | one still leg slides along the ground; one flapping wing looks broken | fewer animals walk |
| D14 | A walk is planned from the feet (a standing foot stays put); "chạy" uses the same walk, no running gait | it is what keeps feet from sliding | running looks like walking, and short legs cover little ground |
| D15 | "đi bộ", "bước đi" and "đi lại" start a movement; "đi" alone still does not | "đi" is in too many sentences | few sentences make an animal walk |
| D16 | A wheel turns only if its edges stay in place when turned by 45 and 90 degrees | the first looser check let the edge of the car body spin with the wheel | spoked wheels also stay still, and a wheel that passes looks nearly the same turning |
| D17 | A part stays still if turning it leaves more than 12 pixels missing beside its joint, or if another drawn thing crosses it | seen on the previews: a wand folding with a wing, broken tail joints. Rev 3 words the limit as a hole of 8 pixels; the count here is of missing pixels | some parts that would look acceptable stay still |
| D18 | Parts are leaned, turned or folded with Pillow only; no mesh bending | follows D9 | joints look like cut paper |

## Rev 8 build (2026-11-28), before any measurement

| # | Decision | Why | Cost if wrong |
|---|---|---|---|
| D19 | The vision model is asked only for family, facing and part boxes; joints are derived from the masks on the CPU | one request with fixed choices; joints from masks are testable | a badly placed joint cannot be corrected by the model |
| D20 | Part boxes are on a 0 to 40 grid over the subject crop | the 0 to 20 grid used for subjects is too coarse for thin parts | finer numbers the model may still place roughly |
| D21 | Measuring and cutting run on an L4, in an app of their own | SAM does not need the L40S the language models use | if memory is too small the card has to be changed and measured again |
| D22 | Scores count drawn pixels only, not paper inside a mask | a part is its strokes and colour; paper moves invisibly | a mask that takes much paper scores the same |
| D23 | With masks, wheels turn by their own cleaned pixels (hidden side filled from the wheel itself, body strokes kept on top); this replaces the turns-in-place check of D16 | spoked wheels failed the old check although their mask is exact | a wrong wheel mask is caught only by the roundness and outside-share checks |
| D24 | The scorer's engine gate is the bending rig, the one the engine uses with masks | the gate must measure what the product does | — |
| D25 | Bending rig with a mesh warp replaces rigid pieces when masks exist; the box rig stays for boxes. Amends D18 | no hard joints, no holes at poses tested | slower frames; defects on real masks are unmeasured |
| D26 | Places are drawn by code; painted pictures are used only after the owner approves each one | nothing unreviewed reaches a child | until then scenes look simple |
| D27 | The engine stays `ltx` and the part route `off` by default; `layers` is chosen by `SKETCH2LIFE_STORY_VIDEO_ENGINE`, the route by `SKETCH2LIFE_STORY_VIDEO_PART_ROUTE` | the route is chosen from measurements (G1) | — |
| D28 | A failed part reading or cut gives a video without moving parts, and that result is kept for the worker's lifetime | a video is better than a failure; asking again per scene would repeat long timeouts | a retried request in the same worker does not ask the models again |
| D29 | The `layers` engine runs no clip check and no prepare-ahead | it adds nothing a model invents; painting ahead is for the video model | a drawing defect from a wrong mask is seen only by the engine's own gates |
| D30 | The adult's scene pictures are drawn on the CPU by the API, from the whole subject, with each sentence given 2.2 s; they are not what a part-cutting route would show | no GPU while reading the script; today the route is `off`, so they match | after G1 the pictures lack moving parts and part marks unless parts are prepared and shared with the worker (not built) |
| D31 | The scene pictures use a new route `GET /api/parent/v1/ai/story-runs/{run_id}/scene-stills`, runtime-only like the other Parent AI routes | no existing response had room for pictures | the route has no approved catalog entry and the SRS amendment is not signed |
| D32 | A counting scene draws no line from the label to the pieces; the numbers point at them | seen on the scene pictures: the line to the middle of the legs ended on the body | the label is tied to the numbers only by its place above them |
| D33 | Part boxes are asked as `bbox_2d` on the model's own 0 to 1000 scale, not on a closed 0 to 40 grid | the grid gave unusable boxes on the pilot; likely cause is the scale, not confirmed | the enforcer holds no integer range, so one number above 1000 fails the answer; confirmed on 48 drawings the same day |
| D34 | The cutting step can ask SAM 3 by name alone, without part boxes (`parts_bench.py cut --routes`) | the only route that did not depend on the broken boxes | the batch compares one route, so G1 stays open |
| D35 | A renderer that writes part names itself (`draws_part_labels`) gets none from the assembler | the first video named each taught part twice | the corner label of FEAT-094 stays only on the video-model path |
| D36 | Numbers are counted left to right and stand in one row under or over the drawing, each with a short line to its piece (F1 said "outward from the middle") | one row keeps the order readable and never covers a piece | the lines are long where pieces sit close together |
| D37 | With the `layers` engine a scene lasts its voice plus 1.5 s, 6 s at least; short videos are padded evenly to 30 s | the first video held long silences | the video-model path keeps 10 s scenes |
| D38 | A scene's stage comes from what the child hears first, then the writer's closed-list proposal, then the writer's English lines, else it stays neutral | the picture must never say otherwise than the words | keyword reading misses phrases it does not know |
| D39 | A scene that teaches a part and takes the subject away teaches first: the subject waits for half the scene, and what is taught is moved into that half | counting while flying off was unreadable | a label can come a little before its word |
| D40 | A view's size is limited so that the subject, its numbers and its own movement stay in the frame; a close subject sits a little lower | tall drawings have no room to grow | for such drawings close and medium differ little; the picture behind still changes |
| D41 | A scene fades from the last picture of the scene before it only when that scene was rendered just before by the same engine | a retried or regenerated scene has no picture before it | such a scene starts with a cut |
| D42 | A pond is drawn with water behind and a bank under the feet, for walkers and swimmers alike | one picture serves both | a fish in a pond rests over the water, not under it |
| D43 | Legs are no longer refused by the "comes off" and "cut through" limits: outline strokes within 5% of the width go with the part, touching legs step together, and a pose that leaves a new loose piece shortens the step (0.6) or keeps the legs still (`PART_BREAKS`) | the limits refused every painted four-legged animal; the new check judges what would be seen | a break that leaves no loose piece (a stretched or doubled stroke) passes; the owner's eye is the second check |
| D44 | A subject read as having legs, with three found, hops | three legs have no walk | the drawing moves as a whole |
| D45 | The part route `chain` asks `sam3_box`, `sam2_box` and `sam3_text` in one call and takes the first cut whose parts move; named masks found twice count once | no single route was best | each drawing costs all three routes on the cutting GPU |
| D46 | The additions to the picture library are one fixed job: forest, farm, pond and eight things, two of each (22 pictures); things are painted on plain paper and cut out when loaded; no second views | views are made by zooming the same picture | the plan said about 30 pictures; more would be a second batch |

## Rev 10, antennae and direction (2026-11-28)

| # | Decision | Why | Cost if wrong |
|---|---|---|---|
| D47 | Among the "legs" of a subject known to carry antennae (a short list of Vietnamese and English names), one or two pieces on one side that stick out and end well above the bottom of the body, with at least two lower legs, are antennae | models call them legs, and the vocabulary had no other word | a raised front leg of such an animal drawn that way is named an antenna; other subjects are untouched |
| D48 | Antennae decide which way the subject looks, over the reading; without them a reading of `front` gives way to the side of the head | the kept reading of the bee said `front` and the bee flew tail first | an insect drawn looking back over its body would move the wrong way |
| D49 | `râu` is the engine's word for antenna, but drawing recipes with a part of that name are not scored as antennae | the word also means whiskers, a beard and corn silk; the P1 scores stay comparable | the scoring set does not measure antennae |
| D50 | Pieces that lie one over another at one side of the drawing are counted from the top, numbered in a column beside it, each line ending at the tip of its piece | numbers in a row under the drawing both pointed at the lower antenna | with no room beside, the old row is used |
| D51 | The bee card gets one antenna fact, placed second; the card stays DRAFT | an age 6 to 9 video takes the first four parts when none are listed as seen | the sting fact is then left out unless the sting was seen |
| D52 | The video script says four legs are drawn and real bees have six; the earlier script's "six" was a counting error of the builder | the count must match the drawing, the knowledge must stay true | |

Source for the antenna fact: https://en.wikipedia.org/wiki/Bee (read 2026-11-28: antennae sense touch, smell, taste
and air movement; the legs come in three pairs). The page read does not state the number of antennae.
