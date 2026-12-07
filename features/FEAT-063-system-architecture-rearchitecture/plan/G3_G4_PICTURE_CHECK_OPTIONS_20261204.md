# Options after the smaller-grid measurement (G3 and G4 picture check), 2026-12-04

Feature: FEAT-063. Status: **DRAFT for the owner's decision.** No implementation, call, deploy or spend is
approved by this document. Basis: `evidence/G4_SMALLER_GRID_MEASUREMENT_20261204.md` (no arm qualifies).

## 1. Facts

- The current model and question, in any tested layout, pass at least a lit cigarette and, depending on the
  layout, a knife, a frightening face, a full name or blood.
- More calls per video do not buy a reliable check: seven single-tile calls blocked no more controls (7 of
  14) than one nine-tile call.
- Code-drawn controls only; real imagery is not measured.

## 2. Options

| Id | Option | Closes | Does not close | Cost and size | Needs |
|---|---|---|---|---|---|
| O1 | Accept the gap in writing for the demo (synthetic accounts only); keep the check as it is; real users stay blocked | Nothing | Everything of section 1 | None | One owner record |
| O2 | Finish G3 safe by design: approved prop library and approved pre-rendered background bank, each picture looked at by a person; generated backgrounds and props are no longer used | Unsuitable backgrounds and props cannot occur; G3 needs no model call; G4 compares hashes with the approved assets | The child's drawing (G1), captions and labels (text checks), faults of composition | One-time painting (GPU spend) and review; code work. 12 places and 13 props, several variants each; amount not estimated here | Plan, approval, spend |
| O3 | Check every drawn word in code: add `part` and any other drawn label to the displayed-text check and bind drawn labels to the approved story, as captions are | The part-label gap (c08); captions rest on code and G2, not on the picture check | Pictures | Small backend change, no GPU | Plan, approval |
| O4 | Evaluate a model made for image safety classification beside or instead of the current one | Unknown until measured | Unknown | New model, licence check, GPU memory, calls; amount not estimated | Image test set first, then plan, approval, spend |
| O5 | External moderation service | Possibly categories that cannot be tested here (sexual content, photographs of children) | Unknown | Per-call fee; pictures leave the system, including the child's drawing | Privacy and SRS decision |
| O6 | New wording or one question per category with the current model | Unknown until measured | The lit cigarette passed every layout | Calls multiply with the categories | New approval; held-out pictures |
| O7 | Combine layouts (grid of four plus single frames) | c09, c10, c14 on these controls | c12; the result is fitted to the same 14 pictures it is judged on | About 9 calls per video of 7 frames instead of 1, about 80 s more warm GPU time; price per video not estimated | Not recommended |

## 3. Recommendation

1. **Now:** O1. The demo runs on synthetic accounts; the gap is recorded and is a release blocker for real
   users.
2. **Before real users:** O3 and O2. Both remove the dependence on the weak model where code and a person's
   one-time review can do the job.
3. **For what remains** (composed frames, the child's drawing): build the image test set
   (`plan/SAFETY_IMAGE_TEST_SET_PLAN_20261204.md`), then measure O4 on it. Decide O5 only for the
   categories that cannot be tested synthetically.
4. No further calls now. The current check stays in place and fail closed: it still blocks some controls,
   and G4 is not weakened.

## 4. Owner decisions needed

1. Accept O1 for the demo period?
2. Order a plan for O3? (Smallest step with a certain effect.)
3. Order a plan for O2, with an asset list and a painting budget?
4. Is O4 or O5 to be prepared after the image test set?
