# FEAT-101: second video, after the fixes (2026-11-29)

`language_audio_app.py` and `part_segment_app.py` were deployed to Modal `dev` with the fixes. Subject: a butterfly,
the FEAT-099 test painting; made-up inputs, no child's drawing or data. Not run through the app. Video: `butterfly.mp4`
(kept on this computer), `frames.png`, `pictures_sheet.png`, `story_raw.json`, reports and `studio.log`.

## How the sitting went

| Time | What happened |
|---|---|
| 08:50 | story asked for; painter and voice warmed, as the app does |
| 08:54 | story returned (241 s with the writer's cold start) |
| 08:55 | the painter had no L40S: Modal was "waiting to be scheduled". The run and the idle containers were stopped |
| 08:58 | the painter started (about 8 minutes of waiting); the run went on from the written story |
| 08:59 | all six pictures painted in about 21 s |
| 09:02 | five pictures checked (the writer was loading again), all accepted |
| 09:01 to 09:05 | the cutter had no L4 ("waiting to be scheduled"); the video waited for it until the minute limit |
| 09:06 | the run script crashed on its own log entry before rendering |
| 09:07 | video finished here from the accepted pictures (`finish_video.py`), no GPU |

The crash was in the trial script (two scenes writing its log at once); it is fixed. The sixth picture, the background
of scene 5, was painted but never checked, so scene 5 keeps the CPU drawing.

## Result

48.8 s with the real voice (not listened to), technical check passed (`VIDEO_VISION_CHECKS_PENDING` only). Scenes 1 to 4
painted, scene 5 not. The one prop was cut by its paper.

## What the fixes showed

| Fix | Seen |
|---|---|
| SAM warm-up | the deployed worker accepted it and loaded SAM 3 in 5 s (16 s in all, first attempt); the cut itself was not seen, for want of a GPU |
| No decoration, no blur on paintings | holds in scenes 1 to 4 |
| One label place | holds in scenes 1 to 3; scene 4 moves it once |
| Props not repeating the background | scenes 1 to 3 ask for none; **scene 4 still paints a second table** |

## Faults seen (not changed)

1. A second table beside the painted one: the rule keeps a repeated prop when the movement goes to a thing.
2. "Con bướm bay về phía bức tranh" is read as going home, so the butterfly leaves and ends very small.
3. The label of scene 4 covers the prop; labels keep off the subject only.
4. The cutter and the painter can wait minutes for a GPU. The video waits up to 10 minutes for the cutter although the
   paper cut stands ready.
5. The butterfly's wings do not move (the part route is off in this run), and scenes 2 and 3 look nearly alike.
6. Scene 5 is the drawn meadow with pink crosses (its painting was not checked).
7. No knowledge: the facts are what is seen. The story is weak ("Nó ngửi mùi hương của cỏ").

## Spend

18.2 L40S minutes by the Modal billing report read just after (ceiling 20); USD 0.80 with CPU, memory and L4. All
containers were stopped then.

Later reading (10:11): USD 0.93. Queued cutter calls ran by themselves once an L4 came free (the last one started at
09:21) and each container stayed for its idle time; none was running at 10:11 (`../../research/SAM_SPEED.md`).
