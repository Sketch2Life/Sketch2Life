# Part-cutting routes on synthetic drawings

Bar (plan Rev 8): mean overlap at least 0.60, every needed part on at least 70% of the recipe drawings, at least 7 of 12 painted drawings moving a part.

| Route | Score from | Overlap | All parts | Engine ok | Passes | Errors | s |
|---|---|---|---|---|---|---|---|
| sam3_text | 0.1 | 0.80 | 58% | 37/105 | no | 0 | 1.62 |
| sam3_text | 0.2 | 0.76 | 51% | 42/105 | no | 0 | 1.62 |
| sam3_text | 0.3 | 0.65 | 35% | 36/105 | no | 0 | 1.62 |
| sam3_text | 0.4 | 0.62 | 27% | 31/105 | no | 0 | 1.62 |
| sam3_text | 0.5 | 0.57 | 21% | 28/105 | no | 0 | 1.62 |

Painted drawings:

| Route | Score from | Engine ok | Refused for |
|---|---|---|---|
| sam3_text | 0.1 | 5/12 | LEG_COUNT 4, PART_COMES_OFF 1, PART_CUT_THROUGH 2 |
| sam3_text | 0.2 | 6/12 | LEG_COUNT 4, PART_CUT_THROUGH 2 |
| sam3_text | 0.3 | 6/12 | LEG_COUNT 4, PART_CUT_THROUGH 2 |
| sam3_text | 0.4 | 6/12 | LEG_COUNT 2, PART_COMES_OFF 1, PART_CUT_THROUGH 3 |
| sam3_text | 0.5 | 3/12 | LEG_COUNT 1, PART_CUT_THROUGH 8 |

Reading: {"drawings": 0, "family_right": 0, "facing_checked": 0, "facing_right": 0, "errors": 0}
