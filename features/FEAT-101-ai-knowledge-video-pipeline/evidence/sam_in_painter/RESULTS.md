# FEAT-101: the cut inside the painter, measured on the GPU (2026-11-29)

Plan: `../../plan/SAM_IN_PAINTER.md`, "The GPU measurement". Script: `measure.py` (run offline with stand-ins first).
`flux_image_app.py` and `part_segment_app.py` were deployed to Modal `dev`. All picture words are made up. Raw numbers:
`report.json`; worker events: `painter_events.log`, `cutter_events.log`.

## Gates

| # | Gate | Result |
|---|---|---|
| G1 | both apps deploy, the painter image builds | pass |
| G2 | SAM 3 loads on the painting worker, a mask for at least 5 of 6 props in both new requests | pass: 6 of 6 and 6 of 6 |
| G3 | no out-of-memory, no release of SAM 3; memory recorded | pass |
| G4 | the backend asks the separate cutter for nothing | pass: nothing in all three requests |
| G5 | cutting adds under 3 s per prop | pass: about 0.3 s per prop |
| G6 | the two cancelled calls start no work on the cutter | **fail**: the first ran anyway; the second was cancelled only when its container started |
| G7 | all containers stopped, minutes read from the billing report | pass |

## Painting worker (L40S)

| Request | Painted | Kept | Painting | Cutting | Asked to answered |
|---|---|---|---|---|---|
| warm-up (waiting, then loading) | - | - | - | - | 62.2 s |
| first: 5 backgrounds, 6 props | 11 | 0 | 47.4 s | 1.82 s | 63.3 s |
| the same again | 0 | 11 | 1.3 s | 0.01 s | 9.7 s |
| second: 3 backgrounds, 6 props | 9 | 0 | 35.4 s | 1.67 s | 50.3 s |

- Loading: FLUX 12.2 s, SAM 3 3.1 s.
- Card memory with both models: at most 25.75 GB held (29.06 GB reserved) of 44.44 GB; 14.86 GB free afterwards.
- SAM 3 works on this image (`transformers` 5.22.1, torch 2.7.1). Its masks of the six first props are the same as the
  separate cutter's (torch 2.8.0): intersection over union 1.0 each.

## Separate cutter (L4) and cancelling

- Call A (six props): answered after 92.2 s, of which about 80 s waiting for a card; loading 5.0 s, cutting 6.4 s (first
  work of the container), at most 3.75 GB. The backend gives up after 45 s, so this call would have ended in paper cuts.
- Call B, spawned 2 s after A and cancelled 2 s later, while no container had started yet: **it ran** right after A and
  returned an answer. The cancel request was sent without an error.
- Call C, cancelled 3 s after spawning with no cutter container: no container for 150 s by the script and for about
  9 more minutes by hand. A container then started at 12:48:12, **12.6 minutes after the call**; the worker began the
  input and it ended after 1 s as `WORKER_CANCELLED`, before any model was loaded. The container was stopped by hand.
- Modal's reference says cancelling terminates a call's inputs and says nothing about queued ones. Why B ran and C did
  not is not known.

What it means: the bounded wait does its job (the video goes on). The cancel request does not stop a cutter container
from starting later, and in one of two tries it did not stop the work either. Such a late start costs the container's
start and at most 120 s of idle L4 time (a few US cents).

## The pictures (`sheet.png`, as cut by SAM; `used_in_video.png`, as the video would use them)

Ten of twelve look whole in the video's version. Two do not, and neither is changed here:

1. **Red flower: the stem is gone.** SAM's mask for "red flower" leaves it out. The backend's guard does not catch it (the
   mask keeps 91 % of the paper cut; below 80 % the paper cut is taken).
2. **Wooden fence: white between the rails.** SAM's mask is right (the gap is clear), but it keeps 76 % of the paper cut,
   so the guard throws it away and the paper cut, which keeps the enclosed white, is used.

## Cost

- Painter containers: stopped after 3.1 minutes by the clock (limit 10.5, approved ceiling 12).
- Billing report read at about 05:51 UTC, after the late container was stopped: L40S 2.5 minutes (USD 0.082), L4
  USD 0.035, all USD 0.157. The report can still rise for the current hour.

## Not shown

- Painting while the card is nearly full, and the release of SAM 3 that would follow: it did not happen.
- A whole video on these apps, and the app.
- 20 painted pictures and 12 props are a small sample for mask quality.
