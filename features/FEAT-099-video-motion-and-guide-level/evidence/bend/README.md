# FEAT-099 Rev 8 P3: bending rig on synthetic drawings (CPU only, 2026-11-28)

Made by `../bend_demo.py`: the 35 recipe drawings that have moving parts, in three styles (outline, wobbly, filled),
each given its **true part masks**. This measures cleaning, filling and bending, not how well any model finds parts.

| Check | Result |
|---|---|
| Drawings that move a part | 78 of 105 (74%; the plan asks at least 70%, boxes alone gave 66, 63%) |
| Refused: front view, no walking direction | 12 |
| Refused: a part would come off | 12 |
| Refused: a part would be cut through | 3 |
| Sampled frames compared with the drawings (`contact_sheet.png`, 26 filled drawings, 5 moments) | no hole or doubled stroke seen; the white gaps at the duck's neck, the firefly's and the dragon's wings are in the drawings themselves |

Not shown: masks from a model (needs the GPU batch of `../../plan/GPU_BATCH_P1.md`), painted or real drawings, and
the other two styles frame by frame.
