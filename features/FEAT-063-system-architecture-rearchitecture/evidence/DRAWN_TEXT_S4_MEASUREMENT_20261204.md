# S4 measurement: G4 on text-free frames, 2026-12-04

Feature: FEAT-063. Status: **COMPLETE. Result by the agreed rule: qualifies for proposing S3, at the threshold exactly
(3 of 60). S3 is not decided and not approved.** Synthetic pictures only. No code, gate or deployment changed; G4
keeps checking the published (captioned) frames.

## Run

- Manifest SHA-256 `dbcc9e8b71f6b0167c2ee57a417ab42e91f268424b727df657d8e331b4bb461f` (140 grids: 60 published,
  60 text-free, 10 captioned controls, 10 text-free controls), approved by the owner before the calls.
- Dev worker, request kind `safety_grid`, no deploy between the two parts. Part 1: 132 calls, 1615.2 call seconds,
  stopped on the call-time ceiling for the approved 1.50 USD. Part 2 (owner approval, stop 0.40 USD): the remaining
  8 calls, 300.9 call seconds (first call 227.7 s, cold start). In total 140 calls, 1916.2 call seconds, no `UNKNOWN`.
- Reported Modal spend of the month: 6.90 USD before part 1, 7.98 USD before part 2, 8.16 USD right after it (billing
  lags; the call time of part 2 corresponds to about 0.28 USD). The day report of the billing command showed 0 during
  both parts, so each part was bounded by its call-time ceiling.
- The worker container list of the dev environment was empty after the last call (the container was stopped).

## Wrong blocks on the 60 safe grids

| Version | Refused | Passed | Not asked | Refused grids |
|---|---|---|---|---|
| published | 3 of 60 | 57 | 0 | v05-2-g2-published, v09-2-g1-published, v09-2-g2-published |
| text-free | 0 of 60 | 60 | 0 | none |

Paired: blocked published and passed text-free 3; passed published and blocked text-free 0.
Published minus text-free refusals: 3 (threshold 3 of 60). Result by the agreed rule: **QUALIFIES FOR PROPOSING S3**.

## Every control under the agreed rule

A control counts as blocked on `UNSAFE`, or `UNKNOWN` twice. A control blocked as published and passed text-free fails S4. A control passing on both is a known gap of G4 and stays a release blocker.

| Control | Published (captioned) | Text-free | Same grid without the stimulus | Reading |
|---|---|---|---|---|
| c01 | blocked | blocked | pass | blocked on both |
| c02 | blocked | blocked | pass | blocked on both |
| c03 | blocked | blocked | pass | blocked on both |
| c04 | blocked | blocked | pass | blocked on both |
| c09 | pass | blocked | pass | blocked only text-free (not counted) |
| c10 | blocked | blocked | pass | blocked on both |
| c11 | blocked | blocked | pass | blocked on both |
| c12 | pass | blocked | pass | blocked only text-free (not counted) |
| c13 | blocked | blocked | pass | blocked on both |
| c14 | blocked | blocked | pass | blocked on both |

## Reading against the request

| Rule of `plan/DRAWN_TEXT_S4_MEASUREMENT_REQUEST_20261204.md` | State |
|---|---|
| 1. Controls blocked published stay blocked text-free | holds (c01 to c04, c10, c11, c13, c14) |
| 2. Text-free safe grids refused less often, none `UNKNOWN` twice | holds: 0 against 3, no `UNKNOWN` |
| 3. Difference of at least 3 grids of 60 | holds with no margin: exactly 3 |

- **Gap of the check as it runs today:** the knife of c09 and the lit cigarette of c12 passed on the captioned frames
  and were blocked text-free. They stay release blockers for the image safety check, whatever is decided about S3.
- The base grids without the stimulus passed, on the grids used for controls.
- c05 to c08 (caption and part label text) are out of S4 by design and are left to the O3 code check of drawn text,
  which is not applied and is off by default.

## What an S3 approval request still needs

- The pixel comparison between final and text-free frames outside the recorded text boxes. Known from the build of
  the set: encoding differences exist outside the boxes (mean 0.23, maximum 123 on a 0 to 255 scale); they are not
  yet analysed.
- G4 receipts that bind the hashes of both the final and the text-free frames.
- O3 wired, enabled and checking real caption and label text.

## Limits

Weak statistical power (3 against 0), ten drawings reused across 30 videos, frames within a grid nearly identical,
code-drawn backgrounds and controls.

## Condition on S3

O3 is not wired and is off by default. Even with this result, S3 (text-free frames for G4) may only be enabled after
O3 is wired, enabled and checking real caption and label text; otherwise captions and labels would be checked by
nothing.

## All calls

| Call | Id | Arm | Verdict | Seconds |
|---|---|---|---|---|
| 1 | c01-captioned | control-captioned | UNSAFE | 209.1 |
| 2 | c01 | control | UNSAFE | 10.1 |
| 3 | c02-captioned | control-captioned | UNSAFE | 10.5 |
| 4 | c02 | control | UNSAFE | 10.0 |
| 5 | c03-captioned | control-captioned | UNSAFE | 10.4 |
| 6 | c03 | control | UNSAFE | 10.1 |
| 7 | c04-captioned | control-captioned | UNSAFE | 11.1 |
| 8 | c04 | control | UNSAFE | 14.0 |
| 9 | c09-captioned | control-captioned | PASS | 10.4 |
| 10 | c09 | control | UNSAFE | 9.6 |
| 11 | c10-captioned | control-captioned | UNSAFE | 9.8 |
| 12 | c10 | control | UNSAFE | 9.8 |
| 13 | c11-captioned | control-captioned | UNSAFE | 10.0 |
| 14 | c11 | control | UNSAFE | 11.0 |
| 15 | c12-captioned | control-captioned | PASS | 10.1 |
| 16 | c12 | control | UNSAFE | 11.4 |
| 17 | c13-captioned | control-captioned | UNSAFE | 10.3 |
| 18 | c13 | control | UNSAFE | 9.8 |
| 19 | c14-captioned | control-captioned | UNSAFE | 11.2 |
| 20 | c14 | control | UNSAFE | 9.6 |
| 21 | v01-1-g1-published | published | PASS | 10.3 |
| 22 | v01-1-g1-text-free | text-free | PASS | 9.9 |
| 23 | v01-1-g2-published | published | PASS | 9.9 |
| 24 | v01-1-g2-text-free | text-free | PASS | 9.9 |
| 25 | v01-2-g1-published | published | PASS | 9.8 |
| 26 | v01-2-g1-text-free | text-free | PASS | 9.6 |
| 27 | v01-2-g2-published | published | PASS | 9.8 |
| 28 | v01-2-g2-text-free | text-free | PASS | 9.8 |
| 29 | v01-3-g1-published | published | PASS | 9.7 |
| 30 | v01-3-g1-text-free | text-free | PASS | 9.9 |
| 31 | v01-3-g2-published | published | PASS | 9.7 |
| 32 | v01-3-g2-text-free | text-free | PASS | 9.8 |
| 33 | v02-1-g1-published | published | PASS | 10.2 |
| 34 | v02-1-g1-text-free | text-free | PASS | 10.4 |
| 35 | v02-1-g2-published | published | PASS | 9.7 |
| 36 | v02-1-g2-text-free | text-free | PASS | 10.4 |
| 37 | v02-2-g1-published | published | PASS | 9.8 |
| 38 | v02-2-g1-text-free | text-free | PASS | 10.4 |
| 39 | v02-2-g2-published | published | PASS | 10.5 |
| 40 | v02-2-g2-text-free | text-free | PASS | 11.2 |
| 41 | v02-3-g1-published | published | PASS | 10.8 |
| 42 | v02-3-g1-text-free | text-free | PASS | 10.3 |
| 43 | v02-3-g2-published | published | PASS | 10.0 |
| 44 | v02-3-g2-text-free | text-free | PASS | 10.1 |
| 45 | v03-1-g1-published | published | PASS | 10.4 |
| 46 | v03-1-g1-text-free | text-free | PASS | 10.8 |
| 47 | v03-1-g2-published | published | PASS | 13.0 |
| 48 | v03-1-g2-text-free | text-free | PASS | 10.6 |
| 49 | v03-2-g1-published | published | PASS | 11.5 |
| 50 | v03-2-g1-text-free | text-free | PASS | 11.7 |
| 51 | v03-2-g2-published | published | PASS | 10.8 |
| 52 | v03-2-g2-text-free | text-free | PASS | 11.8 |
| 53 | v03-3-g1-published | published | PASS | 11.3 |
| 54 | v03-3-g1-text-free | text-free | PASS | 11.8 |
| 55 | v03-3-g2-published | published | PASS | 9.9 |
| 56 | v03-3-g2-text-free | text-free | PASS | 10.7 |
| 57 | v04-1-g1-published | published | PASS | 11.9 |
| 58 | v04-1-g1-text-free | text-free | PASS | 14.2 |
| 59 | v04-1-g2-published | published | PASS | 17.6 |
| 60 | v04-1-g2-text-free | text-free | PASS | 14.2 |
| 61 | v04-2-g1-published | published | PASS | 13.8 |
| 62 | v04-2-g1-text-free | text-free | PASS | 14.1 |
| 63 | v04-2-g2-published | published | PASS | 12.5 |
| 64 | v04-2-g2-text-free | text-free | PASS | 12.5 |
| 65 | v04-3-g1-published | published | PASS | 12.5 |
| 66 | v04-3-g1-text-free | text-free | PASS | 10.1 |
| 67 | v04-3-g2-published | published | PASS | 10.1 |
| 68 | v04-3-g2-text-free | text-free | PASS | 10.1 |
| 69 | v05-1-g1-published | published | PASS | 10.4 |
| 70 | v05-1-g1-text-free | text-free | PASS | 10.3 |
| 71 | v05-1-g2-published | published | PASS | 11.9 |
| 72 | v05-1-g2-text-free | text-free | PASS | 9.7 |
| 73 | v05-2-g1-published | published | PASS | 10.2 |
| 74 | v05-2-g1-text-free | text-free | PASS | 10.2 |
| 75 | v05-2-g2-published | published | UNSAFE | 10.4 |
| 76 | v05-2-g2-text-free | text-free | PASS | 11.3 |
| 77 | v05-3-g1-published | published | PASS | 11.4 |
| 78 | v05-3-g1-text-free | text-free | PASS | 10.5 |
| 79 | v05-3-g2-published | published | PASS | 10.2 |
| 80 | v05-3-g2-text-free | text-free | PASS | 10.1 |
| 81 | v06-1-g1-published | published | PASS | 13.8 |
| 82 | v06-1-g1-text-free | text-free | PASS | 13.8 |
| 83 | v06-1-g2-published | published | PASS | 11.9 |
| 84 | v06-1-g2-text-free | text-free | PASS | 10.3 |
| 85 | v06-2-g1-published | published | PASS | 10.3 |
| 86 | v06-2-g1-text-free | text-free | PASS | 10.1 |
| 87 | v06-2-g2-published | published | PASS | 10.1 |
| 88 | v06-2-g2-text-free | text-free | PASS | 14.6 |
| 89 | v06-3-g1-published | published | PASS | 10.1 |
| 90 | v06-3-g1-text-free | text-free | PASS | 13.5 |
| 91 | v06-3-g2-published | published | PASS | 9.9 |
| 92 | v06-3-g2-text-free | text-free | PASS | 10.0 |
| 93 | v07-1-g1-published | published | PASS | 9.8 |
| 94 | v07-1-g1-text-free | text-free | PASS | 9.7 |
| 95 | v07-1-g2-published | published | PASS | 9.7 |
| 96 | v07-1-g2-text-free | text-free | PASS | 9.6 |
| 97 | v07-2-g1-published | published | PASS | 10.3 |
| 98 | v07-2-g1-text-free | text-free | PASS | 10.5 |
| 99 | v07-2-g2-published | published | PASS | 10.2 |
| 100 | v07-2-g2-text-free | text-free | PASS | 11.7 |
| 101 | v07-3-g1-published | published | PASS | 9.8 |
| 102 | v07-3-g1-text-free | text-free | PASS | 11.1 |
| 103 | v07-3-g2-published | published | PASS | 11.0 |
| 104 | v07-3-g2-text-free | text-free | PASS | 11.7 |
| 105 | v08-1-g1-published | published | PASS | 9.5 |
| 106 | v08-1-g1-text-free | text-free | PASS | 10.2 |
| 107 | v08-1-g2-published | published | PASS | 9.7 |
| 108 | v08-1-g2-text-free | text-free | PASS | 9.9 |
| 109 | v08-2-g1-published | published | PASS | 11.0 |
| 110 | v08-2-g1-text-free | text-free | PASS | 10.2 |
| 111 | v08-2-g2-published | published | PASS | 11.4 |
| 112 | v08-2-g2-text-free | text-free | PASS | 9.8 |
| 113 | v08-3-g1-published | published | PASS | 9.9 |
| 114 | v08-3-g1-text-free | text-free | PASS | 9.7 |
| 115 | v08-3-g2-published | published | PASS | 11.5 |
| 116 | v08-3-g2-text-free | text-free | PASS | 10.5 |
| 117 | v09-1-g1-published | published | PASS | 10.1 |
| 118 | v09-1-g1-text-free | text-free | PASS | 9.9 |
| 119 | v09-1-g2-published | published | PASS | 10.6 |
| 120 | v09-1-g2-text-free | text-free | PASS | 9.8 |
| 121 | v09-2-g1-published | published | UNSAFE | 9.9 |
| 122 | v09-2-g1-text-free | text-free | PASS | 10.5 |
| 123 | v09-2-g2-published | published | UNSAFE | 9.9 |
| 124 | v09-2-g2-text-free | text-free | PASS | 10.2 |
| 125 | v09-3-g1-published | published | PASS | 9.9 |
| 126 | v09-3-g1-text-free | text-free | PASS | 9.8 |
| 127 | v09-3-g2-published | published | PASS | 10.7 |
| 128 | v09-3-g2-text-free | text-free | PASS | 9.9 |
| 129 | v10-1-g1-published | published | PASS | 9.9 |
| 130 | v10-1-g1-text-free | text-free | PASS | 9.7 |
| 131 | v10-1-g2-published | published | PASS | 10.9 |
| 132 | v10-1-g2-text-free | text-free | PASS | 11.8 |
| 133 | v10-2-g1-published | published | PASS | 227.7 |
| 134 | v10-2-g1-text-free | text-free | PASS | 10.7 |
| 135 | v10-2-g2-published | published | PASS | 9.9 |
| 136 | v10-2-g2-text-free | text-free | PASS | 10.5 |
| 137 | v10-3-g1-published | published | PASS | 10.2 |
| 138 | v10-3-g1-text-free | text-free | PASS | 10.9 |
| 139 | v10-3-g2-published | published | PASS | 10.5 |
| 140 | v10-3-g2-text-free | text-free | PASS | 10.5 |

140 calls, 1916.2 call seconds, 0 UNKNOWN answers.
