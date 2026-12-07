# FEAT-101 P0a and the second painting model: results (2026-11-28)

Modal `dev`, uncommitted working tree deployed. All inputs made up; no child's drawing or data. Raw output:
`results/p0a_report.json`, `results/pictures/`, `results/cuts/`, `results/flux2_*/`, `results/smoke/`.

## Spend

| App | GPU | Minutes | USD (GPU only) |
|---|---|---|---|
| Qwen (`language-audio-dev`) | L40S | 38.5 | 1.25 |
| FLUX 3 klein (`flux-image-dev`) | L40S | 14.4 | 0.47 |
| FLUX.2 klein trial (`pipeline-trials-dev`) | L40S | 2.5 | 0.08 |
| SAM cutting (`part-segment-dev`) | L4 | not computed | 0.05 |

55.4 L40S minutes of the approved 60, by the Modal billing report read after the last container stopped; USD 2.34 with
CPU, memory and network. All containers were stopped.

## What the trials measured

| Trial | Result |
|---|---|
| Qwen cold start | model load 186 s |
| Script (Director and review), 10 subjects | 10 returned, 20–57 s each on a loaded model; one needed the client's retry (`LEARNING_NARRATION_UNFINISHED`) |
| Review, 50 false sentences planted | 47 caught; 0 false "new claim" on 50 clean sentences; 5 clean scenes drew another doubt |
| Painting, 20 pictures, FLUX 3 klein | 229 s with the cold start; about 4.9 s a background and 2.7 s a prop |
| Picture check, 60 planted faults | 57 caught (text 20/20, blocked middle 12/12, second thing 8/8, wrong words 17/20) |
| Picture check, 20 clean pictures | 2 flagged; one of the two really had letters in it |
| SAM 3 on 8 painted props | 6 found (not "stone", not "wheel"); the paper cut found 8 |
| FLUX.2 klein 4B, 20 pictures | load 9–15 s; 22.5 s at 1280×768 one at a time, 26.7 s four at a time, 17.5 s at 1024×576; peak 17.2 GB (22.5 GB four at a time) |
| Whole P0a run | 29 minutes |

Review and check together took about 10 s a call (derived from the total time, not measured by itself): each call
uploads its input, starts the function and polls for the answer, one after another.

The three missed sentences were about a sailing boat (runs on an asphalt road, flies with a bird's wings, digs
tunnels); they read as story actions, which the reviewer is told not to count as knowledge.

## Faults seen in the output, and what was changed

None of these changes has been run on a GPU.

| Seen | Cause | Change |
|---|---|---|
| Sentences cut in the middle and finished in the next one | the answer schema allowed too few characters for a sentence | room for a whole sentence; a cut-off tail is dropped; too long a first sentence is rewritten |
| The given fact said twice | the writer repeats it inside a longer field | repeats are dropped sentence by sentence |
| A Chinese character in a Vietnamese story (smoke run) | no letter check on this path | refused and rewritten; the script check refuses it too |
| Backgrounds described as "flat ground with crayon strokes" (smoke run) | the prompt asked for ground | the prompt asks for a place with an example; otherwise the scenery of the stage's place |
| A second copy of the subject or its parts painted as a prop; picture frames | nothing excluded them | the writer names the subject and parts in English; such props and frames are dropped |
| A script refused for an unfinished sentence inside a field | the writer's check looked only at the end of a field | every sentence is checked |
| Rooms painted with grass floors | the painting prompt asked for ground | "ground outdoors or a plain floor indoors" |
| SAM kept a flower's head and lost its stem | the named cut was accepted from 60% of the paper cut | accepted from 80% |

## For a person to judge

- Whether the stories are good enough after the changes (needs another sitting).
- FLUX 3 klein or FLUX.2 klein: FLUX 3 painted richer crayon scenes; FLUX.2 was about three times faster, flatter and
  simpler, drew hard horizon lines, and its "yellow moon" and "beehive" looked like a sun and a barrel
  (`results/p0a_pictures_sheet.png`, `results/flux2_batch1_sheet.png`). The prompts differed between the two sets.
- Which cut-outs are clean (`results/p0a_cuts_sheet.png`).

## Not measured

A whole video on the deployed workers; the app; voice; a real Wikipedia lookup; the speed variants Q4, Q6, C2, K2.
