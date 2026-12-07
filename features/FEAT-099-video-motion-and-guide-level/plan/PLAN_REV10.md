# FEAT-099 Rev 10: the bee faces its way, and antennae are antennae (2026-11-28)

From the owner's view of `evidence/full_video/rev9-bee.mp4`: the bee flies backwards; it is said to have 6 legs when
the drawing has 4 legs and 2 antennae; the antennae are not named or taught.

## Causes found

| Fault | Cause |
|---|---|
| Flies backwards | the reading kept for the video says `facing: front` (the same drawing read in the batch says `left`); the engine then moves a subject to the right, and this bee's head is on the left |
| 6 legs | the part lists have no antenna, so reading and cutting call both antennae legs |
| 6 legs (words) | the script written by hand for the video says six: it was counted wrongly from the drawing, and agreed with the wrong cut, so the count check passed |
| Antennae not taught | no part name for them anywhere; the bee card (a draft) has no fact on them |

## Changes

1. `râu` (antenna) becomes a part the engine and the workers know. The workers need a deploy for it (not run here).
2. Until a model names them: among the "legs" of a subject known to carry antennae, one or two pieces that stick out on
   one side and do not reach down to the bottom of the body, while at least two other legs do, are its antennae.
3. Antennae show where the head is: the subject faces that way, whatever the reading said. Without antennae, a
   reading of `front` is replaced by the side of the head when one was found.
4. The bee card (draft, unapproved) gets a fact on antennae.
5. The video script says what the drawing shows (4 legs; real bees have 6) and teaches the 2 antennae. Its new
   sentences are spoken by the CPU narration function on `dev` (no GPU).

6. Found while checking frames: two numbers in a row under the drawing both pointed at the lower antenna. Pieces that
   lie one over another at one side are numbered in a column beside the drawing, each line ending on its own piece.

## Acceptance

1. In the new bee video the antennae lead in every scene in which the bee goes somewhere, and the hive it goes home to
   is on that side.
2. The legs are counted as 4; no number is on an antenna.
3. The antennae are named `râu` and counted as 2 in their own scene.
4. A dog lifting a leg, a crab with legs on both sides and any subject not known to carry antennae are unchanged.
5. Recipe drawings that move do not become fewer (86 of 105); tests of the changed code pass.

## Not covered

Deploys, GPU runs, approving the card or any picture, commits and pushes.
