# Kế hoạch FEAT-115 — bản 3: sắp xếp lại bố cục

- Status: APPROVED (2026-12-07, "fix UI tiếp đi, reseach thêm về cách sắp xếp Ui, và làm cho nó ok hơn đi"); implementation IN_PROGRESS
- Plan revision: 3 (bản 1 ở `PLAN_REV1.md`, bản 2 ở `PLAN_REV2.md`, cả hai đã code xong)

## 1. Vì sao làm

Chủ dự án ngày 2026-12-07: "tôi thấy cách bố trí đang ko hợp lý". Đã chạy app trên emulator (tài khoản đã đăng nhập) và
xem từng tab. Những chỗ bố trí sai:

| # | Màn | Thấy gì | Vì sao sai |
|---|---|---|---|
| 1 | Trang chủ | Ảnh lớn chiếm nửa màn (300 px); video chỉ thấy khi kéo | Màn đầu tiên là chỗ người dùng nhìn nhiều nhất |
| 2 | Trang chủ | "Xem tất cả" chỉ là nút tròn có mũi tên, không chữ | Nút chỉ có biểu tượng khó hiểu; chữ rõ hơn |
| 3 | Trang chủ | Ba ô Ghi chú / Giáo viên / Nhóm ở cuối trang | Trang chủ chỉ có một việc (chụp tranh); ba mục này thuộc trang của bé và Cài đặt |
| 4 | Trang chủ | Không có giáo án thì hiện ô rộng "Kho giáo án" | Lặp lại tab Giáo án ngay bên dưới |
| 5 | Tab "Truyện" | Màn mở ra tên "Lịch sử buổi học" và có nút quay lại | Tên tab và tên màn phải trùng; màn gốc của tab không có nút quay lại |
| 6 | Tab "Truyện" | "Đang tải…" nằm dưới danh sách | Trạng thái tải đặt ở chỗ nội dung sắp hiện, hoặc trên cùng |
| 7 | Tab Giáo án | "Chưa có bài học" không nói gì thêm; nút lời mời chỉ có biểu tượng phong bì | Màn trống phải nói vì sao và làm gì tiếp; nút cần chữ |
| 8 | Cài đặt | "Đăng xuất" nằm sau số phiên bản, không ở trong nhóm | Theo quy ước Cài đặt, đăng xuất ở nhóm riêng cuối cùng, phiên bản ở dưới cùng |

Ghi chú: thư viện trống lúc kiểm tra là do máy chủ staging lúc đó không trả giáo án công khai hay được chia sẻ nào
(trang chủ cũng hết giáo án cùng lúc). Đây là dữ liệu, không phải lỗi app.

## 2. Chuẩn tham chiếu

| Nguồn | Điều dùng |
|---|---|
| Material 3 / Android – Layouts and navigation patterns | Thanh điều hướng 3–5 đích cùng cấp; mỗi tab giữ trạng thái riêng |
| Apple HIG – Tab bars | Tab dùng để điều hướng, không làm hành động; tên tab phản ánh cấu trúc thông tin |
| Android / NN/g – nút Up | Màn gốc của tab không hiện nút quay lại; nút Back của máy về Trang chủ rồi thoát |
| NN/g – The fold | Phần trên cùng được nhìn nhiều gấp đôi; dành cho việc chính và nội dung chính |
| NN/g – Mobile UX | Màn nhỏ: bớt khung trang trí để nội dung chính có chỗ |

## 3. Việc sẽ làm

A. Trang chủ
1. Ảnh lớn thấp xuống 200 px; nút "Chụp tranh" vẫn là nút duy nhất trên ảnh.
2. Tiêu đề mục có chữ "Xem tất cả" thay cho nút tròn mũi tên.
3. Bỏ ba ô Ghi chú / Giáo viên / Nhóm khỏi trang chủ (vẫn mở được ở trang của bé và Cài đặt).
4. Bỏ ô rộng "Kho giáo án" khi không có giáo án (tab Giáo án đã có).

B. Tab video
1. Tab đổi tên "Truyện" thành "Video", biểu tượng phim; màn đổi tên thành "Video của bé". Mục "Video gần đây"
   trên trang chủ dẫn vào đúng màn này.
2. Màn danh sách không còn nút quay lại; nút Back của máy về Trang chủ như các tab khác.
3. Trạng thái tải đặt trên danh sách. Màn trống: "Chưa có video nào" với nút "Chụp tranh" đưa về trang chủ.

C. Tab Giáo án
1. Màn trống nói thêm một dòng: giáo án công khai hoặc do trường chia sẻ sẽ hiện ở đây.
2. Nút lời mời có chữ "Lời mời" bên cạnh biểu tượng, vẫn giữ số đếm.

D. Cài đặt
1. "Đăng xuất" nằm trong một nhóm riêng ở cuối; số phiên bản ở dưới cùng.

Không đổi: dữ liệu, API, luồng chụp tranh, màu và hình đã duyệt. Không có hình mới.

## 4. Tiêu chí chấp nhận

- Màn đầu của trang chủ (không kéo) thấy được nút "Chụp tranh" và hàng "Video gần đây" khi có video.
- Trang chủ không còn ô Ghi chú / Giáo viên / Nhóm / Kho giáo án.
- Tab thứ ba tên "Video", màn của nó tên "Video của bé", không có nút quay lại; Back của máy về Trang chủ.
- Màn trống của thư viện có một dòng giải thích; nút lời mời có chữ.
- Cài đặt: Đăng xuất trong nhóm riêng, phiên bản dưới cùng.
- tsc sạch, vitest xanh, kiểm tra chữ UI đạt; ảnh chụp emulator lưu ở `evidence/screenshots/rev3/`.
