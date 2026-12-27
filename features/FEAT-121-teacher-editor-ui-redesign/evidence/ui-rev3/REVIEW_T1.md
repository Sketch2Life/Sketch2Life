# REVIEW T1: QUA (Opus, 2026-12-22)

- Diff đọc hết, đúng phạm vi (thêm `EditorShell.tsx` để bỏ prop thừa, chấp nhận). Tự chạy: tsc còn 4 lỗi cũ; vitest `teacher/canvas` + `teacher/pages` 1061/1061.
- Ảnh UI-01 (trước, slide, tải lại, trình chiếu), UI-02, UI-03 đã xem: chữ nghiêng thật với cả ba font, tên nằm dưới slide.
- BUG-01 xác nhận: font có chân là font hệ thống, thiếu chữ Việt. Sửa ở T3 (Noto Serif đi kèm), kiểm ở UI-05.
- BUG-02: tên toàn dấu cách thì giữ tên cũ. Giao kèm T2.
- BUG-03: thanh nổi che ô chữ bên cạnh. Giao kèm T4.
- Chưa kiểm được: kéo đổi thứ tự slide bằng chuột (công cụ không kích hoạt kéo thả HTML5); cần chủ dự án thử tay.
