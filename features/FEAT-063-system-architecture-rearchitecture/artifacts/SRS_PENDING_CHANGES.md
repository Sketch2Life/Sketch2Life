# SRS pending change list

**Items 1-4 were applied to the Vietnamese SRS as Rev80 on 2026-12-01** (section 31.23). Still due: the English copy, the MoMo mention in `DATA_TABLE_REGISTER.md`, and the code change for item 4. The text below is the list as decided.

Changes the owner decided for the next SRS revision. **Nothing here is applied to the SRS yet.** The next
revision applies them, updates `docs/context/SRS_AUTHORITY.md` and syncs the English version in the same pass.

Recorded against the canonical SRS at Rev79 (SHA-256 starts `188F5354`). Line numbers refer to that copy.

| # | Where | Change | Reason / state of the code | Decided |
|---|---|---|---|---|
| 1 | BR-16 (line 274); the Q115-Q118 summary row (line 1322) | Marking a video unsuitable hides it at once; regeneration is the adult's choice | The code already does this (the video is rejected and the run returns to script review) | Owner, 2026-12-01 |
| 2 | BR-38 (line 296) and every other MoMo mention | MoMo is removed; VNPAY is the only payment method | 33 lines of the SRS mention MoMo (below). `DATA_TABLE_REGISTER.md` mentions it once | Owner, 2026-12-01 |
| 3 | BR-13 (line 271) | The internal story quality fix (at most 1 round) creates no story revision and does not count toward the 3 AI rewrites | `story_writer` decision 4; the fix is recorded | Owner, 2026-12-01 |
| 4 | The Rev73 rule "safety errors are terminal" (history row; BR-13 and section 6.1.1) | Exception: a safety failure on a **rewrite** keeps the previous, already checked story and returns the run to script review. The failed rewrite still counts toward the 3 rewrites | The code already returns to script review; it does **not** count the failed attempt against the 3 rewrites (it allows 3 attempts per revision slot) | Owner, 2026-12-01 |

MoMo lines in the SRS: 41, 181, 219, 286, 296, 374, 603, 614, 685, 703, 728, 827, 952, 1153, 1237, 1287, 1318, 1500, 1524, 1760, 1886, 1927, 2030, 2190, 2289, 2415, 2531, 2658, 2689, 2767, 2973, 3005, 3118.

History rows and the record of earlier decisions are historical: mark them superseded rather than rewriting them.

## Also due in the same pass

- The English version stops at Rev78: it lacks Rev79 (no LTX).
- The Vietnamese header still says "Rev58-Rev78".

## Added 2026-12-20 - story video: 2D character sheets (owner decisions, not yet in the SRS)

Applies to section 31.22 (composited story video). **Applied to the Vietnamese SRS as Rev83 (section 31.25) on 2026-12-20; sign-off of Rev83 is due. The English copy and `docs/context/SRS_AUTHORITY.md` (hash) are still to update.**

| # | Where | Change | State of the code | Decided |
|---|---|---|---|---|
| 5 | Section 31.22 (video subject) | The subject of the video is always a Gemini-redrawn 2D sheet of the child's drawing, never the child's own strokes. Every sheet Gemini returns is used by the engine. One crayon style for all figures of a subject | Pipeline in `infrastructure/gemini/designer.py` and `board.py` | Owner, 2026-12-20 |
| 6 | Section 31.22 (sheet flow) | One numbered character board per subject: living things = band 1 turnaround (5 views, side view = model) + band 2 two poses; made things (boat, plane) = model + turnaround + motion bands; a motion sheet (walk cycle, rock, drink) is drawn by a separate call when the board has none. No oversized model figure. Figure numbers are drawn in the call and erased by code | Bicycle and fish use their own board words; fixer batch in progress | Owner, 2026-12-20 |
| 7 | Section 31.22 (redraw rule) | The child's drawing is only a reference: the redraw may deviate about 45% and match about 55%. A subject with a faulty figure gets a second call that redraws only that figure; at most 2 paid Gemini calls per board, no retry; if call 2 fails the call-1 board is kept | Bicycle: 2 calls, `attempts=1` | Owner, 2026-12-20 |
| 8 | Section 31.22 (backgrounds, props) | Backgrounds and props come from the picture library by tag; the CPU draws no scenery. Narration and captions stay in step with the picture. `rig.json` is the single source of joints. A train runs only on rails | O1-O6 rules in the fixer brief | Owner, 2026-12-20 |

| 9 | Section 31.25 (further sheets) | No motion sheet for any subject. Motion comes from an automatic skeleton and soft skinning built from the model figure by code. Families: elephant, dog/cat, person, fish, bird; vehicles use their own mover | `core/arap.py`, `families/*/auto_rig.py`, hooks in `families/rig_motion.py` | Owner, 2026-12-20 |
| 10 | Section 31.25 (third party) | ARAP port from Meta AnimatedDrawings (MIT) and CMU mocap BVH clips are vendored; licences in `THIRD_PARTY.md` and `SOURCE.md` | `resources/third_party/` | Owner, 2026-12-20 |
| 11 | Section 31.25 (scope) | 15 fixed story topics, no truck; chicken is a ground bird | RV3 scope | Owner, 2026-12-20 |

Rows 9-11 were applied to Rev83 (section 31.25) on 2026-12-20, before Rev83 was signed.

Final pass 2026-12-20: the Open bullet of section 31.25 now records the state of the 15 topic videos, and the English copy has Rev83 (header row, contents entry, section 31.25). Still due: `docs/context/SRS_AUTHORITY.md` (hash of the Vietnamese file and of the English copy; governance, owner decides), the owner's sign-off of Rev83, and the owner's confirmation that Gemini receives the child's drawing cut to the subject.
