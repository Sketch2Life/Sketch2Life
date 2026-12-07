# SRS amendment draft for FEAT-099 (not applied, not signed)

For `FEAT-063.../SKETCH2LIFE_SYSTEM_ARCHITECTURE_SRS.md` (v2.7-draft, unsigned). The SRS file is not edited. Until the
owner accepts this text, the current video path (`ltx`) stays the default and the new engine is only selectable for
trials.

## A. A second video path drawn from the child's own picture

| Place | Today | Proposed |
|---|---|---|
| §1 scope paragraph and the out-of-scope list ("Hoạt ảnh tranh bằng PixiJS") | drawing animation is excluded | Ngoài phạm vi: hoạt ảnh tương tác chạy trên thiết bị (PixiJS), canvas dùng chung. Được phép: video MP4 dựng ở máy chủ, trong đó chủ thể được chuyển động từ chính điểm ảnh của tranh trẻ. |
| Pipeline text (§2, step 13, technology table, "Image-to-video" row) | LTX-2.5 per scene is the target | Video engine được cấu hình: `layers` (chuẩn bị nền và mask trên GPU; dựng cảnh, chuyển động và hình minh hoạ trên CPU) hoặc `ltx` (image-to-video LTX-2.5, giữ để quay lại). `layers` là hướng thử nghiệm được chủ sở hữu chọn ngày 2026-11-27. |
| FR-AI-05 | image-to-video; no PixiJS | M: Tạo video cho một trẻ từ tranh đã chọn bằng engine được cấu hình. Với `layers`, chủ thể không bị model vẽ lại; phần không tách được thì chuyển động cả khối. |
| FR-AI-06, FR-AI-13, BR-45 | character consistency check; Character Bible; LTX stages | Với `layers`: cổng kiểm là điểm ảnh chủ thể lấy từ tranh, chủ thể trong khung, đầu ra lặp lại được; cảnh không đạt hạ xuống mức đơn giản hơn. Character Bible và tạo lại bằng seed chỉ áp dụng cho `ltx`. |
| AC-07 | "PixiJS motion" forbidden | "không có hoạt ảnh chạy trên thiết bị" thay cho "PixiJS motion". |
| New | — | Mỗi cảnh có fact trình bày fact đó bằng hình (gọi tên, bộ phận, đếm, di chuyển, công dụng, thay đổi, so sánh, ôn lại); thiếu hình đã duyệt thì dùng cách trình bày dự phòng. |

## B. One drawing-guide level (built on this branch)

| Place | Today | Proposed |
|---|---|---|
| FR-AI-15, AT-18, UC text "chọn topic/độ khó" | the adult picks a difficulty; topic and difficulty are sent | Một mức hướng dẫn cho mọi tuổi. Chỉ topic và tên chủ thể được gửi; không gửi hồ sơ hay tranh. |

## C. Fitting the video to the child (Rev 7)

| Place | Proposed |
|---|---|
| BR-19, BR-21, FR-C-05 | Hồ sơ có thêm: sở thích chọn từ danh sách, chủ đề cần tránh, cài đặt cách xem. Người lớn bật từng mục; mặc định tắt. |
| BR-21 and an ADR after ADR-0027 | Model có thể nhận tên chủ đề cần tránh (danh sách cho phép, không kèm lý do). Cài đặt cách xem, ghi chú tự do và lịch sử không gửi cho model. |
| BR-20, FR-C-07 | Không đổi: không chẩn đoán, không suy diễn; nhu cầu hỗ trợ nhạy cảm vẫn ngoài AI context. |
| New | Với band 36–71 tháng, video có thể mời trẻ cùng đếm một lần; con số hiện ra phải lấy từ phần đã kiểm tra. |

## Open before signing

- Legal check named in `PLAN_REV7.md` section 6.
- AI disclosure and picture review required by the picture model licence (`../research/LICENCE_CHECK.md`).
