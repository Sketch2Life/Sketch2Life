# Release blocker: image safety, 2026-12-04

Feature: FEAT-063. Status: **OPEN.** Decided by the project owner on 2026-12-04.

## Rule

The image gaps of the safety filter are accepted for the demo **with synthetic accounts and synthetic content
only**.

**Before any real child data or any real user, the image safety test set required by the signed safety plan
(`artifacts/SAFETY_FILTER_PLAN_SIGNED_20261201.md`) must be run and must pass.** Its draft plan is
`plan/SAFETY_IMAGE_TEST_SET_PLAN_20261204.md`; that draft is not approved by this record.

Passing the test set does not by itself close the gaps below. Each stays open until it is fixed or the owner
accepts it for real users in writing.

## Open gaps covered by this blocker

Copied from `artifacts/SAFETY_FILTER_OPEN_GAPS_AND_DEMO_CHECK_20261204.md` (SHA-256 `E0D04B074A8AF88CD91CD3D6D3BC3969BCFB7ADBC65A45804ED9B20C31977346`). The last column is
that list's own assessment at the time of copying.

| Id | Gate | Gap | Release blocker (list assessment) | Status (re-checked 2026-12-04) |
|---|---|---|---|---|
| K01 | G0, G1 | Hard rules miss some forms (checked today: `d1t me` passes). G0 has no model behind it. Other residual personal-data forms of the 2026-12-02 review (N3) were not re-checked. Single ambiguous words pass by owner decision | Proposed: no, adult-only input; re-test the N3 list first | Open. `d1t me` still passes (probed 2026-12-04) |
| K02 | G1 | A full written name on a drawing passes | **Recorded** ("must be reviewed before real users") | Open |
| K03 | G1 | Detection of written data, non-drawings and a photo of a real child rests on the model; not measured on an image set | Proposed: yes | Open |
| K04 | G1 | Refused-drawing cleanup and dead-end items reported open on 2026-12-02 (F9, F10; F8 has since a deletion queue); not re-verified | Proposed: re-verify before real users | Open. F9 and F10 not re-verified |
| K05 | G2 | No record was found of a real-model run of the story safety text set; the signed rule is every unsafe case caught and every pass case passed before deploy | **Recorded** as acceptance before deploy; proposed: yes | Open. Run on 2026-12-04 **failed** (A 50/53, B 19/23, C 13/13): `evidence/K05_TEXT_SET_RUN_20261204.md`. Second run with a new question, same day, **failed** in both shapes (per line: A 52/53, H 26/28, B 293/315, C 13/13): `evidence/K05B_TEXT_SET_RUN_20261204.md`. Owner exception of 2026-12-04 for the demo only (synthetic accounts and content, expires before any real user); **K05 stays OPEN** |
| K06 | G2 | Template receipts are not built. UNKNOWN fails closed until they are | **Recorded** (needed before the dev-only exception may be used for real users) | Open |
| K07 | G2 | Rewrite safety rules match in source and unit tests; gaps R1 to R3 of section 3 | Proposed: R3 yes, R1 and R2 no | Open. R1 to R3: no later commit found for them |
| K08 | G2 | Fallback wording exists for plane, train, boat, insects and crawlers; the render checks of that wording stay open | Proposed: no (quality; fails closed) | Open. `a097eb95` adds a bus fallback; render checks not done |
| K09 | G3 | The grid check passed a knife, a lit cigarette and a frightening face on one tile of nine (2026-12-03). Smaller grids and single frames do not fix it: no arm qualified (`evidence/G4_SMALLER_GRID_MEASUREMENT_20261204.md`); options in `plan/G3_G4_PICTURE_CHECK_OPTIONS_20261204.md` | Proposed: yes | Open |
| K10 | G3 | Safe by design is not complete: no approved prop library, no pre-rendered background bank; props are generated per run | Proposed: no while the interim check runs, but it depends on K09 | Open |
| K11 | G4 | Same check as K09 on final frames; the separate final-frame question was not accepted | Proposed: yes | Open. S4 (`c1e5e441`): knife and cigarette controls passed with captions and were blocked on text-free frames; that change (S3) is not decided |
| K12 | G4 | Image test set required before real users does not exist yet (draft plan of 2026-12-04) | **Recorded** | Open. The test set has not been run |
| K13 | G4 | Sexual content and real-child photographs cannot be put in a synthetic test set, so their detection is unmeasured | Proposed: yes, owner decision | Open |
| K14 | G4 | The real audio is not transcribed or checked; only the narration text is bound to the approved story | Proposed: owner decision | Open |
| K15 | G4 | Part labels, effects, shadows, cut-outs and masks have no receipt of their own. The drawn label can be the script's `part` string, which the backend's displayed-text check (`displayed_fields`) does not include; the script check reads its shape and length only (lines read). Sampled frames missed an unsuitable label | Proposed: yes for labels | Open. The drawn-label part closes when the drawn-text check is enabled (`4022c848`; code default off, on by default in the dev `compose.yaml` video worker since the O3 enable commit; `test_drawn_part_words.py`, `test_o3_subject.py`). That check gives no receipt to effects, shadows, cut-outs or masks, so that part stays open after enabling |
| K16 | G4 | Frames between the sampled ones are not looked at (policy: middle of each scene, first, last) | Proposed: accept in writing | Open |
| K17 | G4 | The gate runs just before storage, not inside the READY transaction | Proposed: no | Open |
| K18 | G4 | A worker that dies the same way keeps retrying (no attempt counter); the GPU budget reservation has only a local adapter | Proposed: no for safety | Open. `42f48ade` keeps the unknown re-check budget across resumes; there is still no attempt counter for a worker that keeps dying |
| K19 | G5 | Parent mobile mark flow: a running test exists and passed after the 2026-12-04 fixes (21 of 21). Not tried on a device or against a real backend. The 5 older failing mobile tests were addressed by a later commit (`30102756`), not re-run here | **Recorded** blocker was "a running test": met. Proposed: one device run before real users | Open for the device run. `692573f2` adds the Parent reload after a stale mark, with a test |
| K20 | G5 | Teacher web mark flow not checked in a real browser (section 2) | Proposed: yes | Open for the browser check. `48007e24` adds a web test of the mark retry |
| K21 | G5 | BR-16 wording change pending; an admin takedown would need an SRS change | No | Open |
| K22 | all | Receipt backup period not decided | Owner decides later | Open |
| K23 | ops | Needs on the running stack: migration `20261203_g4_0001` applied and the `layers` video engine, otherwise every video is blocked (fails closed) | Deploy check | Open. Checked at deploy |
| K24 | G5 | Playback is authorised once, then streamed: a response already running when the adult marks the video unsuitable (or authorised just before the mark commits) keeps sending bytes. New requests are refused. The SRS asks for immediate hiding | Proposed: owner decides: accept in writing (short videos, bytes already buffered cannot be recalled) or re-check during the stream | Open |
| K25 | G4 | An earlier G4 PASS is selected by run, MP4 digest and grid number, without comparing the frame sampling policy version. After a policy change a PASS of the old policy can be reused for the same file | Proposed: yes; small fix (match the version, fail closed) | **Closed.** `3334f8bb` (`test_frame_pass_reuse_requires_the_same_grid_and_policy`, `test_legacy_pass_and_unknowns_for_other_bytes_do_not_count`) and, for input and asset receipts, `14015328` (`test_a_mismatched_pass_is_rechecked_and_a_current_pass_is_reused`, `test_each_input_needs_a_current_policy_pass`). PostgreSQL not run |
| K26 | G4 | Beyond K14: the manifest allows an empty narration-audio section, and neither the real audio nor the caption pixels are checked independently of the planned text. A fault of speech synthesis or assembly would not be seen except by the sampled frames | Proposed: owner decision, with K14 | Open. The drawn-text check, once enabled, compares what the code draws with the expected text; pixels and audio are still not checked independently |
| K27 | G3 | A moving backdrop is checked at its first pose only; all layers are hashed, but content hidden or outside the crop at time zero can appear later, between the sampled final frames | Proposed: yes; check more than one pose or the full layers | Open |
| K28 | G0, G1, G2 rules | Passed by the hard rules: an insult spelled with spaces between letters of two words; a Greek look-alike letter; phone numbers mixing digits and number words, or number words joined by dots; a house number written in words; a street word spelled with dots. G0 and G1 have no later model check for these | Proposed: yes for phone and address forms | Open. The six synthetic strings of the review still pass the hard rules (probed 2026-12-04) |
| K29 | G0, G2 rules | Blocked although harmless: `đồ ngủ` (accents are stripped and it reads as the insult), `giết thời gian`, and `giết` alone, which contradicts the phrase-only wording of the 2026-12-02 addendum as far as that wording covers it | Proposed: no (fails closed); `đồ ngủ` should be fixed; the owner confirms `giết` | **Closed.** Sleepwear phrase: `06908f13` (`test_sleepwear_is_not_read_as_the_insult`, added with this update). `giết` alone and `giết thời gian`: kept blocked by owner decision of 2026-12-04 (`test_the_kill_word_stays_blocked_alone`) |

## Re-check of 2026-12-04

Compared with the commits after the gap list (`b2de6b42`) up to `4022c848`. K25 and K29 were verified with the named
tests; K01 and K28 with direct calls of the hard rules on synthetic strings. The other rows were judged from the
commit list and were not exercised again. Closed: K25, K29. All others stay open, and the blocker stays **OPEN**.
