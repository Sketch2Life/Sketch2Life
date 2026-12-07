# FEAT-099 Rev 10: the bee flies head first, 4 legs and 2 antennae (2026-11-28)

`rev10-bee.mp4` (`.vtt` captions, `.json` per-scene report), made with `../rev10_video.py`. **No GPU call.** The new
sentences of scenes 3 to 5 were spoken by the CPU narration function on `dev` and are kept in `voice/`.

Real and stand-in parts are those of `rev9-bee.README.md`: painted drawing, script written by hand, unapproved draft
pictures, kept part reading, saved part masks.

## Against `rev9-bee.mp4`

| | Rev 9 | Rev 10 |
|---|---|---|
| Direction | flies tail first | the antennae lead; the hive it goes home to is on that side |
| Parts cut | 6 legs, 2 wings, body | 4 legs, 2 antennae, 2 wings, body |
| Antennae | not named | scene 3: label `râu`, counted 1 and 2, what they are for |
| Legs | "six legs", counted from a wrong cut and a wrong script | "your picture shows four legs; real bees have six", counted 1 to 4 |
| Numbers on the antennae | | in a column beside the head, each line ending at the tip of its own antenna |

| Scene | Words | Shown |
|---|---|---|
| 1 | meet the bee | the bee comes in |
| 2 | two wings | counted over the wings |
| 3 | two antennae, smell and touch | close view, counted beside the head |
| 4 | four legs drawn, six on real bees | counted under the legs |
| 5 | flower to flower; helps flowers | crossing the garden, head first |
| 6 | evening, flies home | to the hive on the left |

41.5 s, technical check passed (`VIDEO_VISION_CHECKS_PENDING`).

## Seen in sampled frames (not watched with sound by the builder)

- The first frames of Rev 10 showed both antenna numbers pointing at the lower antenna; fixed and made again.
- The leg lines end at the lower edge of each leg's box, near the leg and not exactly on its foot.
- The antennae are short strokes close together: on a small screen they are the hardest part to make out.
- What was listed for Rev 9 (one garden picture, drawn hive and flower) is unchanged.

## What is not covered

The model that reads and cuts the parts still calls antennae legs: the rule that renames them works in this engine,
and the workers learn the part name only after a deploy (`../../plan/GPU_BATCH_REV9.md`, B).

## Run again

```
python features/FEAT-099-video-motion-and-guide-level/evidence/rev10_video.py
```
