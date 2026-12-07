# FEAT-099: one complete video with the `layers` engine, outside the app (2026-11-28)

Made with `../full_video.py` under the owner's "thử chạy sao cho ra 1 vid hoàn chỉnh từ đó xem, ko cần trên app".

## What is real and what stands in

| Real | Standing in |
|---|---|
| timeline from a learning script, vision-model part reading (`dev`, new box form), SAM 3 cutting by name on L4, the `layers` renderer, the narration voice on `dev`, ffmpeg assembly, captions, the technical check | a drawing painted by FLUX (no child's drawing), a learning script written by hand, a draft background that nobody has approved (`garden`), ffmpeg of the local Python package, `ffprobe` of the local `sketch2life-video-worker` image |

Not run: the app, the API, the video worker process, the database, the story writer.

## `bee-sam3_text.mp4` (`.vtt` captions, `.json` per-scene report)

| | |
|---|---|
| Length, picture, sound | 60 s, 1280x720 at 24 fps H.264, AAC mono 48 kHz; mean volume -20.6 dB |
| Technical check | passed (`VIDEO_VISION_CHECKS_PENDING` only) |
| Time to make | 159 s with a cold cutting app and a cold voice; scenes 3 to 10 s each on this machine |
| Reading | family `wings`, facing `front`; 5 leg boxes, 2 wings |
| Parts cut (threshold 0.3) | 6 legs, 2 wings, body; the engine moves them (`rig=ok`) |

**Correction (Rev 10, from the owner):** the drawing shows 4 legs and 2 antennae, not 6 legs. The two antennae were cut
as legs, and the script of this video and of `rev9-bee.mp4` says six because the builder counted wrongly. The bee also
flies tail first in both. See `rev10-bee.README.md`.

Seen in sampled frames and a contact sheet (not watched with sound by the builder):

- The wings flap and the bee floats in front of the garden; no hole or doubled stroke seen in the sampled frames.
- Counting works: numbers 1 and 2 on the wings, 1 to 6 on the legs. The leg numbers sit partly on the legs and do not
  run in one direction (4 lies between 2 and 3), which is hard for a child to follow.
- Each scene has about 5 s of silence: the hand-written script is shorter than the writer's cap (32 words a scene).
- Scenes 1 and 5 put one large ring around the whole bee for most of the scene.
- In the last scene the camera moves in on each part, which cuts other parts at the frame's edge.
- Captions are a separate file; the app draws them, so none is burned into the picture.

## Found and fixed

A part was named twice, once by the renderer beside the part and once by the assembler in the corner. A renderer that
names parts now says so (`draws_part_labels`) and the assembler adds no label (test first; 64 tests of the layers
engine, stills and pipeline pass).

## Found then, fixed in Rev 9

On Windows the assembler's label filter failed (`C:` inside the filter graph). The assembler now quotes the two paths
itself, and `full_video.py` no longer does it in its own runner. The video above is the one made before Rev 9; the one
made after it is described in `rev9-bee.README.md`.

## Run again

```
python features/FEAT-099-video-motion-and-guide-level/evidence/full_video.py read
python features/FEAT-099-video-motion-and-guide-level/evidence/full_video.py make --route sam3_text
```

`read` uses an L40S; `make` uses an L4 for the cut and the CPU voice (sentences already spoken are kept in `voice/`,
which holds only this script's narration).
