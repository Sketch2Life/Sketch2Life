# FEAT-099 S7: parts that move on their own (2026-11-28, CPU only)

Made by `../parts_demo.py`: `report.json`, `contact_sheet.png` (four moments of each drawing that passes) and
`moving.mp4` (those drawings one after another, 5 s each, silent, 960x540).

The drawings are generated from the app's drawing recipes, so **every part box is exact**. This measures the cutting and
the movement, not how well parts are found on a real drawing.

| Family | Pass | Why the others stay still |
|---|---|---|
| Legs (walk) | 11 of 16 | 5 front views: nothing says which way they face (cat, owl, rabbit, sparrow, peacock) |
| Wheels (roll) | 4 of 9 | 5 have the body or the frame showing through a wheel (ambulance, bicycle, bus, car, truck) |
| Swim (tail, fins) | 3 of 4 | whale: its tail box counts as part of the body |
| Wings (flap) | 4 of 6 | dragon and fairy: something would come loose at the joint |
| **All** | **22 of 35 (63%)** | Rev 4 asks for at least half of the drawings with parts |

"Pass" means at least one part moves. Not every part of a passing drawing does:

| Drawing | Parts moving |
|---|---|
| fish | 2 of 3 |
| dolphin | 1 of 3 |
| seahorse | 1 of 2 |
| scooter, tractor | 1 of 2 wheels |
| train | 2 of 3 wheels |

## Seen on the pictures

- Walking legs stay joined to the body, and a standing foot stays where it is (tested on rendered frames).
- A turning wheel that passes the check is a plain circle, so **its turning is hardly visible**. The movement a viewer
  sees on vehicles is still the whole drawing travelling.
- At the furthest point of a wing beat, a short doubled stroke shows where the wing joins (butterfly, bee, firefly).
- Walks are slow and short: about 40 to 120 pixels in 5 s at 960 wide, because the legs are short.

## Two faults found on the first sheet, fixed with tests

1. The edge of a car body turned with the wheels (the first wheel check passed it).
2. A fairy's wand folded together with a wing; tail and wing joints opened a gap.
