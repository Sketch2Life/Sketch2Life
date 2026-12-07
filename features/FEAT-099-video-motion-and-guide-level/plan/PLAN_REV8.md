# FEAT-099 plan, revision 8: SAM 3 part masks, a bending rig and a layered background

**Status: AWAITING_APPROVAL (2026-11-28). Nothing here is built.**

Builds on Rev 4 to 7 and the S7 engine. Research: `../research/SAM3_FLUX_RIG_RESEARCH.md`. The SRS amendment of Rev 3
section 1 is still needed before the engine becomes the video path.

## 1. Flow

| Step | Runs on | Does |
|---|---|---|
| 1 Read | GPU, as today | vision model: subject, family, facing, and now joint points and part boxes from fixed choices |
| 2 Cut | GPU | SAM 3: subject mask and part masks, image encoded once |
| 3 Clean | CPU | keep drawn pixels, give each pixel one owner and an order, fill what is hidden behind moving parts |
| 4 Background | reviewed set; GPU only when none fits | ground at a known height, 2 to 3 depth layers |
| 5 Rig and check | CPU | mesh and skeleton per family; gates; a still per scene for the adult |
| 6 Render | CPU | movement library, camera, effects, labels, voice, assembly |

No video model is loaded.

## 2. Choosing the cutting route (measure first)

| Route | How | Cost |
|---|---|---|
| A | SAM 3 text prompt per part ("leg", "wheel", "wing", "tail", "head", "body") on the subject crop | one image encoding |
| B | vision-model part box, then SAM 3 box prompt | one vision call more |
| B0 | the same box with SAM 2.1 (what we have) | baseline |
| C | A and B together: accept where they agree, else ask the vision model to judge the overlay | both |
| D | fine-tune on drawings made from the recipes | only if A to C miss the bar; a plan of its own |

**Scoring set.**

- 35 recipe drawings with moving parts, three style variants each (colour, wobble, fill): exact part masks, so overlap
  is computed automatically.
- 12 drawings painted by FLUX as "a child's crayon drawing of ..." (no real child's drawing): no exact masks; judged by
  the engine's gates and by the owner on a contact sheet.

**Bar to pass.** On the recipe set: mean part overlap (IoU) at least 0.60 and at least 70% of drawings with every needed
part found. On the painted set: at least 7 of 12 move a part with no broken picture. The best route under the bar wins;
if B0 is as good as A and B, SAM 3 is not adopted.

## 3. Work packages

| # | Package | GPU | Done when |
|---|---|---|---|
| P0 | Scoring set, scorer, SAM 3 worker function and part-box request, offline tests with fake models | 0 | tests pass; scorer gives 1.0 on the true masks |
| **P1** | **The measuring batch** (ask first) | about 10 to 15 L40S min, cap 20 | table per route: overlap, parts found, gate passes, memory, seconds |
| **G1** | **The owner picks the route** from the table and sheet | 0 | |
| P2 | Mask cleaning, hidden-area fill, ownership and order | 0 | wheels crossed by a body line separate on the test drawings |
| P3 | Bending rig (mesh weights from masks, skeleton per family) replacing rigid pieces; knee, tail wave, nod, squash | 0 | no hole or doubled stroke at any pose; planted feet move at most 1 px a frame; same input, same frames |
| P4 | Background set per topic with ground line and depth layers; contact shadow and ground strip in front of the feet | about 15 L40S min, once | every picture reviewed; the subject stands on the ground in every scene |
| **T1** | **The owner watches** the 12 painted drawings with background and movement | 0 | owner's yes |
| P5 | Preparation outputs, engine switch, review stills in the app (S8) | 0 | `layers` selectable, `ltx` default until accepted |
| T2 | One video through the app | about 4 L40S min | video request to ready at most 2.5 minutes |

The GPU figures are estimates; none is measured.

## 4. Needed from the owner

1. Say yes to P0 and P1 (P1 is asked again with the final batch before it runs).
2. Check that the Hugging Face token stored in Modal belongs to the account given SAM 3 access. The owner sets it; it is
   not read or shared in chat.
3. Accept that hidden areas behind moving parts are filled in, not drawn by the child.
4. Background: a reviewed set per topic (recommended) or painting for every video as today.

## 5. Acceptance

1. The route is chosen from measured numbers (section 2), not from the model's name.
2. At least 70% of the recipe drawings with parts move them, against 63% today with exact rectangles; on painted drawings
   at least 7 of 12.
3. No frame shows a hole, a doubled stroke or a part left behind; every failure falls back to moving the whole subject.
4. The owner accepts the clips at T1.
5. GPU time per product video at most 2.5 L40S minutes, measured at T2.
6. `ltx` stays selectable; existing tests show no new failure.

## 6. Risks

- SAM 3 may do poorly on thin crayon lines; then B0 or route D.
- The vision model may place joints badly; legs then stay straight or still.
- Filling hidden areas may look wrong on textured colouring.
- SAM 3 is larger than SAM 2.1; memory beside FLUX is untested.
- Mesh warping adds NumPy to the video worker.
- The SRS amendment may be refused; then none of this becomes the video path.
