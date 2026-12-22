# REVIEW T3 + T4a: T3 QUA, T4a TRẢ LẠI vì BUG-06 (Opus, 2026-12-22)

- BUG-04 đã sửa đúng gốc (`fitTexts` trong `setCanvas`), agent test thử lại đạt ở 4 nơi, một Ctrl+Z trả cả font và chiều cao. T3 QUA.
- Đọc diff các file chính (textFit, CanvasStage, TextOverlay, CanvasSlideEditor); tự chạy vitest 1395/1395, tsc 4 lỗi cũ. Tự mở trang: thanh một hàng ở 1280 px.
- BUG-06 (S2) menu Hiệu ứng trống chữ; BUG-07, 08 (S3). Sửa kèm T4b.
- Ghi nhận S3 sửa kèm: cỡ chữ khác nhau phải để trống, báo mã màu sai, khe hở ở "Căn phần tử".
- Chấp nhận: độ trong 0% ẩn hẳn chữ; giãn dòng 2 có thể vượt đáy slide (Canva cũng vậy).
