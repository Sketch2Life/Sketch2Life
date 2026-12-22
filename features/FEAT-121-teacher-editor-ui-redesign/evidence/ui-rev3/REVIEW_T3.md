# REVIEW T3: TRẢ LẠI vì BUG-04 (Opus, 2026-12-22, vòng 1)

- Diff đọc hết; sửa thêm file nối dây ngoài danh sách: chấp nhận. Tự chạy vitest 1364/1364, tsc 4 lỗi cũ.
- Đã xem ảnh UI-04, UI-05 (12/18 font tận mắt, đủ thường/đậm/nghiêng), BUG-04. 18 font đủ dấu tiếng Việt. UI-26 PASS nên T2 QUA.
- BUG-04 (S2) xác nhận. Nguyên nhân gốc: `updateTextWrap` chuyển sang ngắt theo ký tự khi ngắt theo từ cao hơn ô. Không phải do font tải muộn. Hướng sửa: đổi font/cỡ/kiểu/giãn cách thì ô tự cao lên theo ngắt từ, chung một bước hoàn tác.
- Sửa cùng T4a, vì T4a thêm giãn chữ và giãn dòng dùng đúng cơ chế này. T3 chỉ QUA khi test lại BUG-04 đạt.
