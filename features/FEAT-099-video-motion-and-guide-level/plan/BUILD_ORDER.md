# FEAT-099 build order (approved scope)

One list over Rev 1 section 3, Rev 4, Rev 5, Rev 6 and Rev 7. Details and acceptance stay in those files. Tests first;
no GPU until the owner is asked.

| Step | Work | From | GPU | Done when |
|---|---|---|---|---|
| S1 | One drawing-guide level (6 to 10); 150 beginner recipes removed | Rev 1 §3 | 0 | app has no age choice; an old `beginner` request gets the one guide; tests pass |
| S2 | Interest filter: accents, punctuation, wider words | Rev 7 P0 | 0 | the 12 sentences give the expected tags |
| S3 | Age profiles and writing rules per band, counting invitation for 3 to 5 | Rev 7 P1, §5 | 0 | rules in prompt and checks; backend and worker agree |
| S4 | SRS amendment draft; licence check of the image model | Rev 5 W0 | 0 | draft in `plan/`, not applied to the SRS |
| S5 | Engine core: layers, camera, voice timing, L1 teaching, L3 whole object, effects, gates, determinism | Rev 4 W1, W2 | 0 | synthetic drawings render complete videos on the CPU; gates pass |
| S6 | Templates and fallbacks; subject without a card | Rev 5 W2, Rev 6 U1 | 0 | every template renders or falls back; contact sheets for the owner |
| **T1** | The owner watches | Rev 4 T1 | 0 for synthetic masks | owner's yes before S7 |
| S7 | Parts (legs, wheels, swim, wings, spin) | Rev 4 W4 | mask job | parts pass gates or stay still |
| S8 | Writer and pipeline: template choice, preparation outputs, engine switch, assembly, app review | Rev 5 W5, Rev 6 U2 | 0 | `layers` selectable, `ltx` default until accepted |
| S9 | Chips, leave-out topics (ADR), viewing settings, fact tags, history, card content | Rev 7 P2 to P4, Rev 6 U3, U4, Rev 5 W3, W6 | pictures | per Rev 7 acceptance |
| T2 | Videos through the app | all | about 60 L40S min in total, cap 75 | per Rev 5, 6, 7 acceptance |
