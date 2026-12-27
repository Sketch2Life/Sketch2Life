# REVIEW T7: QUA (Opus, 2026-12-22)

- Agent test: 29/29 ca đạt (26 ở lượt đầy đủ; UI-18, UI-23, UI-27 ở lượt ngắn sau khi sửa).
- Tự chạy sau thay đổi cuối: vitest `src/modules/teacher src/shared` 2088/2088 (208 file, chia 3 phần), tsc chỉ 4 lỗi cũ.
- Tự bấm lại ở 1280x800: UI-01 (nghiêng, gạch chân; Be Vietnam Pro, trong trang soạn), UI-12 (chỉ phần cắt ảnh), UI-16, UI-17, UI-19 (Bước tiếp tới bước 3/10 khi trình chiếu), UI-21 (thêm 14 slide, hoàn tác một lần), UI-26 (mở bài cũ: "Đã lưu", 7 slide; không tự lưu thử), BUG-32, BUG-33.
- Không tự bấm lại: gạch ngang và chữ hai dòng của UI-07, lật/bo/viền/thay ảnh của UI-12. Dựa vào kết quả của agent test.
- Hoãn: BUG-17 (S2), widget và video luôn nằm trên chữ và ảnh. Chờ chủ dự án quyết.
- Công cụ không giả lập được: kéo đổi thứ tự slide, Ctrl+C/V thật, bộ gõ Telex/VNI, Shift+lăn chuột, bảng màu của Windows.
- Chưa chạy: toàn bộ test backend và test postgres; app phụ huynh chưa xem trên máy ảo.
- Kiểm tra bảo mật repo: còn báo `compose.override.yaml` (đường dẫn máy, file riêng của máy, không commit). Đã bỏ đường dẫn máy trong `REV3_IMPLEMENTER_BRIEF.md`.
- Bài mẫu: 7 slide gốc, "Đã lưu". Chưa commit.
