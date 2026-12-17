# SRS amendment draft for RV3 (DRAFT, not applied)

- Status: DRAFT. Awaiting owner review. The SRS, `docs/context/SRS_AUTHORITY.md` and the English
  copy are unchanged.
- Base: `features/FEAT-063-system-architecture-rearchitecture/artifacts/SKETCH2LIFE_SYSTEM_ARCHITECTURE_SRS.md`,
  746028 bytes, SHA-256 `6E5EFCCC6693E85142DCFDEB3BEE2127B2909A1649DA7ED70063154BA218F6D8` (Rev82),
  signed off as final at Rev81 (D-226). Line numbers refer to these bytes.
- Proposed form: one new section 31.25 that takes precedence, pointer marks on the older lines, one
  revision row and one contents entry, as Rev79 to Rev82 did. The revision number is assigned when
  applied. How the sign-off is renewed is Q118-01 in `../DECISIONS.md`.
- "Depends on" names open decisions or questions. `O-118-..` is an owner decision already recorded.
  Wording that depends on an open decision shows the plan's recommendation and is not decided.
- New IDs used here are the next free ones: BR-61, BR-62, FR-P-14, FR-P-15, FR-PL-26, FR-T-23,
  FR-P-16, AC-68 to AC-70.

## Part A: core changes (P2)

### A1. Section 2, age scope (line 175)

- Current: "Phạm vi tuổi child là 3–10 (36–120 tháng), chia ba age band versioned: 36–71, 72–107 và 108–120 tháng."
- Proposed: "Phạm vi tuổi child cho hồ sơ, run và bài học mới là 36–71 tháng (3 đến dưới 6 tuổi), dùng một age band versioned `age-36-71-months-v1`. Dữ liệu đã lưu với band cũ vẫn đọc được. Profile/run giữ band version đã dùng; không lưu ngày sinh chính xác."
- Reason: the product is narrowed to preschool children.
- Depends on: O-118-02.

### A2. BR-18 (line 281)

- Current: "Hồ sơ Parent và Teacher dành cho trẻ 36–120 tháng (3–10 tuổi), chia age band versioned..."
- Proposed: "Hồ sơ Parent và Teacher được tạo hoặc sửa mới dành cho trẻ 36–71 tháng (3 đến dưới 6 tuổi), band `age-36-71-months-v1`; lưu tuổi theo tháng và pin band version đã dùng, không lưu ngày sinh chính xác. Không gửi tên/tên gọi thân mật cho model. Hồ sơ đã lưu có tuổi 72 tháng trở lên được giữ, xem và xóa được, không tạo story mới; được phép sửa tuổi về trong phạm vi 36–71 tháng. Không migration và không xóa dữ liệu."
- Reason: new age limit and the handling of stored profiles.
- Depends on: O-118-02; D6 for the last two sentences.

### A3. BR-57 (lines 2566 and 2711) and FR-PL-25 (lines 2500 and 2695), and line 1115

- Current (2695): "Giới hạn profile/run mới ở 36–120 tháng, chia ba band versioned..."
- Proposed FR-PL-25: "Giới hạn hồ sơ, run và bài học mới ở 36–71 tháng, band `age-36-71-months-v1`; profile/run giữ age-band version đã dùng. Hồ sơ ngoài phạm vi không được nhận run mới (mã `PROFILE_AGE_OUT_OF_SCOPE`, thông báo \"Ứng dụng hiện dành cho bé 36–71 tháng (3 đến dưới 6 tuổi)\"); run đã accept trước khi hồ sơ ra ngoài phạm vi có thể hoàn tất theo eligibility snapshot lúc accept và các guard authorization/safety/lifecycle hiện hành. Story đã hoàn tất vẫn xem được."
- Proposed BR-57: "Hồ sơ và run mới có age range 36–71 tháng với band `age-36-71-months-v1`. Hồ sơ ngoài phạm vi không nhận run mới; run đã accept trước đó có thể hoàn tất theo accepted eligibility snapshot; legacy draft chỉ đọc/xóa."
- Line 1115 current: "V2.3 nhận tuổi 36–120 tháng cho profile Parent và Teacher..." Proposed: pointer mark to section 31.25.
- Lines 2500 and 2566 (trace rows, English): update the range and band to match, at apply time.
- Reason: same as A2. The existing rules for 121-155 months are covered by "outside the scope".
- Depends on: O-118-02, D6.

### A4. NFR-38 (line 2740)

- Current: "Nội dung V1 tiếng Việt; mục tiêu trẻ 3–10 tuổi, Montessori-inspired..."
- Proposed: "Nội dung V1 tiếng Việt; mục tiêu trẻ 36–71 tháng (3 đến dưới 6 tuổi), Montessori-inspired, child-centered và người lớn là guide/observer/supporter."
- Depends on: O-118-02.

### A5. AC-62 (line 2760), AC-66 (line 2764), section 31.17 (line 3049)

- AC-62 current: "Tuổi child ở biên 36, 71, 72, 107, 108 hoặc 120 tháng ..."
- Proposed AC-62: "Tuổi child ở biên 35, 36, 71 hoặc 72 tháng | Tạo/sửa hồ sơ và tạo run | 36 và 71 được nhận; 35 và 72 bị từ chối với mã rõ ràng; dữ liệu đã lưu ngoài phạm vi vẫn đọc được."
- AC-66: keep as history with a pointer mark; the boundary is now 72 months.
- Line 3049 current: "Age remains 36–120 months with the current versioned age bands." Proposed: pointer mark to section 31.25. The 4-8 guide step rule is unchanged.
- Depends on: O-118-02, D6.

### A6. New BR-61, four ideas per preschool lesson

- Current: none.
- Proposed: "BR-61 | Kiến thức của một bài học mầm non gồm đúng 4 ý, mỗi ý một câu: tên, một đặc điểm nhìn thấy, tiếng kêu hoặc công dụng, nơi sống hoặc nơi làm việc. Bài lộ trình dạy đủ 4 ý ở mọi chế độ tạo story. Khi tranh khác chủ thể của bài, ý của bài không được dùng. Tranh vẽ tự do ở tuổi này có tối đa 4 ý, ý về nơi sống là không bắt buộc. Mỗi câu tối đa 10 từ."
- Reason: school request to limit preschool content.
- Depends on: O-118-03, O-118-08; D3 (kind `PLACE`), D4, D18. The 10-word limit is the plan's proposal in P4.

### A7. New BR-62, no science terms, digits or measurements

- Current: none.
- Proposed: "BR-62 | Nội dung kiến thức cho bé 36–71 tháng không dùng thuật ngữ khoa học, chữ số, đơn vị đo hay số đo. Viết tắt đơn vị (km, km/h, kg, g, cm, m, l) luôn bị cấm. Số chữ chỉ bị cấm khi đứng trước từ chỉ đơn vị hoặc thời gian; các từ \"mươi\", \"chục\", \"trăm\", \"nghìn\", \"ngàn\", \"triệu\", \"tỷ\", \"tỉ\" luôn bị cấm. Được phép đếm nhỏ (\"hai tai\", \"bốn bánh xe\") và câu mở đầu \"Một ngày nọ\". Ngoại lệ: video story được vẽ chữ số trên hình chỉ để đếm bộ phận, tối đa 5; số dấu đếm bằng đúng số được nói trong lời kể, không che nét vẽ của bé; lời kể và phụ đề không có chữ số."
- Depends on: O-118-03 for the first sentence; D17 (with its 2026-12-14 counting-badge exception) for the rest. D5 decides warn or block for teacher notes, so no rule is written for that here.

### A8. New FR-P-14, narration for each drawing step

- Current: none. Line 475 reads "V1 luôn tắt nhạc nền và hiệu ứng âm thanh."
- Proposed: "FR-P-14 | M | Với 15 bài lộ trình, mỗi bước vẽ có một đoạn lời đọc tiếng Việt nói rõ đang vẽ gì, được tạo sẵn và được người duyệt trước khi phát hành, đóng gói cùng ứng dụng. Không gọi model hay mạng để đọc lời khi chạy. Thiếu clip thì im lặng và không chặn bước vẽ. Tranh vẽ tự do ngoài 15 bài không có lời đọc."
- Proposed replacement for line 475 (owner decision of 2026-12-14 in `../DECISIONS.md`): "V1 luôn tắt nhạc nền. Video story không có hiệu ứng âm thanh, trừ tiếng con vật hoặc tiếng phương tiện đã duyệt, có ghi nguồn và giấy phép, phát sau lời mời nghe và không đè lên lời đọc. Lời đọc từng bước vẽ (FR-P-14) là lời nói, không phải hiệu ứng âm thanh."
- Reason: note item 1.
- Depends on: O-118-04, O-118-05, O-118-06. A mute toggle (D15) and the voice source (D14) are not written into the requirement; D16 (web Teacher player) stays open.

### A9. New FR-P-15, preschool learning path

- Current: none.
- Proposed: "FR-P-15 | M | Parent mobile có lộ trình cố định 3 chủ đề (Động vật, Phương tiện, Nghề nghiệp), mỗi chủ đề 5 bài theo thứ tự. Bài chưa xuất bản hiển thị \"Sắp có\". Không khóa bài và không theo dõi tiến độ. Mỗi bài lộ trình luôn dùng guide vẽ riêng đã soạn của bài, không dùng hình từ catalog."
- Depends on: O-118-01, O-118-05; D11 for "no lock, no progress".

### A10. BR-46 (line 309), FR-P-11 (line 540), FR-AI-15 (line 601)

- Current: "catalog đã duyệt ưu tiên" / "Catalog đã duyệt được ưu tiên" / "Parent guide dùng SVG catalog trước".
- Proposed, one sentence appended to each: "Ngoại lệ: bài lộ trình (FR-P-15) luôn dùng guide đã soạn của bài và mặc định bật guide; người lớn vẫn được tắt. Guide không chặn bước chụp tranh."
- Reason: the narration clips must match the steps, so a path lesson cannot take a catalog drawing.
- Depends on: O-118-05. "On by default" comes from the plan's review change to P10 and needs the owner's confirmation at review.

### A11. New acceptance cases

- "AC-68 | Bài 36–71 tháng được xuất bản hoặc story được tạo từ bài đó | Kiểm tra kiến thức | Đúng 4 ý thuộc 4 loại; không có chữ số, đơn vị đo, thuật ngữ khoa học." Depends on D3, D17.
- "AC-69 | Bài lộ trình đang ở một bước vẽ | Chuyển bước, xem lại, tắt tiếng hoặc thiếu clip | Phát đúng clip của bước; không chồng tiếng; không có lời gọi mạng cho lời đọc; thiếu clip thì im lặng." Depends on D15 for the mute part.
- "AC-70 | Phụ huynh mở lộ trình | Chọn một bài | Thấy 3 chủ đề x 5 bài đúng thứ tự; bài chưa xuất bản không mở được; bài đã xuất bản mở đúng guide của bài." Depends on D11.

## Part B: school review items (proposals, pending decisions, not part of Part A)

Nothing in Part B is decided. It is not applied together with Part A unless the owner says so.

### B1. Video model (P17)

- Current (section 31.22, line 3149 onward): per-scene image-to-video is removed, and "The child's drawing is not repainted by a generative model."
- Proposed text, only if a spike leads to a change: "Nhóm được phép thử nghiệm một model tạo video khác trên dữ liệu tổng hợp để so sánh với engine hiện tại về chất lượng, độ giữ nguyên tranh của bé, thời gian chờ và chi phí. Kết quả thử nghiệm không thay đổi §31.22 cho tới khi chủ sở hữu quyết định."
- Reason: school note S4.
- Depends on: Q118-02; Modal approval. Adopting a model would need a new amendment that states what happens to "the drawing is not repainted".

### B2. New FR-T-23, teacher video settings (P17)

- Current: FR-AI-04 lets the system choose the length (30-90 seconds); there is no teacher setting.
- Proposed: "FR-T-23 | S | Trước khi tạo video mẫu, Teacher chọn các thông số trong danh sách cho phép (dự kiến: độ dài, mức chuyển động nhẹ/vừa/nhiều, tốc độ giọng, bối cảnh). Backend lưu lựa chọn theo run và chuyển cho worker; giá trị ngoài danh sách bị từ chối; không chọn thì dùng mặc định của hệ thống. Thông số không được nới lỏng safety, quota hay giới hạn độ dài."
- Depends on: Q118-03, and the spike in B1.

### B3. New FR-P-16, real-world link per drawing step (P18)

- Current: none.
- Proposed: "FR-P-16 | S | Mỗi bước vẽ của bài lộ trình có một câu nối bộ phận đang vẽ với vật thật (ví dụ \"Đây là tai, mèo dùng tai để nghe\"), nằm trong lời đọc của bước. Sau khi vẽ xong, hiển thị một ảnh thật có quyền sử dụng được ghi nhận, kèm gợi ý cho phụ huynh (ví dụ \"Con tìm cái tai của con mèo trong ảnh\")."
- Reason: school note S6.
- Depends on: Q118-04; approval of P18.

### B4. New FR-PL-26, Montessori lesson structure (P19)

- Current: FR-PL-13 (line 2683) and line 2586 list drawing steps, knowledge notes, age target, activities and "ghi chú Montessori".
- Proposed: "FR-PL-26 | S | Mỗi bài lộ trình ghi: mục tiêu; đồ thật hoặc ảnh thật cần chuẩn bị; bài ba giai đoạn (\"Đây là...\", \"Con chỉ...\", \"Cái gì đây?\"); hoạt động thực hành; cách trẻ tự kiểm tra; điều phụ huynh quan sát. Bốn ý kiến thức (BR-61) không đổi; chi tiết thêm nằm ở phần hoạt động."
- Reason: school note S8.
- Depends on: Q118-05; approval of P19.

## Not proposed

- The teacher direction cap of 600 characters (P3) is a technical limit; no SRS change is proposed
  while D1 is open.
- No change to BR-45 length or scene limits (D4 keeps 5 scenes, inside the current 5-15).
- Subject motion (P15) is a quality change inside section 31.22; no SRS change is proposed.
