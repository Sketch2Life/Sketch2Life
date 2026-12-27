# REVIEW T5: CODE QUA, CHỜ TEST UI (Opus, 2026-12-22)

- Đọc diff các file chính. Tự chạy `src/modules/teacher src/shared` nối tiếp: 2042/2042, không còn lỗi Unhandled, tsc 4 lỗi cũ.
- Tự mở trang: bài cũ "Đã lưu", tab Hướng dẫn vẽ chỉ còn lưới hình.
- PHÁT HIỆN NGOÀI PHẠM VI: app phụ huynh, `BlockSlide.tsx:156-168`, `DrawBlock` vẽ hình vuông cạnh bằng chiều rộng khung. Đọc code: khung 1152×540 sẽ bị cắt phần dưới và các nút bước. Chưa chạy máy ảo để xác nhận. Cần chủ dự án duyệt trước khi sửa.

## Sau lượt test UI: TRẢ LẠI vì BUG-15, 16 (sửa kèm T6)

- UI-16, 17, 18 đạt; BUG-12, 13, 14 đóng, T4c QUA. UI-19 hỏng ở nút trình chiếu và khung nhỏ/cao.
- BUG-17 (khung vẽ luôn nằm trên chữ và ảnh): do cách dựng từ trước, khung tương tác là lớp HTML đè lên canvas. HOÃN, để chủ dự án quyết ở cuối; T6 chỉ không cho giao diện hứa sai.
- BUG-18, 19: sửa kèm T6.
