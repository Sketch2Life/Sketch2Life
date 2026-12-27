# Amendment 7: close-up pictures and rings (2026-12-16)

## Quality check of the 125 pictures (looked at all, contact sheets per topic)

Good: one consistent crayon style, no text or logos, friendly faces, clean white-ish paper, nothing frightening. Counts match the packs
exactly (cat 8, dog 7, chicken 7, elephant 8, fish 6, car 5, bicycle 6, boat 6, train 6, airplane 7, chef 7, doctor 7, firefighter 7,
police 7, teacher 6), so step N = picture N.

Weak (not fixed, the owner decides whether to regenerate):
- The animal or person changes between steps: elephant 01-05 blue but 06 grey; fish 06 is a clown fish, 01-05 a goldfish; dog and cat
  patterns differ between close-ups; chicken 01 vs 05 differ.
- Police 01 wears a green (Vietnamese public-security) uniform, 02-07 a blue cap-and-badge uniform; firefighter 01 has a yellow helmet,
  the rest red; teacher 01 and 05 are different faces from 02-04 and 06.
- Tight crops with no context: cat 01 loses the top of the head; cat 07, dog 06-07, elephant 07-08, airplane 04-05, bicycle 05, boat 05,
  train 04 show a fragment; fine as "the part" but a child may not tell what animal it is.
- Doctor and teacher look like adults (as the owner wanted); the doctor and teacher action pictures have a lot of detail.

## Result

- Backend: 103 tests pass (guide packs, customisation, authoring, drawing, router, audio). Earlier runs of the router tests were
  skipped on this machine (no sqlalchemy/redis); they ran now and found a real bug in amendment 6 (auto-draft strokes have up to 72
  points, the limit was 25): limit raised to 80.
- Web: guide tests pass, `tsc` clean. Mobile: the pure ring rules pass the same cases as the web (run through the web test runner);
  `AnnotatedPhoto` type-checks in the staging-test tree. Not built or run on a phone.
- Browser (localhost:5173, teacher account): gallery hover; the cat guide shows the new close-ups; two rings drawn on the cat head
  (orange, then pink) played as: first ring only, second ring only, none. The test guide was deleted afterwards.
