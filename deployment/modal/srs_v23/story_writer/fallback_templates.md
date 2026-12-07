Sentence markers: [keep]...[/keep] and [resolve]...[/resolve] are mandatory; [part]...[/part] identifies the part sentence. [alt]short~long[/alt] marks alternative whole sentences. Unmarked sentences are optional. The No-part replacement column supplies the replacement for the marked sentence; walker2 success uses stay when its part is absent.

Prop rule: every prop named in a narration is declared in that beat's Prop column. Exception: the wish beat
may name the goal prop (the thing the story sets out to find) without declaring it, so that the layers engine
does not draw it before the story reaches it. Every later beat declares every prop that is present.

## walker4 (dog, cat, other four-legged animals)

`{call}` = chú (cô for a female character). "bạn" is not allowed, because alone it reads as "you".

| Beat | Narration | Action | Prop | Obstacle | Part | No-part replacement |
|---|---|---|---|---|---|---|
| wish | [keep]{intro} muốn tìm một bông hoa.[/keep] [alt]Nắng sớm trải khắp khu vườn nhỏ.~Nắng sớm dịu dàng trải khắp khu vườn nhỏ.[/alt] | enter | – | – | – | – |
| obstacle | [keep]{name}, {call} {subject} nhỏ, dừng trước vũng nước.[/keep] Lối đi của {name} ngập nước. Bờ cỏ bên kia vẫn khô ráo. | stay | puddle | puddle | – | – |
| try | [part]{name} đặt chân thật nhẹ.[/part] [resolve]{name} bước qua vũng nước.[/resolve] Lối này dẫn tới bãi cỏ. | cross | puddle | – | chân | [alt]{name} đi bộ thật cẩn thận.~{name} đi bộ chậm rãi và thật cẩn thận.[/alt] |
| retry | [keep]{name} đi tới bãi cỏ xanh mát.[/keep] Hoa vàng nở trên bãi cỏ rộng. Bông hoa đợi {name} ở phía trước. | go_to | flower | – | – | – |
| success | {name} đã đến bên bông hoa. [keep]Cánh hoa rung nhẹ bên {call} {subject} nhỏ.[/keep] [alt]{name} vẫy đuôi mừng rỡ.~{name} vẫy đuôi mừng rỡ không ngớt.[/alt] | wag | flower | – | – | – |
## walker2 (person)

`{call}` = bé. Never "con".

| Beat | Narration | Action | Prop | Obstacle | Part | No-part replacement |
|---|---|---|---|---|---|---|
| wish | [keep]{intro} muốn ngắm một bông hoa.[/keep] Nắng sớm trải khắp vườn. {name} vui vẻ nhìn quanh khu vườn. | enter | – | – | – | – |
| obstacle | [keep]{Subject} dừng trước đám lá rụng.[/keep] [keep]Lá phủ kín lối quen.[/keep] {name} nhìn đám lá rụng đầy lối đi. | stay | fallen_leaves | fallen_leaves | – | – |
| try | [resolve]{name} bước qua đám lá rụng.[/resolve] [part]{name} đặt chân thật nhẹ.[/part] Đám lá rụng không cản được {name}. | cross | fallen_leaves | – | chân | Cỏ xanh mềm dưới lối đi. |
| retry | [keep]{Subject} thử đi tiếp theo lối thoáng.[/keep] Bông hoa hiện ra. {name} đi về phía bông hoa. | go_to | flower | – | – | – |
| success | [keep]{name} đã đến bên bông hoa.[/keep] [part]{name} giơ tay vẫy chào.[/part] Bông hoa khẽ đung đưa bên cạnh. | wave | flower | – | tay | {name} đứng yên ngắm hoa. |
## flyer (bird)

`{call}` = chú.

| Beat | Narration | Action | Prop | Obstacle | Part | No-part replacement |
|---|---|---|---|---|---|---|
| wish | [keep]{intro} muốn ngắm cầu vồng.[/keep] Gió nhẹ lay cành cây. {name} mong cầu vồng sẽ hiện ra. | land_on | perch_branch | – | – | – |
| obstacle | [keep]{Subject} đậu lại trên cành.[/keep] [keep]Mây xám che kín trời.[/keep] {name} nhìn đám mây to trôi chậm. | stay | perch_branch, cloud | cloud | – | – |
| try | [part]{name} dang rộng đôi cánh.[/part] [keep]{name} thử bay lên cao.[/keep] Phía trên vẫn còn một đám mây xám to. | rise | cloud | – | cánh | Gió trên cao vẫn lạnh. |
| retry | [resolve]{Subject} thử bay qua mây.[/resolve] Nắng chiếu qua một khe mây. {name} bay ngang qua bầu trời rộng. | cross | cloud | – | – | – |
| success | [keep]{name} đã thấy cầu vồng rực rỡ.[/keep] Rồi {name} đáp xuống cành cây. Cầu vồng cong thật đẹp. | land_on | perch_branch, rainbow | – | – | – |
## swimmer (fish)

`{call}` = chú.

| Beat | Narration | Action | Prop | Obstacle | Part | No-part replacement |
|---|---|---|---|---|---|---|
| wish | [keep]{intro} muốn tìm viên sỏi trắng.[/keep] Nắng soi xuống đáy hồ. Nước hồ trong xanh quanh {name}. | enter | – | – | – | – |
| obstacle | [keep]{Subject} dừng trước đám rong.[/keep] Rong che khuất đáy hồ phía trước. Ngọn rong xanh mọc cao sát nhau. | stay | seaweed | seaweed | – | – |
| try | [keep]{name} thử lặn xuống thấp.[/keep] Đám rong vẫn che tầm nhìn. {name} nhìn đám rong xanh bên cạnh. | descend | seaweed | – | – | – |
| retry | [resolve]{Subject} thử bơi qua mép rong.[/resolve] Viên sỏi trắng hiện ra sau đám rong. {name} bơi chậm lại gần viên sỏi. | go_to | white_pebble, seaweed | – | – | – |
| success | [keep]{name} đã tìm được viên sỏi trắng.[/keep] Mặt hồ lấp lánh khi {name} bơi về. Viên sỏi thật tròn. | leave | white_pebble | – | – | – |
## vehicle (road vehicles only: car, bus, truck)

`{call}` = chiếc. No feelings. `{call}` is never used alone. Approved train, boat and plane sections follow; routing is not yet implemented.

| Beat | Narration | Action | Prop | Obstacle | Part | No-part replacement |
|---|---|---|---|---|---|---|
| wish | [keep]{intro} lên đường tới chợ.[/keep] Chợ ở bên kia đồi. Con đường phía trước dài và rộng. | enter | – | – | – | – |
| obstacle | [keep]{Subject} dừng trước cành cây khô.[/keep] Cành khô chắn giữa lối đi. Cành khô vừa to vừa nặng. | stay | dry_branch | dry_branch | – | – |
| try | [resolve]{name} thử lăn bánh qua cành khô.[/resolve] [part]Bánh xe lăn chậm từng vòng.[/part] Cành khô không cản được {name}. | cross | dry_branch | – | bánh xe | Lối đi vẫn còn hẹp. |
| retry | [keep]{Subject} thử đi tiếp qua đồi.[/keep] Những sạp hàng dần hiện ra. Sạp hàng có mái che sọc đỏ trắng. | cross | market_stall | – | – | – |
| success | [keep]{name} đã tới chợ an toàn.[/keep] Rồi {name} đỗ dưới bóng mát. Trên sạp có nhiều trái cây. | stay | market_stall | – | – | – |
## static (flower, tree; house and other objects)

`{call}` ∈ {cây, bông hoa, ngôi nhà} (flower, tree, house). No travel, no feelings. The weather carries the story.
Plants may use `bob`; a house or other object uses `stay` in every scene.

| Beat | Narration | Action | Prop | Obstacle | Part | No-part replacement |
|---|---|---|---|---|---|---|
| wish | [keep]{intro} đứng giữa khu vườn nhỏ.[/keep] Mây xám trôi ngang trời. Khu vườn hôm nay thật rộng và thoáng. | stay / stay | cloud | – | – | – |
| obstacle | [keep]Mưa rơi quanh {subject}.[/keep] [keep]Cả khu vườn lạnh và ướt.[/keep] {name} chờ trời tạnh mưa. | bob / stay | raindrops | raindrops | – | – |
| try | [keep]{name} đứng vững dưới mưa.[/keep] Những giọt nước vẫn rơi. {name} vẫn ở yên giữa khu vườn. | bob / stay | raindrops | – | – | – |
| retry | [resolve]Gió đẩy mây ra xa khỏi {subject}.[/resolve] Một vệt sáng dần hé ra. Đám mây xám trôi dần về một bên trời. | stay / stay | cloud | – | – | – |
| success | [keep]Nắng ấm chiếu lên {name}.[/keep] Cầu vồng sáng lên trên vườn. Cầu vồng cong cong trên bầu trời. | stay / stay | rainbow | – | – | – |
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
| try | [resolve]{name} thử đi qua đám rong.[/resolve] {name} đi tiếp thật chậm. Đám rong ở lại phía sau. | cross | seaweed | – | – | – |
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

## Fixed values of {intro}, {subject}, {Subject} (all kinds)

These are the only values the code renders; `approved_values` in `fallback.py` refuses anything else
(a call word outside the list below, or an intro that is not built from the drawn subject, the call word
and the name).

| Field | Value |
|---|---|
| `{name}` | the character name from the adult idea, unchanged |
| `{subject}` | one of the approved words below, lower case; the drawn label is written in that word ("ô tô" and "xe buýt" as "xe", "bông hoa" as "hoa"); a label with no approved word has no template |
| `{Subject}` | the same word with the first letter in capitals ("Chó", "Bé", "Xe", "Hoa"); for a person always "Bé", never "Người" |
| `{intro}` | the first mention, one of: "{Subject-form} {name}" where the subject form is the label itself, the call word alone (when the call word already names the subject), or "{call} {core word of the label}"; for example "Chú chó Na", "Bé gái Na", "Chiếc ô tô Bo", "Bông hoa Na" |
| `{subject}` / `{Subject}` by kind | walker4: chó, mèo / Chó, Mèo; walker2 (person): bé / Bé; flyer (bird): chim / Chim; swimmer (fish): cá / Cá; vehicle: xe / Xe; static: hoa, cây, nhà / Hoa, Cây, Nhà. `approved_values` in `fallback.py` refuses any other value |
| `{call}` by kind | walker4: chú, or cô for a female character (the code has no source for gender, so it renders chú); walker2: bé; flyer: chú; swimmer: chú; vehicle: chiếc (road vehicles only); static: cây, bông hoa or ngôi nhà |

`{subject}` appears only inside a sentence led by the name or a call word ("{name}, {call} {subject} nhỏ, …"), never as the bare sentence subject after the first mention.
