# REVIEW T4c: CODE QUA, CHỜ TEST UI (Opus, 2026-12-22)

- Đọc diff các file chính. Tự chạy cả `src/modules/teacher src/shared` nối tiếp: 2015/2016, tsc 4 lỗi cũ.
- Ca hỏng `warns before unload` lúc có lúc không (chạy riêng 3 lần: hỏng 1): dòng 106 kiểm ngay sau khi lưu, trước khi listener cũ được gỡ. Sai về phía cảnh báo thừa, không mất bài. Sửa test bằng `waitFor` ở T5.
- 1 lỗi "Unhandled" quanh `GuideGallery.tsx:148` (src/shared/guides) khi chạy trọn bộ, chạy riêng không thấy. Xem ở T5 vì T5 đụng phần hướng dẫn.

## Sau lượt test UI: TRẢ LẠI, sửa kèm T5

- BUG-09, 10, 11 đóng, T4b QUA. Phím tắt, cọ, Ctrl+Z khi cắt, khôi phục bản chưa lưu, thay ảnh đã cắt: đạt.
- BUG-12, 13, 14 (S2) đều ở bố cục hẹp. Hướng sửa gốc: đo bề rộng thật của cột thay vì số khai tay; mọi bảng con của thanh ở lớp trên cùng như BUG-11; chỉ một mục mở một lúc trong "⋯".
