# Part-cutting routes on synthetic drawings

Bar (plan Rev 8): mean overlap at least 0.60, every needed part on at least 70% of the recipe drawings, at least 7 of 12 painted drawings moving a part.

| Route | Score from | Overlap | All parts | Engine ok | Passes | Errors | s |
|---|---|---|---|---|---|---|---|
| sam3_text | 0.1 | 0.81 | 64% | 16/36 | no | 0 | 1.62 |
| sam3_text | 0.2 | 0.75 | 53% | 18/36 | no | 0 | 1.62 |
| sam3_text | 0.3 | 0.66 | 39% | 16/36 | no | 0 | 1.62 |
| sam3_text | 0.4 | 0.63 | 33% | 14/36 | no | 0 | 1.62 |
| sam3_text | 0.5 | 0.58 | 22% | 13/36 | no | 0 | 1.62 |
| sam3_box | - | 0.85 | 69% | 25/36 | no | 0 | 0.80 |
| sam2_box | - | 0.86 | 69% | 22/36 | no | 0 | 0.11 |
| vlm_box | - | 0.80 | 83% | 24/36 | yes | 0 | 0.00 |
| agree | 0.1 | 0.50 | 22% | 9/36 | no | 0 | 2.43 |
| agree | 0.2 | 0.47 | 19% | 8/36 | no | 0 | 2.43 |
| agree | 0.3 | 0.46 | 17% | 7/36 | no | 0 | 2.43 |
| agree | 0.4 | 0.45 | 17% | 7/36 | no | 0 | 2.43 |
| agree | 0.5 | 0.41 | 11% | 5/36 | no | 0 | 2.43 |

Painted drawings:

| Route | Score from | Engine ok | Refused for |
|---|---|---|---|
| sam3_text | 0.1 | 5/12 | LEG_COUNT 4, PART_COMES_OFF 1, PART_CUT_THROUGH 2 |
| sam3_text | 0.2 | 6/12 | LEG_COUNT 4, PART_CUT_THROUGH 2 |
| sam3_text | 0.3 | 6/12 | LEG_COUNT 4, PART_CUT_THROUGH 2 |
| sam3_text | 0.4 | 6/12 | LEG_COUNT 2, PART_COMES_OFF 1, PART_CUT_THROUGH 3 |
| sam3_text | 0.5 | 3/12 | LEG_COUNT 1, PART_CUT_THROUGH 8 |
| sam3_box | - | 3/12 | LEG_COUNT 1, PART_COMES_OFF 2, PART_CUT_THROUGH 6 |
| sam2_box | - | 4/12 | LEG_COUNT 1, PART_COMES_OFF 1, PART_CUT_THROUGH 6 |
| vlm_box | - | 4/12 | LEG_COUNT 1, PART_COMES_OFF 6, WHEEL_HOLDS_OTHER_LINES 1 |
| agree | 0.1 | 3/12 | NO_FACING 2, PART_COMES_OFF 1, PART_CUT_THROUGH 6 |
| agree | 0.2 | 3/12 | NO_FACING 2, PART_COMES_OFF 1, PART_CUT_THROUGH 6 |
| agree | 0.3 | 3/12 | NO_FACING 2, PART_COMES_OFF 1, PART_CUT_THROUGH 6 |
| agree | 0.4 | 3/12 | NO_FACING 2, PART_COMES_OFF 1, PART_CUT_THROUGH 6 |
| agree | 0.5 | 3/12 | NO_FACING 2, PART_CUT_THROUGH 7 |

Reading: {"drawings": 48, "family_right": 48, "facing_checked": 12, "facing_right": 12, "errors": 0}
