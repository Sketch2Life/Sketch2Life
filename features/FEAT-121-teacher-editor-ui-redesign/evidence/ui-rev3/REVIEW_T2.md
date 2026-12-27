# REVIEW T2: QUA PHẦN CODE, CÒN CHỜ UI-26 (Opus, 2026-12-22)

- Diff đọc hết. Trường mới đều tùy chọn; backend không lưu trường trống nên nội dung cũ giữ nguyên hash; web chuẩn hóa ở lớp API, clipboard và khi so sánh; app phụ huynh bỏ trường sai chứ không bỏ phần tử.
- Tự chạy: vitest canvas + pages + shared/api 1344/1344; `api` healthy; mở bài cũ trên trình duyệt thấy "Đã lưu", 7 slide đúng, không có thanh khôi phục.
- Backend 341 qua, 3 hỏng (theo agent code, trùng baseline). Chưa chạy: trọn bộ backend, test postgres.
- Chấp nhận ngoại lệ `borderRadius: el.radius` ở `parentCalmDesign.test.ts`: là nội dung slide, không phải góc của app.
- Chưa kiểm: app phụ huynh trên máy ảo (sau T4, khi có slide dùng trường mới).
- UI-26 (sửa, lưu, tải lại qua API mới) chạy chung lượt test T3.
