# FEAT-099 research: scene staging, and the faults of the first complete video (2026-11-28)

Owner's ask: fix the faults seen in the bee video; the subject may move as it does, but what is behind it must change
with the story ("the bee flies home" over the same picture is wrong); better perspective.

Method: reading the code, throwaway CPU scripts on the data already measured (no GPU, no product code changed), and
four web searches. Scripts and pictures: `../evidence/rev9_spikes/`.

## 1. Causes, read from the code

| Fault | Cause |
|---|---|
| Same background in every scene | `LayersScenePreparation` picks one place per drawing from how the subject moves (`layer_places.place_for`). The script's `setting_en`, written per scene for the video model, is never read by the `layers` engine |
| No sense of depth or distance | the subject is placed once (`_home`) at one size; movement is a few dozen pixels around it; every scene is the same camera |
| Leg numbers jump (4 between 2 and 3) | pieces are numbered in the order of the cleaned masks, which are sorted by depth and area, not by place |
| Numbers sit on the legs | a number is drawn on the top edge of its piece's box |
| One big ring for most of a scene | a `name` event lasts until the next event or the end of the scene, and its ring with it |
| About 5 s of silence a scene | scenes are 10 s and only ever lengthened for the voice, never shortened |
| Zoom cuts other parts | the camera zooms 1.3 times on the explained part with no regard for the rest |
| Painted dog, cat, horse, rabbit stay still | see section 2 |

## 2. Painted four-legged animals

Measured on the four painted animals with the stored masks.

- SAM 3 by name returns repeated or merged leg masks (5 or 6 "legs").
- The box routes return four clean legs, then fail `PART_CUT_THROUGH`: the thick outline beside the legs belongs to no
  mask, and large unclaimed strokes (2,000 to 60,000 pixels) touch the legs (`legs_refused.png`).
- Giving every outline stroke to the nearest part, grown along the ink (`snap.py.txt`, reach 40), removes most
  "cut through" refusals, which turn into `PART_COMES_OFF`.
- With that check loosened from 4.5 to 60 pixels (box masks of SAM 3), dog and horse walk
  (`walk_dog_horse_loosened.png`, five sampled frames each): the horse looks right apart from small specks; the dog
  shows a small break where a near and a far leg overlap. The cat is still refused (cut through), the rabbit has three
  legs. The wide run timed out before the last two drawings (bee, dragonfly).

So the checks are stricter than the picture needs in some cases, but loosening them blindly would let real breaks
through. A check on what is actually seen in the posed frames is needed.

Another way, not tried: deform the whole silhouette as one mesh instead of cutting layers, so that nothing can come
apart. Smith et al. animate children's figure drawings this way (a triangle mesh from the mask, as-rigid-as-possible
deformation); Meta's Animated Drawings repository is reported to carry a four-legged extension, which was not read.

## 3. Staging spike

`staging_bee.png`: the same bee and the same draft pictures, each scene with its own view (wide, close with a soft
background, near flowers, a travelling view, a near and a far bee, evening light with the bee shrinking towards a
hive). Made by `staging_spike.py.txt` on the CPU. The hive and branch are crude shapes drawn by code, standing in for
painted ones; the dashed paths are only to show the movement. By eye the scenes read as different moments of one story;
this is the builder's view, not the owner's.

What it needs: a place, a light, things the story names, a camera distance and a goal for the movement, per scene.

## 4. Where scene pictures could come from

| | A. Reviewed library, composed per scene | B. Painted live per scene | C. Library first, live when nothing fits |
|---|---|---|---|
| Follows the story | within the places and things in the library | any setting the writer describes | both |
| Seen by a person before a child | yes, every picture (D26) | no | only the library part |
| Risk | a story names something we lack | animals, people or text painted in (seen with the video model, FEAT-094) | as B for the live part |
| GPU per video | none | about 2 to 3 L40S minutes with a cold start (estimate) | sometimes |
| GPU once | about 5 L40S minutes for about 30 more pictures (estimate from 14 in about 2) | none | as A |

Recommended: A, with the writer limited to what the library holds, so a story cannot name what cannot be shown.

## 5. Outside findings used

- Signalling (cueing what matters) has a small to medium positive effect on learning in meta-analyses, with mixed
  single studies; keep one cue at a time and remove it when the sentence ends.
  <https://rex.libraries.wsu.edu/esploro/outputs/journalArticle/A-meta-analysis-of-signaling-principle-in/99900601052901842>
- Counting teaching: one object gets one number, in step with the spoken word; lining up left to right is a teaching
  tip, not a tested result. <https://www.easternct.edu/center-for-early-childhood-education/supporting-mathematical-development/one-to-one-correspondence.html>
  <https://www.classace.io/tutor/counting-6-and-7-objects-in-a-row>
- Children's drawing animation with a deformable mesh: <https://arxiv.org/pdf/2303.12741>
- Depth from one picture, to split a painting into layers later: Depth Anything V2 **Small** is Apache-2.0, the larger
  ones are non-commercial. <https://huggingface.co/depth-anything/Depth-Anything-V2-Small/blob/main/README.md> Not
  needed for the first version.
- Transparent cut-outs from a FLUX klein family model exist as a community add-on whose licence is partly unclear or
  non-commercial: <https://huggingface.co/trmz/flux2-klein-alpha>. Not used: painting a thing on plain paper and
  cutting it with our own `paper_mask` already separated all twelve painted drawings.

## 6. Not known

- Whether the pinned image model can repaint one place in another light or distance from a reference picture.
- Whether the story writer keeps to a closed list of places, things and movements without losing story quality.
- How legs look with the fixes on real children's drawings.
