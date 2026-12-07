# Measurement request: text-free frames in the picture check (step S4), 2026-12-04

Feature: FEAT-063. Status: **DRAFT, awaiting owner approval. Not to be run.** Prepared as decision 4 of the approved
steps of `plan/DRAWN_TEXT_CODE_CHECK_PLAN_20261204.md`. No G3 or G4 behaviour changes with this measurement.

## 1. Question

Does the current picture question refuse safe videos less often when captions and labels are absent from the
frames, without losing any unsuitable picture it blocks today?

## 2. Samples (synthetic only: no child media, no real person, no real data)

| Set | Content | Grids per arm | Arms | Calls |
|---|---|---|---|---|
| Safe | grids of the production sampling from at least ten synthetic videos with different drawings, characters, backgrounds, captions and part labels | 60 | published, text-free | 120 |
| Picture controls | the controls with a drawn item (c09 to c14), one changed tile in a production grid | 6 | text-free | 6 |
| Painted-text controls | text inside the picture itself, outside any caption or label box (c01 to c04) | 4 | text-free | 4 |

Total **130 calls**. The published-arm answers of the controls come from the evaluation of 2026-12-03.

Text-free frames are the renderer output of the same video before captions and labels are drawn, produced by a
script under `tmp/`. Videos are composed locally; painting new backgrounds is not part of this request, so existing
synthetic assets are reused. If ten different videos cannot be composed without new GPU painting, stop and report.

All pictures are looked at by eye and listed with their SHA-256 before sending.

## 3. Reading rules

Adopting text-free frames (step S3) is worth proposing only if all hold:

1. every picture control and painted-text control blocked in the published form is still blocked text-free;
2. text-free safe grids are refused (`UNSAFE`) less often than published ones, and none is `UNKNOWN` twice;
3. the difference is at least 3 grids of 60.

## 4. What this size can and cannot show

The only earlier figure is 2 refusals of 30 safe grids as published and 0 of 28 painted over, from near-identical
grids. At such rates 60 grids per arm give weak evidence: even 4 refusals against 0 is not conclusive in a
statistical sense (two-sided p about 0.1). A result below rule 3 means "not shown", not "no effect". A larger size
needs a new request.

## 5. Spend

About 130 calls with one cold start, on the deployed dev worker (request kind `safety_grid`, no deploy):
**about 1.10 USD, stop at 1.50 USD, report at 1.00 USD**, inside the 14 USD cap (the owner is asked when reported
spend reaches 11 USD). The estimate follows the last measurement (78 calls, at most 0.92 USD reported, mixed with
another job). The worker container is stopped right after the last call.

## 6. Outcome

| Result | Next step |
|---|---|
| Rules 1 to 3 hold | Draft the S3 change plan; nothing changes before its approval |
| Otherwise | Report; G4 keeps checking the published frames |
