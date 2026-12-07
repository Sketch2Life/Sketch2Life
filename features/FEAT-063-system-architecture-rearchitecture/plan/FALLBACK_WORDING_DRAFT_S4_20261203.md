# Draft: new fallback wording (stage S4 of the story-script plan), 2026-12-03

Feature: FEAT-063. Status: **APPROVED WORDING** (revision 2 with the owner's two last changes; decisions and conditions in `OWNER_DECISIONS_S4_20261203.md`). The render checks of section 6 stay open. Nothing here is used by any code. Base: `STORY_SCRIPT_THINKING_PLAN_20261203.md` (SHA-256 `2D97916E...0F02`), section 4.6, and OD-4 of `OWNER_DECISIONS_SCRIPT_20261203.md`: new wording is approved sentence by sentence by the owner before use; the train uses an existing place, with no catalogue change. The V3 approved wording record is not edited.

Table format, markers and prop rule are those of `deployment/modal/srs_v23/story_writer/fallback_templates.md`. Review ids are `<section>-<beat>.<sentence number>`, counted left to right in the Narration cell; a replacement sentence is `<section>-<beat>.R`.

## 1. Sections

## air (máy bay)

`{call}` = chiếc. `{subject}` = máy bay. Place: sky_clouds in every beat. No feelings.

| Beat | Narration | Action | Prop | Obstacle | Part | No-part replacement |
|---|---|---|---|---|---|---|
| wish | [keep]{intro} bay trên bầu trời.[/keep] Cầu vồng ở phía chân trời xa. {name} bay chậm về phía trước. | enter | – | – | – | – |
| obstacle | [keep]{Subject} gặp một đám mây xám.[/keep] Mây che kín lối bay. Đám mây vừa to vừa dày. | stay | cloud | cloud | – | – |
| try | [resolve]{name} thử bay qua đám mây.[/resolve] [part]Đôi cánh giữ thân máy bay thật thẳng.[/part] Đám mây dần ở lại phía sau. | cross | cloud | – | cánh | Gió thổi nhẹ quanh thân máy bay. |
| retry | [keep]{Subject} bay tiếp về phía chân trời.[/keep] Cầu vồng dần hiện ra. {name} bay đến gần cầu vồng. | go_to | rainbow | – | – | – |
| success | [keep]{name} đã tới bên cầu vồng.[/keep] Cầu vồng sáng rực trên bầu trời. Cầu vồng cong thật đẹp. | stay | rainbow | – | – | – |

## rail (tàu hỏa)

`{call}` = chiếc. `{subject}` = tàu. Place: village_road for wish to try, village_market for retry and success. No rail is drawn, so no sentence names one. No feelings.

| Beat | Narration | Action | Prop | Obstacle | Part | No-part replacement |
|---|---|---|---|---|---|---|
| wish | [keep]{intro} lên đường tới chợ.[/keep] Chợ ở cuối con đường dài. {name} đi tới phía trước. | enter | – | – | – | – |
| obstacle | [keep]{Subject} dừng trước cành cây khô.[/keep] Cành khô chắn giữa lối đi. Cành khô vừa to vừa nặng. | stay | dry_branch | dry_branch | – | – |
| try | [resolve]{name} thử lăn bánh qua cành khô.[/resolve] [part]Bánh xe lăn chậm từng vòng.[/part] Cành khô ở lại phía sau. | cross | dry_branch | – | bánh xe | Lối đi phía trước đã thoáng. |
| retry | [keep]{Subject} đi tiếp về phía chợ.[/keep] Những sạp hàng dần hiện ra. Sạp hàng có mái che sọc đỏ trắng. | cross | market_stall | – | – | – |
| success | [keep]{name} đã tới chợ an toàn.[/keep] {name} dừng lại bên sạp hàng. Trên sạp có nhiều trái cây. | stay | market_stall | – | – | – |

## water (thuyền, tàu thủy)

`{call}` = chiếc. `{subject}` = thuyền, or tàu for "tàu thủy" and "tàu biển". Place: lake_surface in every beat. No feelings.

| Beat | Narration | Action | Prop | Obstacle | Part | No-part replacement |
|---|---|---|---|---|---|---|
| wish | [keep]{intro} lướt đi trên mặt hồ.[/keep] Cầu vồng ở phía cuối mặt hồ. {name} tiến tới phía trước. | enter | – | – | – | – |
| obstacle | [keep]{Subject} dừng trước đám rong.[/keep] Rong mọc kín lối đi. Đám rong xanh vừa dày vừa rộng. | stay | seaweed | seaweed | – | – |
| try | [resolve]{name} thử lướt qua đám rong.[/resolve] {name} đi tiếp thật chậm. Đám rong ở lại phía sau. | cross | seaweed | – | – | – |
| retry | [keep]{Subject} đi tiếp trên mặt nước trong.[/keep] Cầu vồng dần hiện ra. {name} tiến đến gần cầu vồng. | cross | rainbow | – | – | – |
| success | [keep]{name} đã tới nơi có cầu vồng.[/keep] Mặt hồ lấp lánh dưới cầu vồng. Cầu vồng cong thật đẹp. | stay | rainbow | – | – | – |

## insect (ong, bướm, chuồn chuồn)

`{call}` = chú. `{subject}` = ong, bướm, chuồn chuồn. Place: garden for wish to try, meadow for retry and success. The obstacle is airborne (cloud), resolved as in the flyer section.

| Beat | Narration | Action | Prop | Obstacle | Part | No-part replacement |
|---|---|---|---|---|---|---|
| wish | [keep]{intro} muốn tìm một bông hoa.[/keep] Nắng sớm trải khắp khu vườn nhỏ. {name} bay lượn quanh vườn. | enter | – | – | – | – |
| obstacle | [keep]{Subject} gặp một đám mây xám.[/keep] [keep]Mây che kín lối bay.[/keep] {name} nhìn đám mây to trôi chậm. | stay | cloud | cloud | – | – |
| try | [part]{name} dang rộng đôi cánh.[/part] [keep]{name} thử bay lên cao.[/keep] Phía trên vẫn còn một đám mây xám. | rise | cloud | – | cánh | Gió trên cao vẫn lạnh. |
| retry | [resolve]{Subject} thử bay qua mây.[/resolve] Bông hoa hiện ra phía trước. {name} bay đến gần bông hoa. | cross | cloud, flower | – | – | – |
| success | [keep]{name} đã đến bên bông hoa.[/keep] Bông hoa vàng nở bên chú {subject} nhỏ. {name} vui vẻ ở bên bông hoa. | stay | flower | – | – | – |

## crawler (kiến, sâu)

`{call}` = chú. `{subject}` = kiến, sâu. Place: garden_path for wish to try, meadow for retry and success.

| Beat | Narration | Action | Prop | Obstacle | Part | No-part replacement |
|---|---|---|---|---|---|---|
| wish | [keep]{intro} muốn tìm một bông hoa.[/keep] Nắng sớm trải khắp lối nhỏ. {name} chăm chỉ lên đường. | enter | – | – | – | – |
| obstacle | [keep]{Subject} dừng trước cành khô.[/keep] Cành khô chắn ngang lối đi. {name} ngước nhìn cành khô to. | stay | dry_branch | dry_branch | – | – |
| try | [resolve]{name} bò đi ngang qua cành khô.[/resolve] [part]Những cái chân nhỏ bám đất thật chắc.[/part] Lối này dẫn tới bãi cỏ. | cross | dry_branch | – | chân | {name} đi thật chậm và cẩn thận. |
| retry | [keep]{Subject} đi tiếp tới bãi cỏ xanh.[/keep] Hoa vàng nở trên bãi cỏ rộng. Bông hoa đợi {name} ở phía trước. | go_to | flower | – | – | – |
| success | [keep]{name} đã đến bên bông hoa.[/keep] Bông hoa vàng nở bên chú {subject} nhỏ. {name} ngắm bông hoa thật lâu. | stay | flower | – | – | – |

## 2. Last resort for any other label (for example robot)

No new sentence. The approved `static` section is used as it stands, with `{subject}` = the adult-confirmed subject (`confirmed_subject`), at most three words, after the hard safety rules and G2, and `{intro}` = "{Subject} {name}" ("Robot Na"). The raw model label is never used.

## 3. More subject words for existing sections (approved)

| Section | Today | Additions |
|---|---|---|
| walker4 | chó, mèo | thỏ, bò, trâu, lợn, heo, dê, cừu, voi, hươu, ngựa, gấu, sư tử, hổ, rùa |
| flyer | chim | vẹt, thiên nga, cú mèo |
| swimmer | cá | tôm, sứa |

Duck and chicken (vịt, gà) take the walker4 sentences only after a rig check: they have two legs and the walker4 rig expects four.

## 4. Changes of revision 2

| Id | Before | After | Reason |
|---|---|---|---|
| air-wish.1 | {intro} cất cánh bay lên trời. | {intro} bay trên bầu trời. | says rising, the action draws level flight |
| air-wish.3 | Bầu trời phía trước rộng và thoáng. | {name} bay chậm về phía trước. | background claim |
| air-obstacle.1 | {Subject} dừng trước đám mây xám. | {Subject} gặp một đám mây xám. | a plane cannot stop in the air |
| air-success.2 | Bảy sắc màu sáng trên bầu trời. | Cầu vồng sáng rực trên bầu trời. | the drawn rainbow has six bands |
| water-wish.3 | Mặt nước phía trước rộng và thoáng. | {name} tiến tới phía trước. | background claim |
| water-try.2 | Mặt nước gợn sóng nhẹ. | {name} đi tiếp thật chậm. | ripples are not guaranteed |
| water-retry (action) | go_to | cross | the goal is a sky prop |
| water-success.2 | Mặt hồ lấp lánh bảy sắc màu. | Mặt hồ lấp lánh dưới cầu vồng. | six bands |
| insect-obstacle.1-3, prop | puddle story | {Subject} gặp một đám mây xám. / Mây che kín lối bay. / {name} nhìn đám mây to trôi chậm. (cloud) | a puddle cannot block a flying insect |
| insect-try.1-3, R, action | bay ngang qua vũng nước … | {name} dang rộng đôi cánh. / {name} thử bay lên cao. / Phía trên vẫn còn một đám mây xám. / R: Gió trên cao vẫn lạnh. (rise, as in flyer) | same |
| insect-retry.1-3, prop | to the meadow | {Subject} thử bay qua mây. / Bông hoa hiện ra phía trước. / {name} bay đến gần bông hoa. (cross; cloud, flower) | resolves the cloud (Rev7 item C) |
| insect-success.2 | Cánh hoa rung nhẹ bên chú {subject} nhỏ. | Bông hoa vàng nở bên chú {subject} nhỏ. | the flower may not sway |
| crawler-try.1 | {name} bò qua cành khô. | {name} bò đi ngang qua cành khô. | motion check |
| crawler-try.2 | {name} bước từng chân thật chắc. | Từng chiếc chân bám đất thật chắc. | motion check |
| crawler-retry.1 | {Subject} bò tiếp tới bãi cỏ xanh. | {Subject} đi tiếp tới bãi cỏ xanh. | motion check |
| crawler-success.2 | Cánh hoa rung nhẹ bên chú {subject} nhỏ. | Bông hoa vàng nở bên chú {subject} nhỏ. | the flower may not sway |
| crawler-success.3 | {name} nghỉ lại dưới bóng hoa. | {name} ngắm bông hoa thật lâu. | no shadow is drawn |

Note on the suggested crawler verbs: "bò đi qua" and "bò đi tới" are still flagged, because `unlisted_motion` removes the longer listed phrase first ("đi qua", "đi tới") and is left with "bò". The sentences above avoid that without changing the verb table.

Changes made at the owner's approval of revision 2:

| Id | Before | After |
|---|---|---|
| rail-wish.3 | the third wish sentence of `rail` (background claim) | {name} đi tới phía trước. |
| crawler-try.2 | Từng chiếc chân bám đất thật chắc. | Những cái chân nhỏ bám đất thật chắc. |

## 5. Checks

`unlisted_motion` and `unsupported_motion` on every sentence and replacement of the five sections, with every listed subject word: 173 checked, 0 hits, with the writer of this branch and with the writer of the pushed branch.

Template parser of `story_writer/fallback.py` (markers, props, obstacle rule) and planned length, name "Na", tempo 1.0, all sentences kept, before any part replacement or lesson fact:

| Section | Longest sentence (words, limit 12) | Longest scene (words, limit 23) | Planned length (s) | Silence share (limit 0.35) |
|---|---|---|---|---|
| air | 8 | 21 | 30.6 | 0.31 |
| rail | 8 | 20 | 30.1 | 0.31 |
| water | 8 | 20 | 30.0 | 0.31 |
| insect | 9 | 22 | 31.7 | 0.30 |
| crawler | 8 | 21 | 31.5 | 0.31 |

Optional sentences carry the pacing: with required sentences only the silence share would be 0.68-0.74.

## 6. Not checked

No sentence has been rendered or spoken. The full writer checks and backend checks on assembled stories need the code of stage S4. At render: air-retry uses `go_to` toward the rainbow, a sky prop, so check how the plane moves; check that plane, train, boat, insect and crawler are drawn convincingly.
