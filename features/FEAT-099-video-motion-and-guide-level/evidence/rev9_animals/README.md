# FEAT-099 Rev 9, F5: painted animals (2026-11-28)

`rev9-animals.mp4`, made with `../rev9_animals.py`: one 5 s scene per painted animal through the product's
preparation and renderer, with the saved reading and part masks of the second batch. No GPU. `report.json` has the
numbers.

| Animal | Before Rev 9 (every route) | Now |
|---|---|---|
| dog | refused | walks, 4 legs, near and far legs together |
| horse | refused | walks, 4 legs |
| rabbit | refused | 3 legs found: legs stay still, the drawing hops |
| cat | refused | refused (`PART_BREAKS`): the ground line drawn under the cat ties the legs together; the drawing moves as a whole |

The bar of the plan is at least 3 of 4 moving **and the owner seeing no break**. By the engine's report 3 move (two
walk, one hops); **the owner has not judged them**. F5c (deforming the drawing as one mesh) was not built.

Recipe drawings with exact masks: 86 of 105 move (78 before). Legs 27 to 35; wheels 27, wings 15 and swimming 9 as
before. One drawing that moved before is now refused (goat, filled style).

The new leg check counts loose pieces on posed frames. It does not see a stroke that is stretched or doubled without
coming loose.
