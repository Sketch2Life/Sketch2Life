# REVIEW T4b: TRẢ LẠI, sửa kèm T4c (Opus, 2026-12-22)

- BUG-06, 07, 08 đóng, T4a QUA. Phép tính cắt ảnh đọc hết và đúng; kéo thật đạt với ảnh thường, xoay, lật, 50% và 200%.
- Tự chạy vitest 1430/1430, tsc 4 lỗi cũ.
- Còn BUG-09, 10, 11 (đều S2). BUG-10: ảnh chỉ còn 4 tay nắm góc (quyết định của Opus, để web và app phụ huynh vẽ như nhau).
- BUG-09 cùng gốc với BUG-06 (`.ed-canvas-bar__txt` ẩn chữ): phải sửa tận gốc, nút không có icon thì chữ không bao giờ ẩn.
- Chưa thử được: thay ảnh sau khi cắt, Ctrl+C/V thật.
