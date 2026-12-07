# FEAT-101: cut inside the painter and a bounded wait, checked offline (2026-11-29)

Plan: `../plan/SAM_IN_PAINTER.md`. No GPU, no deploy, no commit.

## What changed

- `paint-video-pictures` cuts every prop with SAM 3 after painting and answers `cuts` beside `pictures`. Its image adds
  the SAM 3 modules and `numpy`; SAM 3 loads on the warm-up or at the first prop, from the pinned files in the model
  volume.
- The backend uses those masks (`PaintedCutter`). The separate cutter is asked only for what the painter did not cut.
- The separate prop cutter is waited for 45 s, the part cutter 90 s (600 s before). A call left without an answer is
  cancelled.
- The cutter's warm-up of earlier today and its 300 s idle time are removed.

## Acceptance

| # | Check | Test | Result |
|---|---|---|---|
| 1 | prop with a mask, background without, kept mask not computed again | `test_video_pictures.py` | pass |
| 2 | SAM 3 unusable or failing: pictures still come back, "not cut" | `test_video_pictures.py` | pass |
| 3 | out of memory while painting: SAM 3 released, painted once more | `test_video_pictures.py` | pass (a made-up error, not a full card) |
| 4 | the app carries the modules and the same revision, and loads on the warm-up | `test_video_pictures.py`, source text only | pass |
| 5 | with painter masks, no call to the separate cutter | `test_modal_pictures.py` | pass |
| 6 | "not cut" asks only for those props; a failure keeps the other masks | `test_modal_pictures.py` | pass |
| 7 | a cutter that does not answer is cancelled once, after 45 s or 90 s | `test_modal_pictures.py`, made-up clock | pass |
| 8 | the composed studio uses the painter's masks with the cutter behind them | `test_modal_pictures.py` | pass |

The new tests were seen failing before the change.

## Other checks

| Check | Result |
|---|---|
| Modal worker tests | 812 passed, 5 skipped |
| Backend unit tests | 10855 passed, 72 failed, 4 errors; the same failing tests as the run before this change |
| Backend contract tests | 2373 passed, 57 failed, 1 error; the same failing tests as the run before this change |
| Painting app definitions load with the installed Modal client | yes |
| `whole_video_run.py --offline` | one video, technical check passed (its stand-ins do not use the new cutter) |
| Lint of the changed files | no new finding; two long lines and one import order that were there before remain |

## Not shown

Measured later the same day: `sam_in_painter/RESULTS.md`. The list below is as of the offline check.

- Nothing ran on a GPU. Painter and SAM 3 together on one L40S (memory, seconds per prop, SAM 3 on torch 2.7.1) are not
  measured, and the painter does not yet report its peak memory.
- The real app image was not built on Modal.
- Whether cancelling stops a call that is still queued.
- The deployed apps are unchanged: until a deploy, the painter answers no cuts and every prop goes to the separate
  cutter, now with the 45 s bound.
