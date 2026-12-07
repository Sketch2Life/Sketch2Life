# Owner decisions: render budget on the new Modal workspace, 2026-12-03

Feature: FEAT-063. Source: project owner, direct chat request, 2026-12-03. Workspace `anhkhoa14155`, environment `dev`.

- A render round has a limit of 1.5 USD.
- Before every render round the remaining credit is reported and the round waits for the owner's "go".
- All render rounds together may spend at most 6 USD. At that total, rendering stops and the owner is asked.
- This record does not cover the script evaluation budget (cap 14 USD, stop and ask at 11 USD, `OWNER_DECISIONS_SCRIPT_20261203.md`) or the 3 USD limit already given for fetching models and deploying apps on the new workspace.

## Later decision: one cap for the run to video (2026-12-03)

Source: project owner, direct chat request later on 2026-12-03: run the remaining steps through to a video, with a cap of 14 and without asking again. Reading applied by the coordinator:

- One cap of 14 USD on `anhkhoa14155` covers all Modal spend of this run (deploys, live writer checks, script evaluation, renders), counting the spend already made today (about 0.11 USD).
- Inside it, no per-round "go" and no stop at 11 USD. This replaces, for this run, the per-round and 6 USD render limits above and the stop-and-ask rule of the script evaluation.
- Work stops before the cap would be passed. Billing lags, so a new paid step is not started above 12 USD of reported spend.
- Not covered: push, a stronger model than the project ladder default, Fable, changes of security settings, token handling.
