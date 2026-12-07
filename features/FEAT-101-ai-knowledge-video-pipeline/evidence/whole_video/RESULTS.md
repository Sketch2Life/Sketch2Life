# FEAT-101: first whole video on the deployed workers (2026-11-29)

Script: `../whole_video_run.py`. Story writer, picture check, painter, cutter and voice on the Modal `dev` workers;
planning, rendering, assembly and the technical check on this computer. Not run through the app. Made-up inputs and the
FEAT-099 test painting of a bee; no child's drawing or data. Video: `bee.mp4` (kept on this computer), `frames.png`,
`pictures_sheet.png`, `story_raw.json`, `report.json`, `studio.log`.

## Two attempts

1. The story came back (213 s with the cold start) and the trial script refused it: it did not take off the staging
   block that the story route removes (`split_story_staging`). The fault was in the trial script. The containers were
   stopped. The finished answer was read again from Modal, without new GPU work.
2. The same story, with the writer warmed up for the picture check. At the minute limit the watchdog stopped the
   containers while the cutter was still starting; the video was finished with what had been made.

## Result

55.0 s, technical check passed (`VIDEO_VISION_CHECKS_PENDING` is the only finding). Scenes 1 to 4 have painted
backgrounds; scene 5 kept the CPU drawing. All three props were cut by the colour of their paper. The voice was not
listened to.

## Times of the second attempt (from asking for pictures)

| Step | Time |
|---|---|
| First pictures back, painter cold | 136 s; all 7 within 153 s |
| First picture check answered, writer cold | about 226 s |
| 3 prop checks after that | all within about 10 s of each other |
| Voice, all sentences | 91 s |
| 3 cut calls | still waiting after 81 to 90 s, ended by the limit |
| Render, assembly and technical check on this computer | 12 s |
| Load of the written story to finished video | 402 s |

The cutter is not warmed up ahead (`modal_media_warm_up.py` warms the painter and the voice), so a video waits for its
cold start. P0a measured 201 s for a cold cut step.

## Spend

Modal billing report read 3 minutes after the last stop: 14.0 L40S minutes, USD 0.59 with CPU and memory; the cutter's
L4 was not listed yet. Container clock times add up to about 15. Approved: about 15. No container was left running.

## What the fixes after P0a showed (one story only)

| Fault in P0a | In this video |
|---|---|
| Sentences cut mid-way, repeated facts, foreign letters | none seen |
| Backgrounds without a place | all five name a place |
| Grass floor in a room | the one painted room has a wooden floor |
| A second copy of the subject or its parts | none; but see below |
| SAM losing a thin stem | not tested: the cutter did not answer in time |

## Faults seen in this video (not changed)

1. **No knowledge in it.** The facts are what is seen in the drawing ("Đây là con ong. Tranh của con có đôi cánh"),
   because a real lookup is not approved. The picture check and review say nothing about this.
2. Props repeat an object of the background: a second fence (scene 2) and a second potted plant (scene 1).
3. The paper cut leaves white gaps between the fence boards.
4. The name label jumps between three places within about 1.5 s (scene 2, 17.4 to 18.6 s).
5. Scene 3's background looks blurred, and the bee ends the scene very small; cause not looked for.
6. Small pink crosses (the sparkle effect) cover every scene and read as noise.
7. Scene 5 is a flat dark room (the CPU drawing) beside four crayon paintings.
8. The story is weak: a bee asleep in a closed room at the end, "Nó thu hút sự chú ý".
