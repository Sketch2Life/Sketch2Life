# Proposal: longer fallback templates for walker2, flyer, swimmer, vehicle and static (2026-12-03, approved)

Status: **approved by the owner 2026-12-03** with the three alternative sentences, and applied to the template file
(not committed by the story writer session; no redeploy). Record: `OWNER_DECISIONS_FAMILY_TEMPLATES_20261203.md`.
The walker4 template is not touched.

## Summary

- 25 new optional sentences, one per scene. No `[alt]short~long[/alt]` pair (pairs are applied to walker4 only).
- Rate 1.0: raw silence 33.7-40.3 % (before 42.2-62.7 %). **Not within 35 %** in many cases.
- Rate 0.91: every case at or below 35 % raw (max 34.4 %, walker2). 23 cases are above the 32.3 % real-voice margin
  (walker2 16, flyer 3, vehicle 2, static 2).
- Rate 0.91, calibrated gaps: no case fails the walker4 yardstick (longest 990 ms). With +208 ms on every gap, 18 to
  40 cases per family still have more than three gaps over 900 ms.

## Final table (25 approved sentences)

Word counts are in brackets (cap 23 per scene, 12 per sentence). Full lines are the actual output for a 60-month
child, part visible, no facts. The new sentence is optional: it is removed when a fact line needs the third sentence
slot, when the 23-word cap would be passed, or when the planned total would pass 34.9 s. Where it is missing from a
full line, pacing removed it.

| Family, scene | New optional sentence | Words | Full narration, name "Na" (words) | Full narration, name "Bông Bông" (words) | What the scene draws | Source |
|---|---|---:|---|---|---|---|
| walker2 1 wish | `{name} vui vẻ nhìn quanh khu vườn.` | 7 | Bé gái Na muốn ngắm khóm hoa. Hoa nở ở cuối vườn. Na vui vẻ nhìn quanh khu vườn. (19) | Bé gái Bông Bông muốn ngắm khóm hoa. Hoa nở ở cuối vườn. Bông Bông vui vẻ nhìn quanh khu vườn. (21) | Walks into the painted garden (`enter`, staging as before). | alternative, approved |
| walker2 2 obstacle | `{name} nhìn đám lá rụng đầy lối đi.` | 8 | Bé dừng trước đám lá rụng. Lá phủ kín lối quen. Na nhìn đám lá rụng đầy lối đi. (19) | Bé dừng trước đám lá rụng. Lá phủ kín lối quen. Bông Bông nhìn đám lá rụng đầy lối đi. (20) | Stands still; the fallen leaves lie just ahead. | owner |
| walker2 3 try | `Đám lá rụng không cản được {name}.` | 7 | Na bước qua đám lá rụng. Na đặt chân thật nhẹ. Đám lá rụng không cản được Na. (18) | Bông Bông bước qua đám lá rụng. Bông Bông đặt chân thật nhẹ. Đám lá rụng không cản được Bông Bông. (21) | Walks across the leaf pile. | alternative, approved |
| walker2 4 retry | `{name} đi về phía khóm hoa.` | 6 | Bé thử đi tiếp theo lối thoáng. Khóm hoa hiện ra. Na đi về phía khóm hoa. (17) | Bé thử đi tiếp theo lối thoáng. Khóm hoa hiện ra. Bông Bông đi về phía khóm hoa. (18) | Walks to the flower. | owner |
| walker2 5 success | `Khóm hoa khẽ đung đưa bên cạnh.` | 7 | Na đã đến bên khóm hoa. Na giơ tay vẫy chào. Khóm hoa khẽ đung đưa bên cạnh. (18) | Bông Bông đã đến bên khóm hoa. Bông Bông giơ tay vẫy chào. Khóm hoa khẽ đung đưa bên cạnh. (20) | Waves (or stands) beside the flower, which sways. | kept; sway verified, see F3 |
| flyer 1 wish | `{name} mong cầu vồng sẽ hiện ra.` | 7 | Chú chim Na muốn ngắm cầu vồng. Gió nhẹ lay cành cây. Na mong cầu vồng sẽ hiện ra. (19) | Chú chim Bông Bông muốn ngắm cầu vồng. Gió nhẹ lay cành cây. Bông Bông mong cầu vồng sẽ hiện ra. (21) | Flies in and lands on the branch; the rainbow is not drawn yet (a wish). | owner |
| flyer 2 obstacle | `{name} nhìn đám mây to trôi chậm.` | 7 | Chim đậu lại trên cành. Mây xám che kín trời. Na nhìn đám mây to trôi chậm. (17) | Chim đậu lại trên cành. Mây xám che kín trời. Bông Bông nhìn đám mây to trôi chậm. (18) | Perches still; one pale grey cloud drifts sideways. | kept from revision 1 |
| flyer 3 try | `Phía trên vẫn còn một đám mây xám to.` | 9 | Na dang rộng đôi cánh. Na thử bay lên cao. Phía trên vẫn còn một đám mây xám to. (19) | Bông Bông dang rộng đôi cánh. Bông Bông thử bay lên cao. Phía trên vẫn còn một đám mây xám to. (21) | Flies upward; the cloud is in the sky. | kept from revision 1 |
| flyer 4 retry | `{name} bay ngang qua bầu trời rộng.` | 7 | Chim thử bay qua mây. Nắng chiếu qua một khe mây. Na bay ngang qua bầu trời rộng. (18) | Chim thử bay qua mây. Nắng chiếu qua một khe mây. Bông Bông bay ngang qua bầu trời rộng. (19) | Flies across the painted sky. | kept from revision 1; **background-only claim**, see F4 |
| flyer 5 success | `Cầu vồng cong thật đẹp.` | 5 | Na đã thấy cầu vồng rực rỡ. Rồi Na đáp xuống cành cây. Cầu vồng cong thật đẹp. (18) | Bông Bông đã thấy cầu vồng rực rỡ. Rồi Bông Bông đáp xuống cành cây. Cầu vồng cong thật đẹp. (20) | Lands on the branch; the arched rainbow is in the sky. | kept from revision 1 |
| swimmer 1 wish | `Nước hồ trong xanh quanh {name}.` | 6 | Chú cá Na muốn tìm viên sỏi trắng. Nắng soi xuống đáy hồ. Nước hồ trong xanh quanh Na. (19) | Chú cá Bông Bông muốn tìm viên sỏi trắng. Nắng soi xuống đáy hồ. Nước hồ trong xanh quanh Bông Bông. (21) | Swims into the painted lake. "Clear blue water" rests on the painting only. | kept from revision 1; **background-only claim**, see F4 |
| swimmer 2 obstacle | `Ngọn rong xanh mọc cao sát nhau.` | 7 | Cá dừng trước đám rong. Rong che khuất đáy hồ phía trước. Ngọn rong xanh mọc cao sát nhau. (19) | Cá dừng trước đám rong. Rong che khuất đáy hồ phía trước. Ngọn rong xanh mọc cao sát nhau. (19) | Holds its place; tall green weed strands stand beside it. | kept from revision 1 |
| swimmer 3 try | `{name} nhìn đám rong xanh bên cạnh.` | 7 | Na thử lặn xuống thấp. Đám rong vẫn che tầm nhìn. Na nhìn đám rong xanh bên cạnh. (18) | Bông Bông thử lặn xuống thấp. Đám rong vẫn che tầm nhìn. Bông Bông nhìn đám rong xanh bên cạnh. (20) | Swims downward beside the weed. | kept from revision 1 |
| swimmer 4 retry | `{name} bơi chậm lại gần viên sỏi.` | 7 | Cá thử bơi qua mép rong. Viên sỏi trắng hiện ra sau đám rong. Na bơi chậm lại gần viên sỏi. (21) | Cá thử bơi qua mép rong. Viên sỏi trắng hiện ra sau đám rong. Bông Bông bơi chậm lại gần viên sỏi. (22) | Swims past the weed towards the white pebble. | kept from revision 1 |
| swimmer 5 success | `Viên sỏi thật tròn.` | 4 | Na đã tìm được viên sỏi trắng. Mặt hồ lấp lánh khi Na bơi về. Viên sỏi thật tròn. (19) | Bông Bông đã tìm được viên sỏi trắng. Mặt hồ lấp lánh khi Bông Bông bơi về. (17) | Swims away; the round white pebble stays. | kept from revision 1 |
| vehicle 1 wish | `Con đường phía trước dài và rộng.` | 7 | Chiếc ô tô Na lên đường tới chợ. Chợ ở bên kia đồi. Con đường phía trước dài và rộng. (20) | Chiếc ô tô Bông Bông lên đường tới chợ. Chợ ở bên kia đồi. Con đường phía trước dài và rộng. (21) | Rolls in on the painted village road. "Long and wide" rests on the painting only. | kept from revision 1; **background-only claim**, see F4 |
| vehicle 2 obstacle | `Cành khô vừa to vừa nặng.` | 6 | Xe dừng trước cành cây khô. Cành khô chắn giữa lối đi. Cành khô vừa to vừa nặng. (18) | Xe dừng trước cành cây khô. Cành khô chắn giữa lối đi. Cành khô vừa to vừa nặng. (18) | Stands; the dry branch lies just ahead. Its size is drawn, its weight is not visible. | owner |
| vehicle 3 try | `Cành khô không cản được {name}.` | 6 | Na thử lăn bánh qua cành khô. Bánh xe lăn chậm từng vòng. Cành khô không cản được Na. (19) | Bông Bông thử lăn bánh qua cành khô. Bánh xe lăn chậm từng vòng. Cành khô không cản được Bông Bông. (21) | Rolls across the branch. | alternative, approved |
| vehicle 4 retry | `Sạp hàng có mái che sọc đỏ trắng.` | 8 | Xe thử đi tiếp qua đồi. Những sạp hàng dần hiện ra. Sạp hàng có mái che sọc đỏ trắng. (20) | Xe thử đi tiếp qua đồi. Những sạp hàng dần hiện ra. Sạp hàng có mái che sọc đỏ trắng. (20) | Drives past the stall with its red and white striped roof. | kept from revision 1 |
| vehicle 5 success | `Trên sạp có nhiều trái cây.` | 6 | Na đã tới chợ an toàn. Rồi Na đỗ dưới bóng mát. Trên sạp có nhiều trái cây. (18) | Bông Bông đã tới chợ an toàn. Rồi Bông Bông đỗ dưới bóng mát. Trên sạp có nhiều trái cây. (20) | Parks beside the stall; the stall has fruit. | kept from revision 1 |
| static 1 wish | `Khu vườn hôm nay thật rộng và thoáng.` | 8 | Cây Na đứng giữa khu vườn nhỏ. Mây xám trôi ngang trời. Khu vườn hôm nay thật rộng và thoáng. (20) | Cây Bông Bông đứng giữa khu vườn nhỏ. Mây xám trôi ngang trời. Khu vườn hôm nay thật rộng và thoáng. (21) | Stands still in the painted garden. "Wide and open" rests on the painting only. | kept from revision 1; **background-only claim**, see F4 |
| static 2 obstacle | `{name} chờ trời tạnh mưa.` | 5 | Mưa rơi quanh cây. Cả khu vườn lạnh và ướt. Na chờ trời tạnh mưa. (15) | Mưa rơi quanh cây. Cả khu vườn lạnh và ướt. Bông Bông chờ trời tạnh mưa. (16) | Blue raindrops are pictured high up (still). A plant tilts gently, a house stays still. | owner |
| static 3 try | `{name} vẫn ở yên giữa khu vườn.` | 7 | Na đứng vững dưới mưa. Những giọt nước vẫn rơi. Na vẫn ở yên giữa khu vườn. (17) | Bông Bông đứng vững dưới mưa. Những giọt nước vẫn rơi. Bông Bông vẫn ở yên giữa khu vườn. (19) | Stays in its place under the raindrops. | kept from revision 1 |
| static 4 retry | `Đám mây xám trôi dần về một bên trời.` | 9 | Gió đẩy mây ra xa cây. Một vệt sáng dần hé ra. Đám mây xám trôi dần về một bên trời. (21) | Gió đẩy mây ra xa cây. Một vệt sáng dần hé ra. Đám mây xám trôi dần về một bên trời. (21) | The cloud drifts to one side. | kept from revision 1 |
| static 5 success | `Cầu vồng cong cong trên bầu trời.` | 7 | Nắng ấm chiếu lên Na. Cầu vồng sáng lên trên vườn. Cầu vồng cong cong trên bầu trời. (18) | Nắng ấm chiếu lên Bông Bông. Cầu vồng sáng lên trên vườn. Cầu vồng cong cong trên bầu trời. (19) | The rainbow arches in the sky. | owner |

## Findings of revision 2 (F1 and F2 settled by the alternatives)

| Id | Finding | Alternative |
|---|---|---|
| F1 | walker2 1: "bước vào" is a travel verb. In an `enter` scene the engine then stages a walk across the picture, timed to the spoken sentence (`engine.py`, `travel_spans` replaces the standing action by `cross`). It differs from today in the 30 of 36 cases that keep the sentence. It is not a check failure. | `{name} vui vẻ nhìn quanh khu vườn.` Checks pass; staging as today. |
| F2 | walker2 3 and vehicle 3 say the obstacle is left behind. Measured on the renderer with a test drawing about as wide as the obstacle (382 px of 1280): when the sentence starts, the middle of the subject is only 47-122 px (walker2) or 82-160 px (vehicle) past the middle of the obstacle, and it stays there until the scene ends. The two still overlap by more than half. "nằm" is in the `NOT_SHOWN` list; the checks do not refuse it here because it is said of the object, not of the character. | `Đám lá rụng không cản được {name}.` and `Cành khô không cản được {name}.` Checks pass, same keep counts, staging unchanged. They claim no final position. |
| F3 | walker2 5 is kept: the flower sways in the current working tree. `layers/renderer.py` (line 1605) turns the `flower` prop by up to 4 degrees whenever the stage action is `stay`, `wag` or `wave`, whatever the family; walker2 success is `wave`, or `stay` without a visible part. The existing test (`test_layer_prop_codes.py::test_success_flower_sways`) covers `wag` with the dog only; `backend/tests/unit/test_walker2_flower_sway.py` now covers walker2 `wave` and `stay`. | The fallback sentence `{name} đứng ngắm khóm hoa thật lâu.` is not needed (and was not measured). |
| F4 | Background-only claims that the engine does not guarantee: static 1 ("rộng và thoáng"), swimmer 1 ("trong xanh"), vehicle 1 ("dài và rộng"), kept as instructed; flyer 4 ("bầu trời rộng") is of the same kind. | Not changed. |

The check of F2 is approximate: one test drawing, facing right, no continuity from the preceding scene.

Other notes:

- In two walker2 cases (fact "tay nhỏ" in scene 5) and two vehicle cases (fact "bánh xe tròn" in scene 3) the fact
  wording is not spoken; the templates behaved the same way before this proposal.
- In 2 swimmer cases (fact "vây dài" in scene 5, "Bông Bông") pacing drops "Mặt hồ lấp lánh..." and scene 5 is staged
  as `water` instead of `pond`.
- Wind, a gap in the clouds, light on the water, a hill behind the market and a patch of shade are said by existing
  sentences and not drawn. Falling rain: see `ENGINE_BACKLOG_STATIC_RAIN_20261203.md`.

## Gate status of these five families

**No gate** for walker2, flyer, swimmer, vehicle and static until (1) rate 0.91 exists in code and (2) one real-voice
render per family has been measured. The Modal spend needs the owner's approval first. The silence and gap limits
used below are the walker4 ones, as a yardstick only.

### Credit estimate for those renders (not approved, nothing was run)

- Scope: narration only, one story per family, synthesized once; 1.0 and 0.91 are composed locally from the same clips
  (rate plan, option A). Function: `synthesize-narration-clause` / `-set` in `language_audio_app.py`: 4 CPU cores,
  12 GiB, no GPU, 300 s idle window.
- Assumed rates (from memory, **not checked** against the current Modal price list): about USD 0.000013 per core-second
  and USD 0.0000022 per GiB-second, so about USD 0.29 per container hour for this function.
- Assumed time: five stories in one warm container, about 12 minutes including start and idle: about USD 0.06. Five
  separate cold runs, about 40 minutes: about USD 0.19.
- Suggested approval ceiling: **USD 0.50**, which leaves room for region or price multipliers and one repeat.
  Synthesis speed on this function was not measured here. A full video render with picture generation is not included.

## Measurements

Method: the backend video pipeline with the synthetic voice (21.6 s per 340 letters and digits). "final" is the
template file with the approved sentences (`tmp/day43/s1-writer/measure_final.py`, no patching); "today" is the
template before them. Cases: every fact form of the family, names "Na" and "Bông Bông", no fact or one fact in scene 1
to 5; static also as "bông hoa" and "ngôi nhà". Rate 0.91 does not exist in code: the script scales the synthetic
voice and both rates of the worker estimate; the caption reading rate is unchanged.

The worker's own planned silence share (estimate, rate 1.0) of these cases is now walker2 30.0-35.3 % (5 cases over
35 %), flyer 29.7-34.6 %, swimmer 29.5-30.4 %, vehicle 30.1-33.8 %, static 29.7-34.0 %. It is lower than the raw
figures below, which add 0.1 s per voiced clause.

### Silence and synthetic raw gaps

Raw = estimate definition plus 0.1 s per voiced clause (gaps +100 ms, both ends +50 ms). "> 3 gaps" counts cases with
more than three gaps over 900 ms.

| Family | Rate and templates | Planned total s | Raw silence % | Over 35 | Over 32.3 | Longest raw gap ms | > 3 gaps | Max count |
|---|---|---|---|---:|---:|---:|---:|---:|
| walker2 | 1.0 today | 30.00 | 50.9-62.7 | 36 | 36 | 1893 | 36 | 11 |
| walker2 | 1.0 final | 30.00-33.38 | 34.6-40.3 | 21 | 36 | 1146 | 16 | 5 |
| walker2 | 0.91 today | 30.00 | 46.0-59.0 | 36 | 36 | 1786 | 36 | 11 |
| walker2 | 0.91 final | 30.00-33.38 | 28.2-34.4 | 0 | 16 | 951 | 0 | 2 |
| flyer | 1.0 today | 30.00 | 47.9-61.5 | 48 | 48 | 1855 | 48 | 11 |
| flyer | 1.0 final | 30.00-34.08 | 34.1-39.6 | 24 | 48 | 1158 | 39 | 5 |
| flyer | 0.91 today | 30.00 | 42.8-57.6 | 48 | 48 | 1743 | 48 | 11 |
| flyer | 0.91 final | 30.00-34.08 | 27.6-33.7 | 0 | 3 | 952 | 0 | 2 |
| swimmer | 1.0 today | 30.00 | 42.2-54.5 | 48 | 48 | 1650 | 48 | 11 |
| swimmer | 1.0 final | 30.67-34.67 | 33.7-35.1 | 15 | 48 | 1141 | 25 | 6 |
| swimmer | 0.91 today | 30.00 | 36.5-50.0 | 48 | 48 | 1508 | 48 | 11 |
| swimmer | 0.91 final | 30.67-34.67 | 27.2-28.7 | 0 | 0 | 950 | 0 | 1 |
| vehicle | 1.0 today | 30.00 | 46.4-60.6 | 36 | 36 | 1832 | 36 | 11 |
| vehicle | 1.0 final | 30.00-34.17 | 34.5-38.8 | 31 | 36 | 1221 | 15 | 5 |
| vehicle | 0.91 today | 30.00 | 41.1-56.7 | 36 | 36 | 1704 | 36 | 11 |
| vehicle | 0.91 final | 30.00-34.17 | 28.1-32.7 | 0 | 2 | 995 | 0 | 1 |
| static | 1.0 today | 30.00 | 51.1-61.7 | 60 | 60 | 1857 | 60 | 11 |
| static | 1.0 final | 30.00-32.96 | 34.4-39.0 | 30 | 60 | 1136 | 11 | 4 |
| static | 0.91 today | 30.00 | 46.2-57.9 | 60 | 60 | 1743 | 60 | 11 |
| static | 0.91 final | 30.00-32.96 | 27.9-33.0 | 0 | 2 | 945 | 0 | 2 |

### Gaps with the calibrated predictor

Predicted real gap = synthetic raw gap plus the measured offset: mean -5 ms (`OWNER_DECISIONS_PACING_RAW_20261203.md`).
The +208 ms columns (95th percentile) are for information. Yardstick: longest gap at most 1200 ms and at most three
gaps over 900 ms. The calibration comes from five renders, none with these sentences. Real raw silence minus the
definition-matched synthetic value was between -2.2 and +2.7 points on those renders.

| Family | Rate and templates | Cases | Calibrated: longest ms | > 3 gaps | Max count | Gate fails | +208 ms: longest ms | Longest > 1200 | > 3 gaps | Max count | Gate fails |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| walker2 | 1.0 today | 36 | 1888 | 36 | 11 | 36 | 2101 | 36 | 36 | 11 | 36 |
| walker2 | 1.0 final | 36 | 1141 | 3 | 4 | 3 | 1354 | 35 | 36 | 15 | 36 |
| walker2 | 0.91 today | 36 | 1781 | 36 | 11 | 36 | 1994 | 36 | 36 | 11 | 36 |
| walker2 | 0.91 final | 36 | 946 | 0 | 2 | 0 | 1159 | 0 | 21 | 5 | 21 |
| flyer | 1.0 today | 48 | 1850 | 48 | 11 | 48 | 2063 | 48 | 48 | 11 | 48 |
| flyer | 1.0 final | 48 | 1153 | 39 | 5 | 39 | 1366 | 46 | 48 | 15 | 48 |
| flyer | 0.91 today | 48 | 1738 | 48 | 11 | 48 | 1951 | 48 | 48 | 11 | 48 |
| flyer | 0.91 final | 48 | 947 | 0 | 2 | 0 | 1160 | 0 | 40 | 5 | 40 |
| swimmer | 1.0 today | 48 | 1645 | 48 | 11 | 48 | 1858 | 48 | 48 | 11 | 48 |
| swimmer | 1.0 final | 48 | 1136 | 24 | 6 | 24 | 1349 | 29 | 48 | 10 | 48 |
| swimmer | 0.91 today | 48 | 1503 | 48 | 11 | 48 | 1716 | 48 | 48 | 11 | 48 |
| swimmer | 0.91 final | 48 | 945 | 0 | 1 | 0 | 1158 | 0 | 40 | 6 | 40 |
| vehicle | 1.0 today | 36 | 1827 | 36 | 11 | 36 | 2040 | 36 | 36 | 11 | 36 |
| vehicle | 1.0 final | 36 | 1216 | 15 | 5 | 15 | 1429 | 33 | 36 | 14 | 36 |
| vehicle | 0.91 today | 36 | 1699 | 36 | 11 | 36 | 1912 | 36 | 36 | 11 | 36 |
| vehicle | 0.91 final | 36 | 990 | 0 | 1 | 0 | 1203 | 1 | 18 | 5 | 18 |
| static | 1.0 today | 60 | 1852 | 60 | 11 | 60 | 2065 | 60 | 60 | 11 | 60 |
| static | 1.0 final | 60 | 1131 | 9 | 4 | 9 | 1344 | 60 | 60 | 15 | 60 |
| static | 0.91 today | 60 | 1738 | 60 | 11 | 60 | 1951 | 60 | 60 | 11 | 60 |
| static | 0.91 final | 60 | 940 | 0 | 2 | 0 | 1153 | 0 | 30 | 5 | 30 |

## Applied and still open

- Applied: the sentences in `story_writer/fallback_templates.md`; template record
  `artifacts/STORY_FALLBACK_TEMPLATES_V3_APPROVED_20261203.md`; tests `test_story_family_sentences.py`,
  `test_story_pacing.py`, `test_story_template_props.py` and `backend/tests/unit/test_walker2_flower_sway.py`.
- Open: rate control (`VOICE_RATE_CONTROL_PLAN_20261203.md`); one real-voice render per family after the spend
  approval, and no gate before that; worker redeploy; the falling-rain engine backlog item.
