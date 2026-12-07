# ADR-0028: one AI pipeline from the drawing to the knowledge video

- **Status:** Proposed (FEAT-101; the owner approved building Plan Rev 2 on 2026-11-28). Built; tried on the Modal
  `dev` workers outside the app. What was measured is under the feature's `evidence/`.
- **Date:** 2026-11-28
- **Supersedes:** nothing yet. With the switch off, ADR-0026 (LTX) and ADR-0027 (learning script) hold as before.
- **SRS:** FEAT-063 v2.7-draft, unsigned. This ADR does not amend it; the draft amendment is
  `features/FEAT-101-ai-knowledge-video-pipeline/plan/SRS_AMENDMENT_DRAFT.md`.

## Context

The video's places, props and knowledge came from short hand-made lists, so most subjects got plain scenes and
unchecked facts. The owner asked for one pipeline in which models make the choices and the output is held to a shape.

## Decision

1. Switch `SKETCH2LIFE_STORY_PIPELINE` (off by default), with the `layers` video engine.
2. **Facts** are chosen by the backend before the story model writes: a card built from one encyclopedia page, where
   every sentence carries a quote that code finds in the page and a second model request supports; else a card of the
   wider group; else sentences made by code from the confirmed name and the seen features. Only the subject name
   leaves for the lookup, and only when a contact address is set.
3. **Director:** the story model writes, per scene, the sentences around the facts, an English background, up to three
   props and the renderer's stage from closed lists. Code places the facts word for word. A separate request reviews
   each scene; flagged scenes are rewritten at most twice. A new claim leaves the scene with only its facts, an unsafe
   one stops the story, other doubts are shown to the adult. Amended 2026-11-29 (`plan/STABLE_OUTPUT.md`): the story
   does not speak of the drawing, its paper or its viewer, and code drops such sentences; a prop is a small separate
   thing, never scenery and never one the background names.
4. **The plan of a scene** is stored in the learning block of the story: `direction` {`background_en`, `props`} per
   scene and `review` {`scenes`: [{`scene_index`, `flags`}]}. The backend checks both again and drops a direction it
   would not paint. There is no migration and no second contract between the stages.
5. **Pictures:** the image worker paints each background and prop from checked words inside a fixed frame (no people,
   animals or text). The vision model answers closed questions about each picture; a rejected one is painted again
   with another seed, three tries in all. A prop is cut by SAM 3, asked for by its
   English name, on the painting worker right after it is painted (amended 2026-11-29). What that worker could not
   cut is asked of the separate cutting worker, waited for 45 s (parts of the subject: 90 s) and then given up. The
   prop is cut from both: all SAM marks plus what is drawn and joined to it (amended 2026-11-29), so SAM decides about
   enclosed white and colour keeps itself. A cut by the colour of its paper on the CPU is the last fallback. The cancel request sent then is no guarantee: in the
   trial of 2026-11-29 one of two calls cancelled while queued ran anyway, and the other still started a container. A picture that cannot be painted, checked or cut is
   replaced by what the renderer draws itself.
6. **The child's drawing** is never redrawn; reading its parts and cutting them stay as FEAT-099 built them.
7. **Overlap:** a confirmed subject is looked up before its story is asked for; painter and voice are warmed when the
   script is asked for; voice and pictures are made while the adult reads; workers keep results for two hours by a
   hash of the input.

## Consequences

- Facts can still be wrong (source or both model passes); the adult's review is the last check, and the screen says
  how far the facts were checked.
- Painted pictures cost GPU time, also for scripts that are changed or rejected; each prop adds a cut on the same
  card (about 0.3 s). The painting model and SAM 3 held at most 25.8 GB of the 44.4 GB L40S together (measured
  2026-11-29, 20 pictures); should painting run out of memory, SAM 3 is released and the painting repeated.
- A moving subject's parts still wait for the separate worker; past the bound it moves whole.
- The painting model and its terms are not settled (P0a); the review's hit rate is not measured.
- Rules are held twice (worker and backend) and change together.
- The video worker needs several free processors to draw scenes at the same time.
