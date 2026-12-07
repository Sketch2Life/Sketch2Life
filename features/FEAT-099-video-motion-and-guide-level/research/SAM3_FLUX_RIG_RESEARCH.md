# FEAT-099 research: SAM 3 for the cutting, FLUX for the background, rules for the movement (2026-11-28)

## 1. Question from the owner

Use SAM 3 to separate the drawing and FLUX to make the background, then put them together with animation. The owner has
been given access to SAM 3. Find a better plan for the separation and the animation.

Pages were read through a fetch helper and a search tool; figures are as those reported them. Nothing was run on a GPU.

## 2. What we already have

| Piece | Today | Where |
|---|---|---|
| Background painting | FLUX.3 klein, one 1280x768 crayon plate per scene | `scene_prepare_server.py` |
| Subject mask | SAM 2.1 small from a vision-model box | `sam_masks.py` |
| Part masks | none; the `layers` engine cuts with rectangles and ellipses | `layers/rig.py` |
| Movement | `layers` engine (CPU, not wired in): 22 of 35 synthetic drawings move a part, with exact boxes | `evidence/parts/` |

So the owner's outline is the shape of the current preparation step. The new parts are SAM 3, part masks and better
movement.

The preparation environment in `video_app.py` runs Python 3.12, torch 2.8.0 and transformers 5.22.1
(`locks/scene-prepare.txt`).

## 3. SAM 3

| Point | Finding | Source |
|---|---|---|
| Prompts | a short noun phrase, boxes marked positive or negative, or both; "concept" prompts return every matching instance. Points, boxes and masks for one instance go through the tracker model, described as a drop-in replacement for SAM 2 | [model page](https://huggingface.co/facebook/sam3), [docs](https://huggingface.co/docs/transformers/main/en/model_doc/sam3) |
| Many parts, one image | the image is encoded once (`get_vision_features`) and each text prompt reuses it | [docs](https://huggingface.co/docs/transformers/main/en/model_doc/sam3) |
| Fits our environment | transformers requires Python 3.11 or newer and torch 2.6 or newer (latest release); the SAM 3 pages exist since the version 5 release candidates. Our 5.22.1 should include it (not tried) | [PyPI](https://pypi.org/project/transformers/) |
| Size | 848M parameters; no official memory or single-image latency figure found | [repository](https://github.com/facebookresearch/sam3) |
| SAM 3.1 | released 2026-03-27; its changes are for video tracking; its checkpoints have no transformers integration | [release notes](https://github.com/facebookresearch/sam3/blob/main/RELEASE_SAM3p1.md), [page](https://huggingface.co/facebook/sam3.1) |
| Licence | SAM License: royalty-free, may modify and distribute with a copy of the licence, no commercial-use clause either way, trade-control and military limits, privacy law must be followed; no clause about children; gated | [licence](https://github.com/facebookresearch/sam3/blob/main/LICENSE) |
| Stated limits | weak zero-shot on fine-grained concepts outside its domain; short noun phrases only; adapts with a few labelled examples. No part benchmark, nothing on children's drawings, nothing on Vietnamese prompts | [paper, appendix B](https://arxiv.org/html/2511.16719v2) |

Evidence on drawings, none of it on children's drawings:

- On anime characters SAM 3 prompted with 19 part names often gave missing or overlapping regions and no sense of what
  hides what; its authors fine-tuned another segmenter instead ([See-through](https://arxiv.org/html/2602.03749v1)).
- On scene sketches, the text detector was the weak step; the SAM family carried over better but can miss boundaries.
  Fine-tuning the detector on 5,000 sketches raised its AP from 0.26 to 0.74
  ([InkLayer](https://arxiv.org/html/2502.09608); SAM 2 and 3 not tested there).

**Reading.** SAM 3 is worth testing for parts, because naming "leg" or "wheel" may need no box. It cannot be assumed to
work on crayon drawings; it has to be measured against the cheaper route we already have (vision-model box, then mask).

**What we have that others did not:** the 150 drawing recipes give unlimited drawings with exact part masks. That is a
ready scoring set, and later training data if zero-shot fails.

## 4. Background (FLUX.3 klein)

| Point | Finding | Source |
|---|---|---|
| Boxes | a box places and sizes an element but is not a hard mask; an edit may change pixels outside it | [model page](https://huggingface.co/black-forest-labs/flux-3-image-klein) |
| Masks, layers | no mask input and no transparent or layered output described | same |
| Memory and speed | publisher: 31 GB in BF16 at 1024x1024 on a B200 with the upsampler off; 16 steps | same, [announcement](https://bfl.ai/blog/flux-3-image-klein) |
| Licence | commercial output only under US$5M yearly revenue (see `LICENCE_CHECK.md`) | same |

What follows for us:

- A box can ask for the ground in the lower quarter and an empty middle, so the subject stands on the ground instead of
  floating over scenery. Soft guidance: the result still has to be checked.
- Depth (parallax): paint a plate, then let SAM 3 find "cloud", "tree", "bush" in it and move those layers separately;
  or keep a reviewed set of sky, ground and prop sprites per topic.
- A **reviewed background set per topic**, painted once, would need no painting per video and every picture would have
  been looked at before a family sees it. The subject of an adult's own topic can still be painted on demand.

## 5. Hidden areas

A part that moves uncovers what was behind it, and two things drawn over each other (a body line through a wheel) have to
be told apart.

| Way | Notes |
|---|---|
| Fill from the surrounding colour, on the CPU | enough for flat crayon fills; adds no model |
| Inpainting model on the hole only, pasted back through our mask | needed for textured areas; FLUX would need its output cut to the mask |
| [Qwen-Image-Layered](https://huggingface.co/Qwen/Qwen-Image-Layered) | Apache 2.0, splits an image into RGBA layers; 20B parameters, 50 steps in the example; layer contents cannot be directed; nothing stated on drawings or on completing hidden areas |
| See-through | fills hidden parts, trained for anime human characters only; weights' licence not read |

Any filled pixel is not the child's. It shows only where a part has moved away. The owner has to accept that.

## 6. Movement

| Way | Keeps the child's strokes | Same result every time | Notes |
|---|---|---|---|
| Rigid pieces (today's engine) | yes | yes | stubs and notches at joints; legs do not bend |
| **Mesh bending over part masks** | yes (pixels are warped) | yes | one mesh, weights from the masks: no seam, knees and tails bend |
| Video model (LTX) steered by the cut-out | redraws | no | the problem this feature started from |

- Meta's [Animated Drawings](https://github.com/facebookresearch/AnimatedDrawings) (MIT, archived 2025-09-03) bends a
  drawing as rigidly as possible from a mask and joint points. Its joint finder assumes a human figure; four-legged
  characters need a hand-written skeleton. Its bending method is reusable; its detector is not for us.
- Joints for animals can be asked from the vision model, as boxes are today, or derived from the mask's centre lines.
- With part masks: a two-segment leg with a knee, a tail that waves along its length, a head that nods, a body that
  squashes on landing, and slower parts that follow with a delay.
- A plain wheel still shows no turning. Dust and motion lines beside it can, without drawing on the child's picture.
- Mesh warping needs array arithmetic: NumPy in the video worker, changing decision D9 and D18.

## 7. Not known

- Part masks from SAM 3 on crayon drawings, by text or by box.
- Whether the vision model places joints well enough.
- GPU memory and time of SAM 3 beside FLUX on our card.
- Whether the account behind the Modal Hugging Face secret is the one that was given SAM 3 access.
