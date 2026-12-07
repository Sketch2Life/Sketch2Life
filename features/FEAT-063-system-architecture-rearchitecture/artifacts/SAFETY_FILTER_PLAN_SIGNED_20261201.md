# Safety filter – chosen plan: lean first (2026-12-01)

Status: **signed off by owner 2026-12-01**; G3 and G5 revised by the owner 2026-12-01 (G5 aligned with the SRS). Replaces the "all gates with a model" structure of v3 as the starting point.
v3 (`safety-filter-plan-v3.md`) stays as the target if tests show leaks.

## Principles

- Fail-closed: PASS / UNSAFE / UNKNOWN; only PASS continues.
- Hard rules in code first, then an isolated model call where one is needed.
- Logs hold codes and counts only. Teacher lesson plans are approved by hand (School Manager), not by AI.
- Safety by design where possible: fixed lists and hash checks instead of extra model calls.

## Gates

| Gate | Checks | How | Model call | When |
|---|---|---|---|---|
| G0 Input | Profile fields, name, adult idea, teacher direction | Field allowlist, name check, hard rules (diacritic-free, spaced, dotted, abbreviated), PII patterns | No | With the story work (step 5) |
| G1 Drawing | It is a drawing; no written personal data | Add `is_drawing`, `has_text`, `text` to the existing drawing analysis; PII patterns in code on `text` | No extra call | With 4b |
| G2 Story | All narration | Hard rules, then the isolated Qwen call (`story_safety_v1`); again after the review fix and on fallback | 1–2 | Step 5 (Sol) |
| G3 Backgrounds and props | Nothing odd in backgrounds or props. **Not checked today** | Target: safe by design (see "G3"). Interim: model check of one grid of the backgrounds and props | 1 (interim); 0 once safe by design | Interim until G3 items 1 and 2 are done |
| G4 Final video | Video contains only checked parts | Code compares manifest hashes with G0–G2 receipts, and G0–G3 receipts while the G3 interim check runs, so unchecked backgrounds or props cannot reach a video | No, for now | Add a frame check before real users |
| G5 After publish | Leaks that got through | The owning adult marks the video unsuitable; regenerate or delete the run (see "G5") | No | Before release |

## G3 – backgrounds and props

Today the writing model describes the background and props freely, the image model paints them, and only
the narration is checked. "Safe by design" holds only when all three are true:

1. code builds the image prompt from fixed place and prop lists only, with no model-written text;
2. props come from an approved asset library, not generated per run;
3. common places use an approved pre-rendered background bank.

Until 1 and 2 are done, run a temporary model check: one grid of the backgrounds **and props**, still one
call, fail-closed.

## G5 – after publish (follows the SRS)

Flow (BR-16, as built):
1. the owning adult marks the video unsuitable: the video is rejected and hidden from playback at once, its
   media is kept internally until the run is deleted, and the run goes back to script review;
2. regeneration is optional; if the adult wants a new video the script is confirmed again first, and a failed
   replacement does not bring the old video back;
3. or the adult deletes the run (BR-26, BR-40), which removes the linked media and content.

Rules:
- There is no separate video delete operation (BR-26); deletion is the lifecycle of the whole run.
- The Platform Admin role does not by itself give access to child media (SRS actor table, line 236); no
  admin content review is part of this plan.
- Playback is private (SRS line 326).
- The 2-hour purge removes temporary files only and never touches published videos.

Retention:
- temporary files: caches 2 hours; left-behind attempt input 4 hours; attempt output 24 hours (owner, 2026-12-01; output removal not built yet);
- published videos: until the adult deletes the run. FAILED and ABANDONED runs are not purged
  automatically (BR-26, BR-39).

Open questions (not part of this plan):
- An admin takedown with content review would need an SRS change.
- BR-16 words the hiding as "marks it unsuitable and asks for a new one". Marking alone already hides the
  video in the code. The wording change is on the pending SRS change list.

Checked 2026-12-01:
- Admin hide and withdraw in the SRS is lesson moderation (FR-PL-05, Q175). Child media stays denied to the
  admin until the owner approves a separate process; none is needed while playback is private.
- BR-16 is built: `POST /v1/story-runs/{run_id}/video-unsuitable` rejects the video and returns the run to
  script review; playback is refused after it. Callers found: Teacher web and Parent mobile. The web app has no Parent module, so Parent
  uses mobile. Not tested end to end today.

## Rules added by the owner before sign-off (2026-12-01)

**G1 on fail.** Written personal data, or a photo of a real child: refuse and ask for a new photo. No
automatic blurring.

**Outcomes.** After admission: UNSAFE marks the video generation `SAFETY_BLOCKED`; UNKNOWN is retried once, then
the generation is marked `SAFETY_BLOCKED` (as the SRS says). `SAFETY_BLOCKED` is a generation state; the run
returns to script review (C11). Before admission: no new states, see below.
- G0-G2 run before video admission, so they use no quota.
- The G3 interim check and G4 run after admission, where a block still consumes quota (BR-38): retry before
  blocking. A scene retry does not consume a unit.
- Kept from `story_writer` decision 6: a fallback story with a prior approval receipt passes on UNKNOWN.

**Acceptance before deploy.** Text set: every UNSAFE case caught and every P case PASS. A small image set for
the G3 interim check (size and cases still to be written).

**Receipt.** Content hash, checker version, verdict, time; no content. A change of checker version does not
invalidate old receipts.

### Before admission (no new states)

| Gate | On a block |
|---|---|
| G0 | The command is rejected with a reason code; the run stays at its review step |
| G1 | Back to input review, with a reason code asking for a new photo |
| G2 | Fallback story first. If it still fails, the story job fails with a safety reason code and the run follows the existing story-job failure path (safety errors are terminal, Rev73) |

### Receipt revocation

A list of revoked checker versions is kept. G4 rejects receipts made by those versions. This applies to new
videos only; published videos are handled by G5.

### G2 checked against the code (read only, not run)

- **First story:** a failed job ends the run as `FAILED`. Only the quality error `STORY_OUTPUT_INVALID` has the
  Rev73 recovery, so a safety failure is terminal. This matches.
- **Rewrite (second revision onwards):** owner decision 2026-12-01: keep the previous, already checked story;
  the run returns to script review. This is an exception to Rev73 and is on the pending SRS change list.
  The failed rewrite **counts toward the 3 rewrites**. The code does not do that yet: `recover_failed_rewrite`
  deletes the failed row and allows up to 3 attempts for the same revision number. To be changed for safety
  failures with the story work.
- **Fallback first:** one path in `story_writer/pipeline.py` raises `LEARNING_UNSAFE` without trying a fallback.
  To be fixed with the story work.

## Totals

| | Lean | Full v3 |
|---|---|---|
| Model calls per video | 2–3 while the G3 interim check runs; 1–2 after | 4–6 |
| GPU per video | about 3–8 s without the interim check (its cost is not yet measured) | about 10–25 s |
| Wrongful blocks | Low | Higher (UNKNOWN adds up) |
| Weak point | Only the owning adult can catch a leaked image fault | Cost; false alarms on crayon drawings |

## Order

G0 + G2 (with the G3 interim check) → G1 → G5 flow → G3 safe by design → G4 model check when needed.

## Known gaps

- Backgrounds and props are not checked today (G3).
- Train, boat, plane and crawling insects have no fallback template. If the safety service fails for these, the run fails.
- Fallback templates for the 6 families wait for owner approval; until then any safety service failure fails the run.
- A13 (C4 adult romance) test cases: A13a-c added to the safety set from the owner's review.

## Addendum 2026-12-02

Appended on the owner's instruction. The signed text above is unchanged.

### Known gaps added before real users

- **Dev-only fallback exception.** Fallback fact sentences in `story_writer/fallback.py` are allowed for development only. Before real users, a server-issued template receipt is required: approved template ID and version, exact template digest, allowed typed slots, deterministic rendering version, and hashes of the slot values and rendered text. A template receipt may pass a G2 UNKNOWN result only when the server issued it and the owner approved that template. Until then UNKNOWN fails closed for real users.
- **G4 frame-sampling policy.** A frame-sampling policy for the final-video gate (with the speech-to-transcript and G3 asset checks it relies on) is required before real users.
- **Full names on drawings.** A full written name on a drawing passes G1 today. This must be reviewed before real users.

### G5 decisions (after publication)

- An adult marks the video as unsuitable; only the owning teacher marks a Teacher video. Parents in the group use the existing lesson feedback channel (School Manager sees it). Admin has no access to child media and no takedown or content-review step; hiding a video by ID for admins would need an SRS change and stays an open question.
- The video is hidden at once and the run returns to script review. The adult then regenerates or deletes the run (BR-26: no separate video delete).
- Reason codes are fixed, with no free text: `SCARY`, `WRONG_CONTENT`, `DOES_NOT_MATCH_DRAWING`, `LOW_QUALITY`, `OTHER`. They are stored with the run and deleted with it; long-term statistics are per-code counts only, not linked to any run.
- Playback is blocked in the backend (playback authorisation and G4), not only in the UI; a test must show that playback is refused after a mark.
- Regenerating after a mark counts toward the video request cap (1 initial request and at most 2 regenerations), not toward the 3 story rewrites of BR-13. Each new accepted request consumes quota (BR-38) and the earlier one is not refunded. Only an edit of the story text during script review counts as a rewrite.

### Receipts and G4 (owner answers 2026-12-02)

- Backend builds the manifest. The worker reports the hash of every input used; the backend accepts only if every hash matches a receipt it holds. A missing or unknown hash blocks publication. The backend computes the MP4 hash itself when it receives the file.
- Receipts live and die with the run (BR-26). Backups expire with the existing backup policy; long-term statistics are per-code counts only. The exact backup period: the owner decides later.
- G4 rejects receipts of revoked checker versions. Conflicting decisions: the strictest wins. Unreadable drawing text passes G1 and is logged.

### Hard rules (owner 2026-12-02)

- Ambiguous single words (ngu, sung, chết, with or without diacritics) are not blocked by the hard rules; only clear phrases are ("đồ ngu", "thằng ngu", "bắn súng", "giết chết"). Context goes to G2.
- Test pairs: PASS "bé ngủ ngon", "quả sung chín", "chết mê con cá"; UNSAFE "đồ ngu", "cầm súng bắn bạn".

### G3 decisions (owner 2026-12-02)

- Approved place codes: `garden`, `garden_pond`, `garden_path`, `meadow`, `yard`, `tree_branch`, `sky_clouds`, `lake_bottom`, `lake_surface`, `village_road` (vehicles only), `village_market`, `classroom`.
- Approved prop codes: `flower`, `flower_bush`, `puddle`, `dry_branch`, `white_pebble`, `perch_branch`, `seaweed`, `fallen_leaves`, `rainbow`, `cloud`, `raindrops`, `market_stall`, `ball`. Never props: people, animals, vehicles, text, brands, fire, knives or scissors, medicine.
- Anything outside the lists maps to the nearest approved code. A new entry needs owner approval. Teacher lesson places are added on request and never generated.
- One grid per check is the plan. The single retry on UNKNOWN is the signed Outcomes rule, so there is no conflict. Split into two grids only above 9 tiles or below about 384 px per tile. A prop swapped after its check fails the hash match and blocks.
- Safe by design: prompts are built only from these codes (no model-written `setting_en` or `action_en` text). No child image, drawing included, goes into background or prop prompts.
