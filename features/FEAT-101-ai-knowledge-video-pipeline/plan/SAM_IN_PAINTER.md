# Cut props inside the painting worker, and never wait long for a cutter (2026-11-29)

Options A and C of `../research/SAM_SPEED.md`. Offline only: no GPU, no deploy, no commit.

## A. The painting worker cuts what it painted

- `paint-video-pictures` cuts every prop with SAM 3, by its name, right after painting, on the same L40S. It answers
  `cuts` beside `pictures`, one entry per picture: nothing (not cut: a background, or SAM 3 not usable), or a mask, or
  "looked and found nothing".
- SAM 3 is loaded from the pinned revision already in the model volume, on the warm-up or at the first prop. A mask is
  kept beside its picture for the same two hours.
- Painting never fails because of the cut. If painting runs out of GPU memory while SAM 3 is loaded, SAM 3 is released
  and the painting is tried once more.
- The backend uses the painter's mask. "Found nothing" goes to the paper cut at once. "Not cut" (an older worker, or SAM 3
  not usable there) goes to the separate cutting worker.
- The separate cutter is no longer warmed for props: the warm-up added earlier today and its 300 s idle time are removed.

## C. A bounded wait

- The separate prop cutter waits at most 45 s, the moving-part cutter at most 90 s. A call given up on is cancelled.
- Without an answer a prop is cut by its paper, and a subject moves whole.

## Accepted when (offline)

| # | Check |
|---|---|
| 1 | a prop comes back with a mask, a background without; a kept mask is not computed again |
| 2 | with SAM 3 unusable or failing, the pictures still come back and the entry says "not cut" |
| 3 | an out-of-memory error while painting releases SAM 3 and paints once more |
| 4 | the painter app carries the SAM 3 modules, the same pinned revision, and loads it on the warm-up |
| 5 | with painter masks, no call goes to the separate cutter |
| 6 | "not cut" asks the separate cutter only for those props; its failure leaves the others' masks in place |
| 7 | a cutter that does not answer in time is cancelled once, and the video goes on |
| 8 | the composed studio uses the painter's masks with the separate cutter behind them |

## Not shown offline

Painter and SAM 3 together on one L40S (peak memory, seconds per prop, `transformers` 5.22.1 with torch 2.7.1), and
whether cancelling stops a call that is still queued. Both need one GPU sitting.

## The GPU measurement (approved 2026-11-29)

The painter answers `measured` (seconds of painting and cutting, props looked at, masks, card memory) and prints it.
One script, `../evidence/sam_in_painter/measure.py`, first run offline with stand-ins:

1. Painter: warm-up; 11 made-up pictures (5 backgrounds, 6 props); the same again (kept); 9 new ones (3 backgrounds,
   6 props). The backend's own painter and cutter classes read the answers. Then its containers are stopped.
2. Separate cutter (L4): the first 6 props as one call, a second call cancelled while the first runs; then, with no
   cutter container running, a third call cancelled while queued.

Limits: the painter containers are stopped after 10.5 minutes of running at the latest (ceiling 12 L40S minutes).

| # | Passed when |
|---|---|
| G1 | both apps deploy, and the painter image builds |
| G2 | SAM 3 loads on the painting worker and gives a mask for at least 5 of 6 props in both new requests |
| G3 | no out-of-memory and no release of SAM 3; the card's peak and free memory are recorded |
| G4 | the backend asks the separate cutter for nothing when the painter answered cuts |
| G5 | cutting adds under 3 s per prop after the first request; seconds are recorded |
| G6 | the two cancelled calls start no work on the cutter (read from its worker events) |
| G7 | all containers stopped; minutes read from the billing report |
