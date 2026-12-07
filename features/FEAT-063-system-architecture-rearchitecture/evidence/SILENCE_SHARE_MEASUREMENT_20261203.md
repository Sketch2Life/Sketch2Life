# Silence share of the approved fallback stories, 2026-12-03

Basis: `plan/OWNER_DECISIONS_FILTER_SILENCE_20261203.md` item 5. Until 2026-12-12 the 35 % silence share is a gate for `walker4` only; the other five families are measured and reported, not gated. This note records a measurement. It is not a task approval entry.

## Method

Planned silence share = (planned total - voice chunk durations) / planned total, from `story_writer/planned_length.py`, against the synthetic voice (not a real voice). Template fallback stories only: every fact form of every family, names "Na" and "Bông Bông", no fact or one fact in scenes 1 to 5 (test helper age, no tail or other part shown beyond the fact). No model-written story and no real audio is measured here.

## Result

| Family | Cases | Silence min | Silence max | Cases over 35 % | Gate |
|---|---:|---:|---:|---:|---|
| walker4 | 84 | 30.5 % | 37.2 % | 6 | **FAIL** |
| walker2 | 36 | 47.2 % | 59.4 % | 36 | not gated |
| flyer | 48 | 44.2 % | 58.1 % | 48 | not gated |
| swimmer | 48 | 38.5 % | 51.1 % | 48 | not gated |
| vehicle | 36 | 42.8 % | 57.3 % | 36 | not gated |
| static | 36 | 47.4 % | 58.3 % | 36 | not gated |

The eight walker4 owner cases at age 60 (leg part or not, both names, with and without facts) all pass; highest 34.8 %.

## Walker4 cases that fail the gate

All use the name "Na", a drawing without a visible tail (the wag line is dropped) and plan exactly 30.00 s after every approved long variant.

| Drawing fact | Fact scene | Silence |
|---|---:|---:|
| ear ("tai cụp") | 4 | 35.5 % |
| leg ("chân ngắn") | 2 | 36.6 % |
| leg ("chân ngắn") | 3 | 36.8 % |
| leg ("chân ngắn") | 4 | 37.2 % |
| plain lesson fact | 2 | 35.1 % |
| plain lesson fact | 4 | 35.7 % |

No approved sentence is left to lengthen these. Meeting the gate needs new owner-approved walker4 wording.

## How the gate is applied

- `silence_report(family, narrations)` returns the share and `PASS`, `FAIL` (walker4 only) or `NOT_GATED`.
- The worker log line `story_run_report` now carries it in `silence` for five scenes of seven seconds (null otherwise, or when no story is returned). It holds a family code, a number and a verdict; no text.
- Tests assert the verdict for every case above.
- A `FAIL` does not block or replace a story at run time: the failing cases are themselves approved fallback stories, and the owner record names no run-time action.
