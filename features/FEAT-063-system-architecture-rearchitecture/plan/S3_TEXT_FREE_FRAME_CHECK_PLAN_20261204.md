# S3: picture check on text-free frames (implementation plan, 2026-12-04)

Basis: the owner's instruction of 2026-12-04 to do S3 now, after the S4 measurement
(`evidence/DRAWN_TEXT_S4_MEASUREMENT_20261204.md`) and under the conditions the owner set for S3: the pixel
comparison between final and text-free frames outside the recorded text boxes, and G4 receipts binding both hashes.

**Scope of this step: build it behind a switch that is off by default.** G4 behaves exactly as today while the switch
is off. Turning it on, in any environment, waits for the owner to see the pixel comparison and say so. No deploy,
no push, no GPU spend.

## Design

1. The renderer and the assembler can produce, besides the published video, a text-free video made by the same steps
   without part labels, count badges, name labels, move words, the invitation and captions. The published video is
   byte-for-byte unaffected by the switch being off.
2. With the switch on, the backend video worker samples the same frame numbers from both videos.
3. For each sampled pair the worker compares the pixels outside the text boxes recorded for that moment. A
   difference beyond the tolerance refuses the video (`G4_TEXT_FREE_MISMATCH`). The masked area is capped per frame;
   boxes that cover more refuse the video. Missing text-free bytes, missing records or unreadable frames refuse it.
4. The picture question is asked on the grid of text-free frames. The G4 receipt binds the published video, the grid
   of published frames and the grid of text-free frames, under its own frame policy version, so a PASS of one mode is
   never reused in the other.
5. The switch needs the drawn-text check on; on without it refuses to start.

## Tolerance

Not chosen by guess. `tools/measure_text_free_pixels.py` renders synthetic videos locally and reports the
distribution of differences outside the boxes for good pairs, and for planted faults (a picture changed outside a
box). The proposed tolerance and its evidence go to the owner with the enable request.

## What this does not prove

Pixels inside a text box are not compared with the recorded string; that rests on the trusted backend worker, the
drawn-text check and its source test. Text painted into a background or prop stays in the text-free frames and
reaches the model. Effects, shadows, cut-outs and masks gain no receipt of their own.
