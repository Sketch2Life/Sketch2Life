# FEAT-101: prompt and reader fixes, checked on stored real answers (2026-11-29)

Plan: `../../plan/STABLE_OUTPUT.md`. No GPU, no deploy, no commit. **The new writer prompt has not met a model.**
Script: `replay.py`; its output: `replay.txt`; the pictures: `cuts_before_now.png` (each prop before, then now).

## Acceptance

| # | Check | Result |
|---|---|---|
| 1 | no story sentence about the picture in the 12 real stories | pass: 24 of 169 story sentences dropped; the 2 left that match a wider search speak of scenery ("khung cảnh") |
| 2 | "bay về phía" is not going home; "bay về tổ" still is | pass |
| 3 | no scenery prop survives, named objects do | pass: 10 scenery props dropped, none left |
| 4 | no prop repeats its background | pass by test; with the 10 above, 37 of the 51 stored props are dropped now |
| 5 | flower keeps its stem, fence gap clear, no other cut loses | pass: stem back (+9.8 % pixels), gap clear (-20.3 %), the other ten gain 2 to 8 % at their edges and keep their size |
| 6 | the writer's prompt says the new rules | pass by test |
| 7 | no new test failure | pass: worker 842 passed, 5 skipped; backend unit 10863 passed, 72 failed, 4 errors; contract 2373 passed, 57 failed, 1 error; the same failing tests as before |
| 8 | about 10 new stories with their pictures and cuts on the models | **not run**, needs approval |

## Found while checking

The first version of the new cut also took specks far from the thing, which made props appear smaller in a scene. A test
reproduces it; now only drawn pixels joined to the named mask are taken. A cut takes about 0.9 s of the video worker's
CPU (0.6 s before), measured while other tests ran.

## What this does not show

- What the writer does with the new rules: whether stories stay sensible, how often a scene is written again for
  talking about the picture, and how many props it still lists. Most dropped props of the old stories repeated their
  background; unless the writer now keeps them apart, videos will show fewer props.
- The word list catches the wording seen; other ways of speaking about the picture can pass.
- The cut rule is checked on 12 props of one painting model.
- No knowledge in the video, the label over a prop and the still wings are unchanged.
