# Feature context

- Status: IN_PROGRESS
- Owner: Owner
- Goal: let the responsible Teacher create synthetic child profiles on the staging deployment.
- Scope: one opt-in staging setting for the Teacher profile create gate, with fail-fast settings
  validation.
- Non-goals: sample child selection, Teacher sample story runs, Parent profile creation, Parent
  drawing/story/video flow, AI composition on staging, real child data, consent activation, the
  Parent share UI, database schema and web changes.
- Dependencies: the profile receipt key on staging; the holder of `origin/deploy/staging-cloud`
  (HieuNewBie) for the merge time.
- Risks: a user can type a real name after the `Synthetic ` prefix; profiles remain after the flag
  is turned off; the deploy branch moves independently.

## Context snapshot

- SRS (FEAT-063) section 25.1: staging uses synthetic data, provider sandboxes and isolated secrets.
- T-7c-DEC-4 limits synthetic profile creation to `local`/`test`; this feature widens it to an
  opt-in `staging`.
- Code read at `fcadd5a4` and `origin/deploy/staging-cloud` `4611ae46`.
- Evidence: `evidence/notes/DIAGNOSIS_20261204.md`.
