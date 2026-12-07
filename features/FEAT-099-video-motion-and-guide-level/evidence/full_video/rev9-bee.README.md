# FEAT-099 Rev 9: the bee video again (2026-11-28)

`rev9-bee.mp4` (`.vtt` captions, `.json` per-scene report), made with `../rev9_video.py`. **No GPU and no model call.**

## What is real and what stands in

| Real | Standing in |
|---|---|
| timeline, scene lengths from the voice, the stage of every scene read from the narration, the `chain` choice of part cuts, the renderer, ffmpeg assembly (no Windows workaround), captions, the technical check | the painted drawing (no child's drawing), a script written by hand with no writer's stage, **draft pictures nobody has approved**, drawn hive and flower, the narration kept from the first video, the part reading kept from the first video, part masks saved from the second batch, `ffprobe` of the local worker image |

## Against the first video (`bee-sam3_text.mp4`)

| | first | Rev 9 |
|---|---|---|
| Length | 60 s | 42.2 s, scenes 6.8 to 7.5 s |
| Silence at the end of a scene | about 5 s | 1.7 to 2.4 s |
| Time to make | 159 s, cold models | 66 s on this machine, no model; 1.8 to 10.5 s a scene |
| Behind the subject | one picture throughout | see below |
| Counting | leg numbers on the legs, 4 between 2 and 3 | one row left to right, under the legs, over the wings |
| Ring around the whole bee | most of scenes 1 and 5 | at most 2 s, first scene |
| Camera cutting the subject | yes, last scene | 0 frames |

| Scene | Words | Shown |
|---|---|---|
| 1 | meet the bee | garden, far view, the bee comes in |
| 2 | two wings | garden, nearer, counted over the wings |
| 3 | six legs, resting on a flower | close view, soft background, counted under the legs; then to the flower |
| 4 | flower to flower, honey for the hive | far view, crossing, a hive passes |
| 5 | helps flowers | garden, middle view |
| 6 | evening, flies home | evening light, the bee goes away to the hive and ends small beside it |

Report: nothing leaves the frame, no number over a piece, no camera cut, movement at full size in every scene, parts
`rig=ok`.

## Seen in sampled frames (not watched with sound by the builder)

- Every scene is still the same garden picture seen nearer, farther, along or in evening light: the story names no
  other place. A second kind of place appears only when the words name one.
- The hive and flower are the drawn stand-ins and look flatter than the painted background.
- In scene 3 the bee leaves for the flower after the count and stops above it rather than on it.
- In the last scene the part names of the recap are shown only in the first half, before the bee sets off.

## Run again

```
python features/FEAT-099-video-motion-and-guide-level/evidence/rev9_video.py
```
