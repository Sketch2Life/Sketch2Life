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
