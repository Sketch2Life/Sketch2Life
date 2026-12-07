# FEAT-099: GPU batch P1 (approved and run 2026-11-28, partly)

Replaces `GPU_BATCH_S7.md`: the part reading and the cutting worker it asked for now exist.

**Run on 2026-11-28** after the owner's yes: steps 1 to 4, 7 and 8 in full, step 5 on 15 drawings only (the boxes were
unusable), step 6 for SAM 3 by name only. Results, cost and what is open: `../evidence/parts_bench/README.md`. A second
batch the same day read 48 drawings with the new box form and cut them by box.

## What it answers

1. Which route cuts the parts of a drawing well enough: SAM 3 by name, SAM 3 by box, SAM 2.1 by box, the vision
   model's boxes alone, or two that agree (Rev 8 section 2). SAM 3 is adopted only if it beats SAM 2.1.
2. How often the vision model names the right body type and facing.
3. Whether FLUX paints usable scenery for the seven places (meadow, road, garden, water, sky, night, room).

All inputs are synthetic: recipe drawings made by code and pictures painted from fixed words. No child's drawing.

## Before it can run (owner)

- The Modal secret `huggingface-secret` in `dev` holds `HF_TOKEN` of the Hugging Face account that was given SAM 3
  access. The owner sets or checks it; it is never read or shared in chat.

## Steps, from the repository root

| # | Step | Command | GPU | Cap |
|---|---|---|---|---|
| 1 | Deploy the cutting app | `modal deploy --env=dev deployment/modal/srs_v23/part_segment_app.py` | none | |
| 2 | Download SAM 3 at the pinned revision into the model volume | `modal run --env=dev deployment/modal/srs_v23/part_segment_app.py::download_sam3_checkpoint` | none (CPU) | 30 min timeout |
| 3 | Deploy the two changed apps | `modal deploy --env=dev deployment/modal/srs_v23/language_audio_app.py` and `.../flux_image_app.py` | none | |
| 4 | Paint the 12 test drawings | `parts_bench.py paint` | L40S | 15 min timeout, one load |
| 5 | Read parts: 105 recipe drawings and the 12 painted | `parts_bench.py read` | L40S | stop at 15 min |
| 6 | Cut: three SAM routes over the same crops | `parts_bench.py cut` | L4 | 20 min per call, calls of 40 drawings |
| 7 | Score | `parts_bench.py score` | none | |
| 8 | Paint the background set (7 places, 2 each) | `backgrounds.py paint`, then `backgrounds.py sheet` | L40S | 15 min timeout, one load |

`parts_bench.py` and `backgrounds.py` are in `features/FEAT-099-video-motion-and-guide-level/evidence/`.

Step 3 puts the code of this branch on the shared `dev` apps, including the earlier FEAT-099 changes in them, not
only the new functions. The `video.parts.read` entry in `workloads.json` stays `enabled: false`.

## Cost

Estimates from Rev 8, none measured: steps 4 to 6 about 10 to 15 L40S minutes (cap 20); step 8 at most 15. Steps 5
and 6 keep what they already have, so a stopped run can be continued. Step 5 is the uncertain one (117 calls, one at a
time): the time per call is printed, and after the first ten the total is projected and the owner told if it will pass
the cap. `--subjects` limits steps 5 to 7 to some drawings.

## Output and what follows

- `evidence/parts_bench/REPORT.md`, `report.json`, contact sheets: per route the overlap, parts found, engine passes,
  errors, seconds and GPU memory.
- `assets/generated/backgrounds/review_sheet.png`: drafts only. A picture enters the product only after the owner's yes
  to that picture (`backgrounds.py approve <id> --by owner`).
- **G1:** the owner picks the route from the table and sheets; until then the app keeps `ltx` and the part route `off`.
- **T1:** the owner watches the 12 painted drawings moving on their backgrounds.
