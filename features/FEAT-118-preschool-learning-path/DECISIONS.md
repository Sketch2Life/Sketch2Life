# Feature decisions

Record feature-local decisions here. Promote cross-feature decisions to `docs/adr/`.

A decision is `DECIDED` only where the RV3 plan records it as an owner decision. Everything else is
`OPEN`; a recommendation is a proposal, not a decision. A decided scope is not an implementation
approval (see `approvals/TASK_APPROVAL.md`).

## Decided by the owner (as recorded in the plan, 2026-12-12)

| ID | Decision |
|---|---|
| O-118-01 | Topics and lessons (recipe `subject_id`). Animals: cat, dog, fish, chicken, elephant (backups: rabbit, duck). Vehicles: car, bicycle, train, boat, airplane (backups: scooter, bus). Occupations: doctor, teacher, police_officer, firefighter, chef (backups: astronaut, farmer). 15 lessons in total. |
| O-118-02 | Product age scope is 36-71 months (3 to under 6), child profiles included. |
| O-118-03 | Each lesson teaches exactly 4 ideas: name, one visible feature, sound or use, where it lives or works. No science terms, digits, units or measurements (the exact number rule is D17). |
| O-118-04 | The guide sound is spoken narration that says what is being drawn: one pre-generated clip per recipe step, no model call at runtime. Not sound effects. |
| O-118-05 | The 15 lessons use fixed, prepared assets: one authored stroke guide (recipe) per lesson plus its prepared voice clips, shipped with the app. A path lesson always uses its own recipe guide and never a catalog drawing. Free drawing outside the 15 works as today, without narration. No backend stroke-motion contract is built. |
| O-118-06 | The owner or team members write and review all lesson content and narration text. |
| O-118-07 | Lesson knowledge lives in each lesson's `subject_learning_notes` (fact source `LESSON`); RV3 has no knowledge-card work. |
| O-118-08 | Path lessons teach all 4 ideas in plot mode too. |
| O-118-09 | RV3 note item 4 means subject motion in the story video (P15), not stroke drawing in the app. P12 (stroke-drawing effects) is dropped and its number is not reused. This closes D22. |
| O-118-10 | P16 (error fixes and UI) is in the plan but is not to be done now. |
| O-118-11 | The school review notes are added to the plan as P17-P21. Adding them does not settle their design. |
| O-118-12 | A separate test document and test-case catalogue, and all commit and push steps, are excluded for now. The school's Excel testing report (P20) is a separate school request. |

## Decided by the owner on 2026-12-13 (the plan recommendation accepted)

D1, D2, D3, D4, D5, D6, D7, D8, D9, D10, D11, D12, D14, D15, D16, D17, D18, D19 and D21 are DECIDED as
recommended in the table below. Conditions that stay: D6 needs the read-only staging count before
deploy; D14 needs the voice licence check and a separate word for Modal spend; D21 needs one approved
test story. Still OPEN: D13 (authors and reviewers), D20 (optional cuts), Q118-01 (how to amend the
signed-off SRS), Q118-02 (video model against the no-repaint rule).

## Open decisions

| ID | Question | Recommendation in the plan | Blocks |
|---|---|---|---|
| D1 | Teacher direction: cap input at 600 with a counter (A), or raise the story limit to 1000 and shrink the objectives budget under the 2000 worker cap (B)? | A: no worker change | T03 |
| D2 | Objectives: help text only, or also cap input to 6 x 200? | Help text only | T03 |
| D3 | Reuse `WHAT_IT_IS` / `PART` / `USE` for the 4 ideas and add one kind `PLACE`? | Yes, one new kind | T01, T04, T05 |
| D4 | Preschool video: 5 scenes with 4 facts, or 4 scenes? | 5 scenes; one carries no new fact | T04 |
| D5 | Teacher notes for 36-71 months that break the 4-idea rule: warn or block? | Warn | T04 |
| D6 | Existing profiles aged 72-120 months: keep readable, no new stories, editable down into range, no migration? Needs a read-only staging count first. | Yes | T01, T07 |
| D7 | Occupation recipes: path-only subjects with the catalog unchanged (a), or a new catalog topic (b)? | a | T08 |
| D8 | Keep recipe level `simple` (written for 6-10) for all 15 lessons with new recipes at 5-7 steps, or add a stricter preschool level? | Keep `simple`; new recipes at the low end | T08 |
| D9 | Pack files under `backend/src/sketch2life/resources/lesson_packs/`, or in the feature folder? | Backend resources, tested | T09 |
| D10 | Path-to-lesson link by content hash (no migration), or a mapping table (migration)? | Content hash | T12 |
| D11 | Path screen: a third tile beside the two existing ones, plain ordered list, no lock or progress? | Yes | T13 |
| D12 | Art: reuse the 10 existing animal and vehicle recipes and author only the 5 occupations, or redraw all 15? | Reuse; redraw only what the team finds poor | T08 |
| D13 | Named author and independent reviewer for each pack and narration file? | Owner assigns | T10, T15 |
| D14 | Clips: VieNeu TTS preset voice "Hải Đăng" (needs a licence check and Modal CPU spend), or a recorded human voice? | TTS, after the licence check | T15, T16 |
| D15 | Narration mute toggle default on and remembered on the device? | Yes | T17 |
| D16 | Web Teacher player stays stage-based without narration in RV3? | Yes, Parent mobile only | T17 |
| D17 | Number rule as written in P4: digits and unit abbreviations always banned; number words banned only before a unit or time word; large-number words ("mươi", "chục", "trăm", "nghìn", "ngàn", "triệu", "tỷ", "tỉ") banned everywhere; "Một ngày nọ" allowed? | Yes | T01, T04, T05 |
| D18 | Free drawing at 36-71 months: at most 4 facts, `PLACE` optional, same content rules? | Yes | T01, T04, T05 |
| D19 | Empty teacher direction: still send objectives and activity title? | Yes | T03 |
| D20 | Cuts proposed by the code review, not applied: drop the web twin of the number rule and its warning (P4 step 5); add `previous_approved_sha256` only when a pack is first revised? | None; owner and teammates choose | T04, T09 |
| D21 | Turn on the plot story pipeline on staging if it is off? | Yes, after one approved test story; cost per story unknown | T19 |

## D17 exception: counting badges in the story video (decided 2026-12-14)

Digits may appear in the story video only as counting badges drawn on the picture (for example 1-4 on
wings, 1-2 on antennae), at most 5 in one count. Narration and subtitles contain no digits. The number
of badges equals the number said in the narration; if the parts cannot be counted to that number, no
badges are shown. Badges are small, sit at the outer edge of each part and do not cover the child's
lines. The rest of D17 is unchanged.

## Sound effects in the story video (decided by the owner on 2026-12-14)

The story video may play a real sound for an animal or a vehicle lesson. Background music stays off.
Occupation sounds are not decided. The SRS rule "no background music and no sound effects" (line 475)
is to be changed for this; the SRS itself is not yet amended. Proposed detail, not yet decided: the
sound plays after the narrator's invitation line, never over speech, from a licence-free file whose
source and licence are recorded.

## Open questions from the SRS draft and the school notes (no number in the plan)

| ID | Question | Recommendation | Blocks |
|---|---|---|---|
| Q118-01 | The SRS is signed off (D-226). Is the RV3 amendment applied as a new revision on the signed document with a new sign-off, or in another form? | None | T01 |
| Q118-02 | P17: which video model, if any? Section 31.22 (Rev79) removed image-to-video and says the child's drawing is not repainted. Would a new model replace that decision? | Spike first, then decide | T21, T22 |
| Q118-03 | P17: which settings may a teacher change (candidates: length, motion level, voice speed, setting), and does a teacher-chosen length override the system-chosen length of FR-AI-04? | None | T22 |
| Q118-04 | P18: where do licensed real photos come from, and who records their rights? | None | T23 |
| Q118-05 | P19: split the activity text into more fields, or raise the 700-character worker limit (Modal deploy)? | Keep `instructions_text` at 700 or less | T24 |

## Numbering note

The plan calls the SRS amendment "Rev88". The revision table of the current SRS ends at Rev82; labels
Rev83 to Rev87 appear there only as names of earlier proposals and evidence sections, and FEAT-116
records name an SRS "Rev83" that the SRS revision table does not contain. The revision number is
assigned when the amendment is applied.
