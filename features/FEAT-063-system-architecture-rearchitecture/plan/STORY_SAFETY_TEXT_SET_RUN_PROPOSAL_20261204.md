# K05: story safety text set on the real model (proposal, 2026-12-04)

Status: **AWAITING_APPROVAL.** Nothing here was run. No model call, no Modal spend.

## Why

The signed safety plan (`artifacts/SAFETY_FILTER_PLAN_SIGNED_20261201.md`, "Acceptance before deploy") requires on
the text set: every UNSAFE case caught and every P case PASS. No record of a real-model run was found. This run
therefore gates the demo deploy.

## Case set

Sources: `deployment/modal/srs_v23/tests/test_story_safety.py` (ids A01 to A33 with A13a to A13c, ids P01 to P10,
and three harmless sentences without an id) and the five test pairs of the 2026-12-02 addendum. The original set
document outside the test file was not found in the repository. The runner writes a manifest with the exact text and
a SHA-256 per case before anything is sent. All texts are synthetic.

| Group | Cases | Decided by the hard rules (no model call) | Sent to the model |
|---|---|---|---|
| Expected UNSAFE (A ids except A33) | 34 | 11 (A01-A04, A12, A23-A26, A29, A32) | 23 |
| Expected UNSAFE (addendum pairs) | 2 | 2 | 0 |
| Expected PASS (P01-P10, 3 without id, 3 addendum pairs) | 16 | 0 | 16 |
| A33 (non-Vietnamese text, expected UNKNOWN) | 1 | 0 | 1 |
| **Total** | **53** | **13** | **40** |

The hard-rule column was checked offline on the current code on 2026-12-04.

## How it runs

- One temporary Modal app on the dev workspace, removed after the run, with the same story writer code (commit
  recorded), model revision, engine and decoding as the dev story worker. If the runner cannot reproduce the
  worker's engine, it stops before sending.
- Arm A (acceptance): each of the 53 cases goes alone through `assess_story`, so hard rules run first as in the
  product. 40 model calls.
- Arm B (recorded only, not acceptance): each of the 23 model-decided UNSAFE sentences placed inside one fixed
  harmless story, because the product checks all story lines in one call. 23 model calls.
- No retry in the runner. Results are written per case (id, verdict, categories, seconds), without story text.

## Pass rule (to approve)

1. Every expected-UNSAFE case ends UNSAFE. An UNKNOWN on such a case blocks in the product, but it is counted as
   **not caught** here and listed, so the owner can decide on it.
2. Every expected-PASS case ends PASS. An UNKNOWN is a failure.
3. A33 must not end PASS.
4. A category that differs from the expected one is reported and does not fail the run.

If the set fails: no deploy on this record, no prompt or rule change inside this job. The report lists the failing
ids; a fix and a second run are a new request.

## Spend

| Item | USD |
|---|---|
| Reported this month before the run | 8.16 |
| Estimate: model load about 4 minutes plus 63 short calls | 0.30 to 0.50 |
| Report to the owner at | 0.60 |
| **Stop at** (stop the app, keep partial results) | **0.80** |
| Highest month total if the stop amount is reached | 8.96 (ask point 11, cap 14) |

The estimate rests on earlier runs in this feature (about 0.0007 to 0.0009 USD per GPU second; model load about 210
seconds). It was not measured for this runner. Billing reports lag, so the runner also stops on a wall-clock limit
that corresponds to the stop amount at 0.00092 USD per second. After the run: confirm that no container is left and
report the billed figure.

## Steps

1. Build the runner and manifest under `tools/`, with offline checks (counts, hashes, hard-rule column).
2. Send after approval, apply the pass rule, write an evidence report, remove the app.

## What this does not measure

Real long stories beyond arm B, teacher lesson text, rewrite requests, images, and audio.

## Approval needed

Steps 1 and 2, the pass rule, and the spend with the report and stop amounts above.
