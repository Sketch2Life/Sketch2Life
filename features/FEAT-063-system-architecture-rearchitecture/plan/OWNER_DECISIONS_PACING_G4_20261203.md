# Owner decisions of 2026-12-03: pacing hard limit, G4 trust boundary, walker4 try beat, Parent mobile test

Recorded from the owner's answers to four open decisions. They complete, and where stated change, the approved Rev7 story plan (`STORY_OBSTACLE_RESOLUTION_PLAN_REV7_20261202.md`) and the approved G3 and G4 plan (`SAFETY_G3_G4_IMPLEMENTATION_PLAN_20261203.md`). Implementation jobs read this file together with those plans.

## 1. Hard limit of the planned video length (Rev7 item F, check 2)

- Above the 35 s band target the pipeline alerts (`VIDEO_PLAN_OVER_BAND_TARGET`) and the video renders.
- Above 38 s (`BAND_HARD_MAX_SECONDS`, read from the age profile) it fails with `VIDEO_PLAN_OVER_BAND_LIMIT`.
- Never above the SRS maximum of 90 s.

## 2. G4 trust boundary (G3 and G4 plan, steps S2 and S3)

The backend video worker is the trusted side. Conditions that S2 and S3 must meet:

1. The worker computes every hash itself, in the composing process, on the exact bytes fed to composition, using the same canonical form that the G0, G1 and G2 receipts used. If an asset is resized or re-encoded between receipt and composition, the plan names which bytes the receipt and the manifest hash, so both refer to the same content. Decision for implementation: the G3 receipt and the manifest hash the bytes in the form the renderer composes (after any resize or re-encode done before composition); thumbnails exist only for the model grid and are never the hashed subject.
2. Every asset received from Modal (cutouts, backgrounds, props) is re-hashed by the backend on receipt. A hash declared by Modal is only a consistency check (mismatch blocks), never evidence.

## 3. Walker4 try beat (changes the Rev7 sentence table and the V3 record)

- "Lối này dẫn tới bãi cỏ." is restored (6 words) and is **optional** (unmarked). It replaces "Lối này tới bãi cỏ.", which is dropped; the open wording choice is closed.
- The `[resolve]` sentence "{name} bước qua vũng nước." alone is the mandatory sentence of the try beat (slot rule 1 allows one mandatory sentence).
- Walker4 try beat after the change: P "{name} đặt chân thật nhẹ." (6, part), R "{name} bước qua vũng nước." (6, resolve), optional "Lối này dẫn tới bãi cỏ." (6). Mandatory 6 words; scene without a fact 18 words (cap 23). With a fact the optional sentence gives way first, then the `[part]` sentence, never the resolve sentence.
- The V3 record and the word counts use these numbers. Tests of slot rules, the mandatory-word budget and pacing (item G) are updated to match.

## 4. Parent mobile video-unsuitable test (release blocker)

The Parent Expo contract test stays skipped for now. **Release blocker before real users:** with G5 decision A the parent marks a video unsuitable from the mobile app, and the signed safety plan states that this flow is not tested end to end. At least the parent video-unsuitable flow must have a running (not skipped) test before real users.
