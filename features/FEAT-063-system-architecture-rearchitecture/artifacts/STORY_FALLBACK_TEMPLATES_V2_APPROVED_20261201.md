# Fallback story templates – v2, approved by the owner 2026-12-01

Status: **approved by the owner 2026-12-01** (the six templates as written here). No receipt exists yet: only the owner approves a template; no AI agent creates a receipt (decision 7).
One template for each motion family. Each has 5 scenes, 2 sentences each, about 30 s of narration.

v2 applies the owner's review of 2026-12-01 (wording and length). v1 change: every scene now uses only actions the engine can show, no animal or carried object as a prop.

Slots allowed (fixed lists only):
- `{name}`: the character name, after the name check.
- `{call}` / `{Call}`: lower-case and sentence-start forms of one value from the family's list.

The adult's idea only selects the template. No words from it are inserted.

Actions come from `FAMILY_ACTIONS` in `story_writer/kinds.py`; the code is the source, this file must be
checked against it by a test. Travel = `enter`, `cross`, `go_to`, `stay`, `leave`.

**Missing part rule:** a sentence that names a part is used only when that part is in the drawing's visible
parts. Otherwise the "no part" sentence replaces it and `part` is `null`.

## walker4 (dog, cat, other four-legged animals)

`{call}` ∈ {chú, cô}. "bạn" is not allowed, because alone it reads as "you".

| Beat | Narration | Action | Prop | Part |
|---|---|---|---|---|
| wish | {Call} {name} sống trong một khu vườn nhỏ. Sáng nay, {call} muốn tìm một bông hoa thật đẹp. | enter | – | – |
| obstacle | Nhưng lối đi phía trước có một vũng nước to. {Call} {name} dừng lại và nhìn quanh. | stay | – | – |
| try | {Call} đi chậm dọc theo bờ vũng nước. Những bàn chân nhỏ bước thật cẩn thận. | cross | – | chân |
| success | Cuối cùng, {call} tìm thấy một lối đi khô ráo. {Call} {name} đi tới bên một bông hoa vàng. | go_to | flower | – |
| ending | {Call} {name} đứng bên bông hoa thật lâu. Hôm nay là một ngày thật vui. | stay | flower | – |

No part: try, sentence 2 = "{Call} bước từng bước thật cẩn thận."

## walker2 (person)

`{call}` ∈ {bé}. Never "con".

| Beat | Narration | Action | Prop | Part |
|---|---|---|---|---|
| wish | {Call} {name} đang dạo chơi trong vườn nhà. {Call} muốn đi ngắm khóm hoa vàng. | enter | – | – |
| obstacle | Nhưng lá rụng đầy trên lối đi. {Call} {name} dừng lại để tìm đường. | stay | – | – |
| try | {Call} bước sang lối bên cạnh. Đôi chân nhỏ đi đều trên bãi cỏ xanh. | cross | – | chân |
| success | Khóm hoa vàng hiện ra ở phía trước. {Call} {name} đi tới thật gần. | go_to | flower | – |
| ending | {Call} {name} giơ tay vẫy chào khóm hoa. Hôm nay là một ngày thật vui. | wave | flower | tay |

No part: try, sentence 2 = "{Call} đi đều trên bãi cỏ xanh." Ending (no arms): "{Call} {name} đứng ngắm khóm hoa
thật lâu." with action `stay`.

## flyer (bird, butterfly, bee; not crawling insects)

`{call}` ∈ {chú, cô}.

| Beat | Narration | Action | Prop | Part |
|---|---|---|---|---|
| wish | {Call} {name} sống trên một cành cây cao. {Call} muốn bay tới ngọn đồi xa để ngắm cầu vồng. | land_on | tree branch | – |
| obstacle | Nhưng bầu trời có nhiều mây xám. {Call} {name} chưa nhìn thấy đường bay. | stay | tree branch | – |
| try | {Call} dang rộng đôi cánh. {Call} bay lên cao và nhìn kỹ từng đám mây. | rise | – | cánh |
| success | Mây tan dần, nắng ấm chiếu xuống. {Call} {name} bay ngang qua cầu vồng rực rỡ. | cross | – | – |
| ending | {Call} {name} bay xuống thật nhẹ. Rồi {call} đậu lên cành cây quen thuộc. | land_on | tree branch | – |

No part: try, sentence 1 = "{Call} sẵn sàng bay lên."

## swimmer (fish)

`{call}` ∈ {chú, cô}.

| Beat | Narration | Action | Prop | Part |
|---|---|---|---|---|
| wish | {Call} {name} sống dưới một cái hồ trong xanh. {Call} muốn tìm viên sỏi trắng mà các bạn cá hay kể. | enter | – | – |
| obstacle | Nhưng đáy hồ có nhiều rong rêu. Những viên sỏi đều nằm khuất bên dưới. | stay | – | – |
| try | {Call} {name} bơi chậm qua đám rong. {Call} lặn xuống và nhìn thật kỹ. | descend | – | – |
| success | Kìa, một viên sỏi trắng tròn trịa hiện ra. {Call} {name} vui mừng bơi tới bên viên sỏi. | go_to | white pebble | – |
| ending | {Call} {name} ngắm viên sỏi rồi bơi về nhà. Mặt hồ lấp lánh dưới nắng chiều. | leave | white pebble | – |

## vehicle (road vehicles only: car, bus, truck)

`{call}` ∈ {chiếc}. No feelings. `{call}` is never used alone. Train, boat and plane need their own templates.

| Beat | Narration | Action | Prop | Part |
|---|---|---|---|---|
| wish | Sáng sớm, {call} xe {name} lên đường tới chợ. Chợ ở phía bên kia ngọn đồi. | enter | – | – |
| obstacle | Giữa đường, một cành cây khô chắn ngang lối đi. {Call} xe {name} dừng lại. | stay | dry branch | – |
| try | {Call} xe {name} chậm rãi đi vòng qua cành cây. Bánh xe lăn đều trên con đường quanh co. | cross | dry branch | bánh xe |
| success | {Call} xe {name} chạy qua ngọn đồi. Chợ hiện ra với nhiều sạp hàng đầy màu sắc. | cross | – | – |
| ending | {Call} xe {name} đã tới chợ thật an toàn. Rồi xe đỗ lại dưới bóng cây mát. | stay | – | – |

No part: try, sentence 2 = "Con đường phía trước quanh co và rộng rãi."

## static (flower, tree; house and other objects)

`{call}` ∈ {cây, bông hoa, ngôi nhà}. No travel, no feelings. The weather carries the story.
Plants may use `bob`; a house or other object uses `stay` in every scene.

| Beat | Narration | Action (plant / object) | Prop | Part |
|---|---|---|---|---|
| wish | {Call} {name} ở giữa một khu vườn nhỏ. Sáng nay, bầu trời còn phủ đầy mây. | stay / stay | – | – |
| obstacle | Rồi mưa bắt đầu rơi lộp độp. Khu vườn trở nên ướt và lạnh. | bob / stay | – | – |
| try | {Call} {name} vẫn đứng vững trong mưa. Những giọt nước lấp lánh khắp nơi. | bob / stay | – | – |
| success | Mưa tạnh, mặt trời ló ra sau đám mây. Một cầu vồng hiện lên phía trên {call} {name}. | stay / stay | – | – |
| ending | Nắng chiều chiếu lên {call} {name} thật ấm áp. Khu vườn lại xanh tươi và yên bình. | stay / stay | – | – |

## Not covered

Crawling insects (they use `walker4` actions but have other bodies), trains, boats and planes. Until they have
a template, a safety-service failure for them fails the run.

## Length check

A template fails when any sentence has more than 12 syllables after the real name is substituted.

## Approval record

Recorded on the owner's instruction of 2026-12-01. Text hash: first 16 characters of the SHA-256 of the template's section (from its heading to the next heading, LF line ends, trimmed).

| Template | Version | Approved by | Date | Text hash |
|---|---|---|---|---|
| walker4 | v2 | Owner | 2026-12-01 | `2b431912bf3232aa` |
| walker2 | v2 | Owner | 2026-12-01 | `5c185e1a2de365cd` |
| flyer | v2 | Owner | 2026-12-01 | `3957dcddffdc5e76` |
| swimmer | v2 | Owner | 2026-12-01 | `483511a296f70f41` |
| vehicle | v2 | Owner | 2026-12-01 | `0827dfb5783fd623` |
| static | v2 | Owner | 2026-12-01 | `15de0bf16f88ae63` |

Each filled template (and each "no part" variant) must still pass all checks, including the safety call,
before its receipt is made.
