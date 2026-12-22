# REVIEW T6: TEST TỰ ĐỘNG QUA, CHƯA THỬ TRÊN GIAO DIỆN (Opus, 2026-12-22)

- Tự chạy `src/modules/teacher src/shared` nối tiếp: 2057/2057, tsc 4 lỗi cũ.
- Đã đọc: `guideRange` (thay bộ hướng dẫn chỉ khi còn slide "Ôn lại", an toàn hơn trước) và `HoverPreview`. Chưa đọc hết phần còn lại của diff.
- CHẶN: phiên đăng nhập ở tab `seed` đã hết hạn, trang về màn đăng nhập. Cần chủ dự án tự đăng nhập, rồi mới chạy UI-19 đến UI-24, BUG-15, 16, 18, 19.
- Cần thử riêng: thêm lẻ slide mở đầu, tự đặt tên một slide phía sau là "Ôn lại", rồi "Dùng cả bài": số slide báo sẽ thay phải đúng và hoàn tác được.
- Hỏi chủ dự án: giữ hay bỏ lựa chọn "Thay thế bài hiện tại" trong `DeckDialog` (không còn lối vào).

## Sau lượt test UI: TRẢ LẠI vì BUG-20 (S1)

- UI-20, 22, 24 đạt; BUG-16, 18, 19 đóng, BUG-15 còn phần đáp án (BUG-21).
- BUG-20: review trước đã nghi. Quyết định: chỉ thay khi MỌI slide trong đoạn nhận ra được là slide của bộ vẽ; ngược lại thì chèn thêm, không xóa gì. Áp dụng cho cả nút cập nhật bộ cũ.
- BUG-23: dữ liệu là clip ngắn về chủ thể, không phải video dạy vẽ. Đổi tên thẻ thành "Video ngắn", không đổi dữ liệu.

## Vòng sửa 1: CODE QUA (Opus)

- Đọc hết `guideSet.ts`: phải trùng tên VÀ nội dung với bộ dựng sẵn, mọi slide trong đoạn đều được nhận ra, không trùng hai lần. Không còn chỗ nào dùng `guideRange`. Rủi ro còn lại: slide giáo viên trùng cả tên lẫn nội dung với slide của bộ; chấp nhận.
- Tự chạy nối tiếp: 2079/2079, tsc 4 lỗi cũ.
- Kiểm lại BUG-20..27 trên giao diện chung với T7.

## Sau lượt T7: T6 QUA (BUG-20..27 đóng). Vòng sửa cuối: BUG-28..32, chờ code.
