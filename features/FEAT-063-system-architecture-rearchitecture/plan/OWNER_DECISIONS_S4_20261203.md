# Owner decisions: stage S4 fallback wording, 2026-12-03

Feature: FEAT-063. Source: project owner, direct chat message on 2026-12-03, reviewing `FALLBACK_WORDING_DRAFT_S4_20261203.md` as committed in `89d84c10` (SHA-256 `56667EB88A31A7828903739D9D5153DF9C0FEE20AF0791FBEA10EB78C11CA4E3`). The message named no hash. This record is not an implementation approval; stage S4 code waits for the approval of the revised wording.

| Item | Decision |
|---|---|
| Section `rail` | Approved as written. A later note in the same message also names the three "rộng và thoáng" wish sentences, which include rail-wish.3; that sentence is left as written and the question is put back to the owner. |
| Q3 subject words | Approved. |
| Q2 last resort | Approved with conditions: `{subject}` is the adult-confirmed subject (`confirmed_subject`), at most three words, through the hard safety rules and G2; never the raw model label. |
| Q4 duck and chicken | Approved with a condition: after a rig check; they have two legs and the walker4 rig expects four. |
| Sections `air`, `water`, `insect`, `crawler` | To be revised: writer motion checks, narration without a matching picture, and an airborne obstacle for the insect story. |
| At render | Verify that `go_to` toward the rainbow does not pull the boat upward (water uses `cross` in revision 2) and check the plane. |

## Approval of the wording (2026-12-03, later message)

The owner approved revision 2, as committed in `5c77bd2b` (SHA-256 `1985743A3C75D7EED68835D24ACC9CDC363AB81E48F316C6BBFDF0B7C3387939`; the message named no hash), sentence by sentence for `air`, `water`, `insect` and `crawler` as written, with two changes:

| Id | Change |
|---|---|
| rail-wish.3 | "Con đường phía trước rộng và thoáng." is replaced by "{name} đi tới phía trước." |
| crawler-try.2 | "Từng chiếc chân bám đất thật chắc." is replaced by "Những cái chân nhỏ bám đất thật chắc." (the part word "chân" stays) |

This closes the rail question of the table above. With `rail` (approved earlier) all five new sections are approved wording under OD-4. The render checks of section 6 of the wording file stay open: air-retry `go_to` toward the rainbow, how each vehicle and insect is drawn, and the two-legged rig for duck and chicken.

## Boat sentences (later message of 2026-12-03)

Source: project owner, direct chat message on 2026-12-03, in the order of conditions on the proposals for the failing items (item 12).

| Id | Decision | Result |
|---|---|---|
| water-try.1 | Change to "{name} thử đi qua đám rong." | Changed in `fallback_templates.md`. A mixed boat story now resolves the seaweed obstacle for "thuyền" and "tàu thủy" (offline check). The renderer hears "đi qua" as travel; it heard nothing in "lướt qua". |
| water-wish.1 | Change "lướt đi trên mặt hồ" to "{intro} đi trên mặt hồ." only if "lướt" breaks the renderer. | Not changed: the renderer hears the sentence as walking travel through "đi trên" (`verbs.pace_of`), and the mixed template has no finding on it. |

`FALLBACK_WORDING_DRAFT_S4_20261203.md` is pinned by hash in the approval and keeps the earlier water-try.1 sentence; this record governs.
