# FEAT-099: the GPU batch still open from S7 (not run, not approved)

## What it answers

Everything in `evidence/parts/` uses exact part boxes. Unknown: on a drawing that was not made from a recipe, can the
vision model box the body, head, legs, wheels, tail and wings well enough for the checks to pass, and is the SAM 2.1
subject mask good enough?

## Needed before it can run (no GPU)

1. A worker request that asks the vision model for part boxes with fixed choices (family, part name, box on the 0 to 20
   grid already used for subjects, facing). The deployed worker boxes subjects only.
2. A box-prompted SAM 2.1 subject mask for the same drawing (`sam_masks.masks_for_boxes` exists).
3. A script that runs both over the set, saves masks and boxes as test fixtures, and reports pass or the reason per
   drawing with the same gates as the engine.

The first item is the preparation output of S8; building it for this batch is the start of S8.

## The batch

| Item | Value |
|---|---|
| Drawings | 12 synthetic drawings that were not made from the recipes (4 four-legged, 2 birds, 2 fish, 2 vehicles, 2 winged); no real child's drawing |
| Calls per drawing | one vision request, one mask request |
| GPU | L40S for the vision model; SAM 2.1 small on L40S, L4 or A10 |
| Estimate | about 4 to 8 L40S minutes (from Rev 4; not measured), stop at 10 |
| Output | per drawing: boxes, mask, which parts pass; a contact sheet |

The 12 drawings do not exist yet in this form; where they come from has to be settled when the batch is asked for.
