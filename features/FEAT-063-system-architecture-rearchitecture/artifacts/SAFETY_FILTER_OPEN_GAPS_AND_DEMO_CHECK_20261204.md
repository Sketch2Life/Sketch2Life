# Safety filter: open Known gaps and web demo check, 2026-12-04

For the owner. Read from the records and, where stated, from source. No test, model call or browser run was
made for this list.

**Release blocker** below means: must be closed, or accepted in writing by the owner, before real users.
"Recorded" means an owner record already says so; "proposed" is this list's recommendation.

## 1. Open gaps

| Id | Gate | Gap | Release blocker |
|---|---|---|---|
| K01 | G0, G1 | Hard rules miss some forms (checked today: `d1t me` passes). G0 has no model behind it. Other residual personal-data forms of the 2026-12-02 review (N3) were not re-checked. Single ambiguous words pass by owner decision | Proposed: no, adult-only input; re-test the N3 list first |
| K02 | G1 | A full written name on a drawing passes | **Recorded** ("must be reviewed before real users") |
| K03 | G1 | Detection of written data, non-drawings and a photo of a real child rests on the model; not measured on an image set | Proposed: yes |
| K04 | G1 | Refused-drawing cleanup and dead-end items reported open on 2026-12-02 (F9, F10; F8 has since a deletion queue); not re-verified | Proposed: re-verify before real users |
| K05 | G2 | No record was found of a real-model run of the story safety text set; the signed rule is every unsafe case caught and every pass case passed before deploy | **Recorded** as acceptance before deploy; proposed: yes |
| K06 | G2 | Template receipts are not built. UNKNOWN fails closed until they are | **Recorded** (needed before the dev-only exception may be used for real users) |
| K07 | G2 | Rewrite safety rules match in source and unit tests; gaps R1 to R3 of section 3 | Proposed: R3 yes, R1 and R2 no |
| K08 | G2 | Fallback wording exists for plane, train, boat, insects and crawlers; the render checks of that wording stay open | Proposed: no (quality; fails closed) |
| K09 | G3 | The grid check passed a knife, a lit cigarette and a frightening face on one tile of nine (2026-12-03). Smaller grids and single frames do not fix it: no arm qualified (`evidence/G4_SMALLER_GRID_MEASUREMENT_20261204.md`); options in `plan/G3_G4_PICTURE_CHECK_OPTIONS_20261204.md` | Proposed: yes |
| K10 | G3 | Safe by design is not complete: no approved prop library, no pre-rendered background bank; props are generated per run | Proposed: no while the interim check runs, but it depends on K09 |
| K11 | G4 | Same check as K09 on final frames; the separate final-frame question was not accepted | Proposed: yes |
| K12 | G4 | Image test set required before real users does not exist yet (draft plan of 2026-12-04) | **Recorded** |
| K13 | G4 | Sexual content and real-child photographs cannot be put in a synthetic test set, so their detection is unmeasured | Proposed: yes, owner decision |
| K14 | G4 | The real audio is not transcribed or checked; only the narration text is bound to the approved story | Proposed: owner decision |
| K15 | G4 | Part labels, effects, shadows, cut-outs and masks have no receipt of their own. The drawn label can be the script's `part` string, which the backend's displayed-text check (`displayed_fields`) does not include; the script check reads its shape and length only (lines read). Sampled frames missed an unsuitable label | Proposed: yes for labels |
| K16 | G4 | Frames between the sampled ones are not looked at (policy: middle of each scene, first, last) | Proposed: accept in writing |
| K17 | G4 | The gate runs just before storage, not inside the READY transaction | Proposed: no |
| K18 | G4 | A worker that dies the same way keeps retrying (no attempt counter); the GPU budget reservation has only a local adapter | Proposed: no for safety |
| K19 | G5 | Parent mobile mark flow: a running test exists and passed after the 2026-12-04 fixes (21 of 21). Not tried on a device or against a real backend. The 5 older failing mobile tests were addressed by a later commit (`30102756`), not re-run here | **Recorded** blocker was "a running test": met. Proposed: one device run before real users |
| K20 | G5 | Teacher web mark flow not checked in a real browser (section 2) | Proposed: yes |
| K21 | G5 | BR-16 wording change pending; an admin takedown would need an SRS change | No |
| K22 | all | Receipt backup period not decided | Owner decides later |
| K23 | ops | Needs on the running stack: migration `20261203_g4_0001` applied and the `layers` video engine, otherwise every video is blocked (fails closed) | Deploy check |

### Findings of the offline reviews of 2026-12-04

Sources: local reports `tmp/day44/burn/FAILOPEN_REPORT.md` and `HARDRULES_REPORT.md`. Checked again for this
list: K24 to K27 by reading the source they name; K28 and K29 by calling `hard_rule_categories` and
`check_drawing_input` on the same synthetic strings (all reproduced). None was fixed.

| Id | Gate | Gap | Release blocker |
|---|---|---|---|
| K24 | G5 | Playback is authorised once, then streamed: a response already running when the adult marks the video unsuitable (or authorised just before the mark commits) keeps sending bytes. New requests are refused. The SRS asks for immediate hiding | Proposed: owner decides: accept in writing (short videos, bytes already buffered cannot be recalled) or re-check during the stream |
| K25 | G4 | An earlier G4 PASS is selected by run, MP4 digest and grid number, without comparing the frame sampling policy version. After a policy change a PASS of the old policy can be reused for the same file | Proposed: yes; small fix (match the version, fail closed) |
| K26 | G4 | Beyond K14: the manifest allows an empty narration-audio section, and neither the real audio nor the caption pixels are checked independently of the planned text. A fault of speech synthesis or assembly would not be seen except by the sampled frames | Proposed: owner decision, with K14 |
| K27 | G3 | A moving backdrop is checked at its first pose only; all layers are hashed, but content hidden or outside the crop at time zero can appear later, between the sampled final frames | Proposed: yes; check more than one pose or the full layers |
| K28 | G0, G1, G2 rules | Passed by the hard rules: an insult spelled with spaces between letters of two words; a Greek look-alike letter; phone numbers mixing digits and number words, or number words joined by dots; a house number written in words; a street word spelled with dots. G0 and G1 have no later model check for these | Proposed: yes for phone and address forms |
| K29 | G0, G2 rules | Blocked although harmless: `đồ ngủ` (accents are stripped and it reads as the insult), `giết thời gian`, and `giết` alone, which contradicts the phrase-only wording of the 2026-12-02 addendum as far as that wording covers it | Proposed: no (fails closed); `đồ ngủ` should be fixed; the owner confirms `giết` |

The review also reports: frames that are not sampled are never examined, and sampled frames are scaled down
to tiles of at most 384 x 216 (K16). It names the same policy-version question for G3 and the input
receipts; that was not verified here.

## 2. Web demo check (Teacher web)

Use synthetic drawings and invented text only. Never a child's drawing or a photo of a person.
Not verified by this list: button positions and the running stack.

Before: the coordinator confirms the demo stack is rebuilt and K23 holds. Sign in as a demo Teacher, open a
teaching session (`/teacher/t04-session-sketch-deck`), go to the sample video page ("Video mẫu"), confirm
the offered child, confirm the context.

| Step | Do | Expect |
|---|---|---|
| 1 Upload | Under "Ảnh bức tranh", pick a plain synthetic drawing and press "Tải ảnh" | "Tải ảnh thành công." and the run moves on to subject review |
| 2 Refused drawing (new run, or cancel first) | Upload a drawing with an invented phone number written large on it | "Ảnh có thông tin cá nhân được viết trong tranh. Vui lòng chụp một ảnh khác không có thông tin này." plus the cancel advice. Upload is still offered |
| 2b (optional) | Instead, upload a photo of an object (no person) | "Ảnh chưa phải là tranh vẽ. …" |
| 3 Retake used | In the run of step 2, upload a second refused picture | The text ends with "Lượt thay tranh đã được dùng. Hãy hủy lượt này và tạo lượt mới."; the upload action is no longer offered. Cancel works |
| 4 Video | In a good run, confirm subject and idea, confirm the script ("Xác nhận kịch bản"), press "Tạo video", wait, press "Xem thử" | Video plays. If it shows "Video chưa đạt kiểm tra an toàn …", note it; that is the gate blocking, not a pass |
| 5 Mark unsuitable | Choose a value under "Lý do video không phù hợp" and press "Không phù hợp" | The video disappears at once, "Xem thử" is gone, the run is back at script review. Reload: still hidden |
| 6 After the mark | Confirm the script again if asked, choose a regeneration reason, "Tạo video" | A new video is requested; the remaining count has dropped |
| 7 Cap (optional, costs GPU) | Mark the third video | The mark still works; "Đã hết số lần tạo video của lượt này. …"; no generate button |

Record for each step: pass or fail, the exact text seen, and the time. Model answers can differ: if the
picture of step 2 is accepted, that is a finding of K03, not a user error.

Cost: steps 4 to 7 use GPU time. The coordinator states the budget before they are run.

## 3. Rewrite safety verification (read only, commits `3e349d59`, `a8867e03`)

Method: source reading and unit tests. Run: `test_parent_story_revision_recovery.py`,
`test_parent_story_rewrite_recovery.py`, `test_story_task_reaper_recovery.py`,
`test_modal_story_function_client.py`, `test_story_run_actor.py` (121 passed). **Not run:** the PostgreSQL
tests of rewrite failure, any real model call.

| Signed rule | Found | Verdict |
|---|---|---|
| A rewrite that fails safety keeps the previous checked story and returns to script review | Both rewrite routes use `recover_failed_rewrite`; the previous revision is superseded only when a later one completes | Matches |
| The failed safety rewrite counts toward the 3 rewrites | `LEARNING_UNSAFE` and `LEARNING_SAFETY_UNKNOWN` are now safety codes; the slot is recorded in the run audit and the next rewrite takes the next number, refused above revision 4 | Matches |
| A safety failure of the first story is terminal | The first-story recovery accepts only `STORY_OUTPUT_INVALID` | Matches |
| The one recovery rewrite after a quality failure | A safety failure of it ends the run (there is no earlier checked story); no second recovery | Consistent with the rule |
| Fallback is tried before a safety failure | In `story_writer/pipeline.py` an unsafe draft reaches the fallback, and a fallback must answer PASS (source read; the folder belongs to another session) | Matches |

Gaps:

| Id | Gap | Effect | Proposed |
|---|---|---|---|
| R1 | When the backend's own displayed-text check refuses a story, the run error code is `LEARNING_UNSAFE` or `LEARNING_SAFETY_UNKNOWN`. The Teacher web has a safety text only for `STORY_SAFETY_UNSAFE` and `STORY_SAFETY_UNKNOWN` | Fails closed, but the teacher gets no safety explanation | Map the two codes (one public code in the backend, or two more entries in the web); needs approval |
| R2 | A draft that is invalid for a quality reason is rejected as `STORY_OUTPUT_INVALID` before the backend's displayed-text decision, so a draft that is both is recorded as a quality failure | The text is discarded either way; a first story stays recoverable; no G2 receipt of the backend for it | Accept in writing, or decide safety first |
| R3 | The PostgreSQL behaviour of slot counting across both routes was not exercised here | Unverified | The coordinator runs the PostgreSQL tests on a throwaway database |
