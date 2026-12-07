# FEAT-099 plan, revision 9: scenes that follow the story, and the faults of the first video

**Status: AWAITING_APPROVAL (2026-11-28). Nothing here is built.**

Builds on Rev 8 and the first complete video (`../evidence/full_video/`). Research:
`../research/STAGING_AND_FIXES_RESEARCH.md`. The `layers` engine stays behind its switch; the SRS amendment is still
unsigned and gains the scene staging below.

## 1. Scene staging

Each scene gets a stage, a small closed record (`scene-stage` version 1):

| Field | Values (first set) | Effect |
|---|---|---|
| `place` | meadow, garden, road, water, sky, night, room, forest, farm, pond | which reviewed picture |
| `light` | day, evening, night | evening graded on the CPU from the day picture; night painted |
| `things` | 0 to 2 of: flower, hive, tree branch, nest, house, rock, grass tuft, and others agreed with the library | reviewed cut-outs placed on the ground or a branch |
| `view` | wide, medium, close | subject size, picture zoom, soft background when close |
| `action` | stay, come in, go away, go to (thing), land on (thing), cross, rise, come down | a path with depth: farther is smaller and higher, with the shadow following |

Rules:

1. **Words and picture agree.** A thing or place the narration names must be on the stage. If the library cannot show
   it, the scene stays neutral and records what was wanted; it never shows something that says otherwise.
2. Two neighbouring scenes never have the same place, view and light together; a short cross-fade joins scenes.
3. A part or count scene is close or medium and keeps the whole subject in the frame.
4. The child's drawing is only placed, scaled, turned and moved, as now.

Who fills the stage:

- **First, no model change:** a pure function in the domain reads `setting_en`, `action_en` and the narration (the
  writer already produces them per scene).
- **Then:** the writer returns the five fields from closed lists, and the same function checks and repairs them. The
  adult sees the staged stills before confirming, as today.

## 2. Fixes

| # | Fix | Accepted when (automatic unless said) |
|---|---|---|
| F1 | Number pieces in one direction (left to right, ties top to bottom); numbers outside the drawing, outward from its middle, with a short line | on the recipe and painted drawings: order follows position; no two numbers overlap; no number covers more than a tenth of its piece |
| F2 | A scene lasts its voice plus the action, 6 s at least; the video stays 30 to 90 s | no silence over 2.5 s without a planned action; length rule tested at the edges |
| F3 | The name ring shows about 2 s, then goes; no ring around the whole subject as a fallback | no ring longer than 2.5 s; none larger than the frame |
| F4 | The camera never cuts the subject | frames with any part of the subject outside the view: 0 |
| F5a | Drop repeated masks; give outline strokes to the part they edge; try the cutting routes in order and take the first accepted | recipe drawings moving: not fewer than today (78 of 105 with true masks); wheels, wings and swimming not worse |
| F5b | Replace the "comes off" and "cut through" limits for legs with a check on the posed frames (new gaps in outlines, loose pieces); overlapping near and far legs move as a pair or with a shorter step; three legs hop | at least 3 of the 4 painted animals move, **and the owner sees no break** in their clips |
| F5c | Only if F5b fails: deform the drawing as one mesh | same bar; stop and report if it fails too |
| F6 | The assembler's label filter works on Windows | a test with a drive path |

## 3. Pictures

Reviewed library (recommended, research section 4): about 30 more drafts (new places, second views, things on plain
paper cut out with `paper_mask`). Nothing reaches the product without the owner's yes to that picture
(`assets/generated/` to `assets/approved/`), the 14 waiting backgrounds included.

## 4. Phases

| Phase | Work | GPU | Ends with |
|---|---|---|---|
| P1 | F1 to F4, F6 | none | tests |
| P2 | stage record, derivation from today's script, renderer: views, depth paths, light, stand-in things, cross-fade; stills follow | cents for the voice and an L4 cut | **check T1: a new bee video with the draft pictures**; the owner judges |
| P3 | F5 on legs | none | clips of the painted animals; owner judges |
| P4 | paint places and things, review sheet | about 5 L40S minutes, cap 10 | owner approves picture by picture |
| P5 | writer returns stage fields (worker and backend contract, offline tests, deploy), one story from the real writer | about 10 to 15 L40S minutes, cap 20 | **check T2: one video from a real story and approved pictures** |

Work goes test first. Each GPU phase is listed and asked before it runs. P1 to P3 need no new approval between them;
the work stops at T1 for the owner's view before P4.

## 5. Acceptance for the revision

1. In the bee video, each scene's place, view and light suit its sentence; the last scene shows going home to a hive.
2. No two neighbouring scenes look the same (rule 2), checked automatically and by the owner.
3. F1 to F4 and F6 pass; F5 passes or its failure is reported with the clips.
4. A story naming something the library lacks produces a neutral scene and a record, never a contradiction (tests with
   a list of such sentences).
5. The same input gives the same frames. Render time per 10 s scene stays under 30 s on this machine.
6. The owner's yes at T1 and T2.

## 6. Out of scope

3D, video models, painting live for a child's video, parallax from depth (later, if the layers still feel flat),
changes to the app beyond the stills it already shows, signing the SRS amendment, commits and pushes unless asked.

## 7. Risks

| Risk | Answer |
|---|---|
| Keyword derivation misreads a scene | rule 1 falls back to neutral; P5 replaces it with closed fields |
| Composed pictures look pasted on | one painting style, ground shadow, light grading; judged at T1 before more is painted |
| Library too small for the stories | the writer is limited to it; missing wishes are recorded and painted in batches |
| Legs still break | T-clips are judged by the owner; three-legged and failed cases keep moving as a whole |

## 8. Owner's choices

1. Pictures: A reviewed library (recommended), B painted live, or C both.
2. Approval of this plan. Without other word: A, phases in the order above, stop at T1.
