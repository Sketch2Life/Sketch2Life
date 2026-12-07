# Kế hoạch FEAT-115 — bản 4: lời mời, nhóm phụ huynh, video, chi tiết buổi, nút giữa

- Status: APPROVED (2026-12-07, yêu cầu của chủ dự án "check và fix bug này … reseach và fix UI"); implementation IN_PROGRESS
- Plan revision: 4 (bản 3 ở `PLAN_REV3.md` / `PLAN.md`)

## 0. Gộp code đồng đội trước

`origin/deploy/staging-cloud` đi trước 6 commit (UI phụ huynh của HieuNewBie, AnhKhoaa157). Đã gộp trước khi sửa.
Nút giữa thanh công cụ của đồng đội được giữ làm **nút chụp duy nhất**; nút trên ảnh trang chủ bỏ đi (thay quyết
định "không có nút ở thanh công cụ" của bản 2).

## 1. Lỗi giáo án của nhóm và tên nhóm — nguyên nhân

`GET /api/lesson-library/v1/me/parent-groups/{id}/lessons` và các trường tên nhóm, tên trường, số lượng mới chỉ có
trong mã backend chưa commit. Máy chủ staging (Railway) trả 404 cho đường dẫn đó (đường dẫn có sẵn trả 401 khi chưa
đăng nhập). Sửa tận gốc là **deploy backend**; việc deploy cần chủ dự án cho phép, không tự làm.

Phía app: khi gặp 404, báo rõ máy chủ chưa hỗ trợ và cho nút mở kho giáo án, thay vì "Thử lại" vô ích.

## 2. Việc sẽ làm

| Phần | Việc |
|---|---|
| Lời mời | Hai mục riêng "Giáo án" và "Nhóm phụ huynh" (tab chuyển mục, có chấm đỏ và số); mỗi lời mời một thẻ lớn, nút to; lời đã trả lời tách xuống "Đã trả lời" |
| Chấm đỏ | Tab Giáo án khi có lời mời; tab Cài đặt khi có thông báo chưa đọc hoặc lời mời nhóm; nút "Lời mời" trong kho giáo án |
| Nhóm | Thanh trên ghi "Chi tiết nhóm", tên nhóm chỉ hiện một lần trong thẻ; lỗi 404 có lời giải thích |
| Video | Video lên đầu màn; nút "Xem ngang toàn màn hình"; vào toàn màn hình thì xoay ngang, thoát thì trả lại |
| Chi tiết buổi | Hoạt động và Câu chuyện thu gọn, bấm mới mở; lưu ý an toàn luôn hiện |

## 3. Chuẩn tham chiếu

- Chấm đỏ (small badge) báo có điều mới trên thanh điều hướng (Material, qua SAP Fiori); nhãn đọc cho trình đọc màn
  hình phải nói rõ, không chỉ dựa vào màu.
- Thu gọn nội dung dài trên màn nhỏ; không thu gọn thông tin quan trọng (Red Hat UX), nên lưu ý an toàn để ngoài.
- `expo-av` `onFullscreenUpdate` + `expo-screen-orientation` để khóa ngang khi toàn màn hình.

## 4. Tiêu chí chấp nhận

- Lời mời giáo án và lời mời nhóm không nằm chung một danh sách; có chờ trả lời thì có chấm đỏ.
- Vào toàn màn hình video thì màn hình ngang; thoát ra trở lại bình thường.
- Chi tiết buổi mở ra chỉ thấy tiêu đề các mục, bấm mới thấy nội dung.
- tsc sạch, vitest xanh, kiểm tra chữ UI đạt.
