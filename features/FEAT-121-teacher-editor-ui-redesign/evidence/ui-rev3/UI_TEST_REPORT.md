# Báo cáo test UI rev 3

Trang: localhost:5174, occurrence ca347066-6f05-4fea-b5a4-9e36812e86a1, 1280x800. Chưa đọc IMPL_T1.md.

| Lượt | Ca | Kết quả | Ảnh | Ghi chú |
| --- | --- | --- | --- | --- |
| T1-1 | UI-01 Nghiêng (4 nơi) | PASS | UI-01-truoc-*, UI-01-slide*, UI-01-thumbnail, UI-01-tailai, UI-01-trinhchieu | Baloo 2, Be Vietnam Pro, có chân đều nghiêng ở cả 4 nơi; bấm I lần nữa thì thẳng. Xem ghi chú phương pháp |
| T1-1 | UI-02 Sửa khi đang nghiêng | PASS | UI-02-dang-sua, UI-02-sau-esc | Ô sửa nghiêng, 2 dòng không nhảy, không mất dấu. Gõ bằng công cụ (chèn chuỗi), không qua bộ gõ Unikey/IME |
| T1-1 | UI-03 Tên slide | PASS | UI-03-* | Đôi bấm, Enter, Esc, F2 + bấm ra ngoài, Delete/Ctrl+Z trong ô, tên 136 ký tự có "...", toàn dấu cách, lưu + tải lại, đôi bấm tên slide chưa chọn, menu ⋯, cuộn dải |
| T1-1 | UI-03 (kiểm thêm) kéo đổi thứ tự slide | CHẶN | - | Thumbnail dùng kéo-thả HTML5; kéo chuột của công cụ không kích hoạt (thử 2 lần). Cần người thử tay |

## Ghi chú phương pháp
- Thumbnail ở cỡ thật quá nhỏ để thấy độ nghiêng chắc chắn (chữ cao khoảng 6 px). Đã chụp thêm ở 800x600 và đo độ xiên điểm ảnh của ảnh thumbnail bằng JavaScript (chỉ đọc, canvas rời): phóng lên 600x336, 3 dòng chữ TEST xiên 0,16-0,24; các dòng thumbnail đứng thẳng của slide khác đo được 0 (trừ một số dòng ngắn nhiễu). Hỗ trợ cho mắt nhìn, không thay hoàn toàn.
- Font đổi bằng phím mũi tên trên ô chọn (bàn phím thật).

## Console
Có 1 lỗi "ReferenceError: canConvert is not defined" (SlidePresenter), đánh dấu "from an earlier page load", module t=1797922178663 (trước phiên test). Trình chiếu trong lượt này chạy bình thường, không tái hiện. Không tính là lỗi; agent code nên xác nhận.

## Dọn dẹp
Đã xóa slide TEST, lưu, tải lại: đúng 7 slide gốc và tên (UI-don-dep-7-slide). Lưu 3 lần trong lượt. Không ghi được số phiên bản trước/sau.

## Lượt T2-3 (bước T2, T3)

Đã tải lại tab trước khi chạy. Phiên bản nháp: trước 6, sau 15.

| Lượt | Ca | Kết quả | Ảnh | Ghi chú |
| --- | --- | --- | --- | --- |
| T2-3 | UI-26 Mở không sửa | PASS | UI-26-* | 10 s không chạm: "Đã lưu", nút Lưu mờ, 7 slide. Lưu thay đổi nhỏ rồi tải lại: "Đã lưu" |
| T2-3 | UI-04 Menu phông | PASS | UI-04-* | Tên thật đúng phông; xem trước khi rê; rời chuột / Esc / bấm ngoài trả phông cũ, vẫn "Đã lưu"; Ctrl+Z 1 lần; mũi tên + Enter; "nghieng" báo "Không tìm thấy phông chữ"; "mali", "PLAY" ra đúng; menu không bị cắt. Xem BUG-05 (S3) |
| T2-3 | UI-05 18 phông, tiếng Việt | PASS (hiển thị chữ) | UI-05-* | Bảng từng phông bên dưới. Lỗi ngắt dòng khi đổi phông: BUG-04 |
| T2-3 | Đổi ô đã có chữ sang phông rộng hơn | FAIL | BUG-04-* | S2, cắt giữa từ |
| T2-3 | UI-06 Pacifico, Lora, Noto Serif nghiêng | PASS | UI-06-* | Đúng ở slide, thumbnail, sau lưu + mở lại trang (đúng ngay lần đầu), trình chiếu. Xem ghi chú |

### UI-05 từng phông (thường / đậm / nghiêng)
Chuỗi: "Ấ ệ ữ Ẵ ỡ đ Bé học vẽ", xem ở trình chiếu. Không thấy ô vuông, chữ lạc phông hay mất dấu ở phông nào.

| Phông | Thường | Đậm | Nghiêng | Ghi chú |
| --- | --- | --- | --- | --- |
| Be Vietnam Pro | đạt | đạt | đạt | |
| Roboto | đạt | đạt | đạt | |
| Open Sans | đạt | đạt | đạt | |
| Montserrat | đạt | đạt | đạt | bản thường rất mảnh |
| Nunito | đạt | đạt | đạt | đậm kiểm thêm bằng đo mực (+39%) |
| Lexend | đạt | đạt | đạt | bản thường trông nặng; đậm +40% mực |
| Quicksand | đạt | đạt | đạt | |
| Comfortaa | đạt | đạt | đạt | đậm khác nhẹ (+30%), thường rất mảnh |
| Baloo 2 | đạt | đạt | đạt | |
| Lora | đạt | đạt | đạt | nghiêng nhẹ |
| Merriweather | đạt | đạt | đạt | |
| Playfair Display | đạt | đạt | đạt | |
| Noto Serif | đạt | đạt | đạt | |
| Patrick Hand | đạt | đạt (nhẹ) | đạt | |
| Mali | đạt | đạt | đạt | |
| Itim | đạt | đạt (nhẹ) | đạt | |
| Dancing Script | đạt | đạt | đạt | nét mảnh, dấu "ữ/ỡ" nhỏ, đọc xa khó |
| Pacifico | đạt | đạt (rất nhẹ) | đạt | |

Giới hạn: nghiêng được xem theo mắt ở ảnh trình chiếu, không đo độ xiên từng phông. Ảnh nghiêng slide B, C chụp trước lần tải lại giữa lượt, slide A chụp sau.

### Ghi chú UI-06
- Thumbnail so với slide: đo trên 200x112, 6 dòng chữ trùng vị trí và bề rộng (lệch tối đa 2 px).
- "Tải cứng" (Ctrl+Shift+R) không thực hiện được bằng công cụ; đã mở lại trang bằng điều hướng, phông có thể đã nằm trong bộ nhớ đệm. Phần tải lần đầu không đệm: CHẶN.

### Console từ lúc tải lại
Không có lỗi mới. Mọi lỗi còn trong bộ đệm đều ghi "from an earlier page load" (lỗi vite khi code đang được sửa nóng, canConvert, mảng phụ thuộc useEffect).

### Ghi nhận thêm
- Ctrl+A trên canvas bôi xanh chữ cả trang giao diện, không chọn các phần tử (S3, ngoài kịch bản).
- Shift+bấm chọn nhiều ô chỉ có công cụ căn hàng, không đổi đậm/nghiêng/phông cho cả nhóm.

### Dọn dẹp
Đã xóa các slide TEST, lưu, mở lại: đúng 7 slide gốc và tên, "Đã lưu" (UI-T2T3-don-dep-7-slide). Không bấm "Đánh dấu sẵn sàng".

## Lượt T4a (thanh công cụ chữ, bảng màu, chọn nhiều ô chữ)

Màn 1280x800, khung bên mở, tab "seed". "4 nơi" = slide đang sửa, thumbnail, lưu + tải lại, trình chiếu.

| Lượt | Ca | Kết quả | Ảnh | Ghi chú |
| --- | --- | --- | --- | --- |
| T4a | BUG-04: Montserrat và Comfortaa 64 đậm | PASS | BUG-04-recheck-montserrat*, -comfortaa* | 4 nơi; ngắt giữa các từ, khung cao thêm thành 3 dòng |
| T4a | BUG-04: một Ctrl+Z trả cả phông và chiều cao | PASS | BUG-04-recheck-mot-lan-undo | |
| T4a | Thu hẹp ô bằng tay nắm cạnh | PASS | T4a-thu-hep-o | ngắt theo từ, một Ctrl+Z về "Đã lưu" |
| T4a | Giãn chữ 20, giãn dòng 2 trên ô đã có chữ | PASS | T4a-gian-chu-20, T4a-gian-dong-2-tran-slide | giãn dòng 2 đẩy dòng cuối ra ngoài đáy slide, không cảnh báo (S3) |
| T4a | Chữ hoa, danh sách chấm / số trên ô đã có chữ | PASS | T4a-hoa-va-danh-sach, T4a-danh-so | chữ hoa tiếng Việt đúng dấu |
| T4a | BUG-03 thanh nổi | PASS | BUG-03-recheck-thanh-noi | quan sát: thanh nổi chuyển xuống dưới, không che chữ ô bên |
| T4a | BUG-05 chú thích và tên phông | PASS | BUG-05-recheck-menu-phong | |
| T4a | UI-07 gạch chân + gạch ngang + nghiêng + giãn chữ, 3 dòng, căn giữa và phải | PASS | UI-07-gach-giua*, UI-07-gach-phai | |
| T4a | UI-07 B I U S cùng lúc | PASS | UI-07-BIUS-ca-bon | |
| T4a | Nền màu nhiều dòng: đang gõ so với sau khi gõ, 4 nơi | PASS | UI-hl-01 đến 04 | |
| T4a | Bóng chữ 4 nơi | PASS | UI-shadow-* | bóng khá nặng; chọn bóng thì mất nền (chỉ một hiệu ứng) |
| T4a | Menu Hiệu ứng ở 1280 | FAIL | BUG-06-*, BUG-07-* | BUG-06, BUG-07 |
| T4a | aA + danh sách bật rồi tắt (dấu tiếng Việt, dòng trống) | PASS | UI-aA-01, 02, 03 | trả đúng nguyên văn, "Đã lưu" |
| T4a | UI-09 danh sách khi ô gần 600 ký tự (599) | PASS | UI-09-danh-sach-qua-600 | có thông báo, chữ không đổi |
| T4a | Căn lề bấm 3 lần quay vòng | PASS | UI-09-can-le-quay-vong | |
| T4a | UI-10 giãn, độ mờ | PASS | UI-10-do-mo-* | độ mờ 0% làm chữ biến mất hẳn (ghi nhận) |
| T4a | Chọn 3 ô: B, U, phông, cỡ, căn lề + một Ctrl+Z | PASS | UI-06-nhieu-o-B, UI-06-mot-lan-undo | ô cỡ hiện "28" dù ba ô khác cỡ (S3) |
| T4a | Chọn 3 ô: màu bằng ô màu sẵn | PASS | | một Ctrl+Z |
| T4a | Chọn 3 ô: màu bằng mã #FF8800 + Enter | FAIL | BUG-08-* | cần hai Ctrl+Z |
| T4a | Ctrl+A trên slide / trong ô tìm phông / tên slide | PASS | UI-ctrlA-slide, UI-ctrlA-o-tim-phong | ô tên slide không có ảnh riêng |
| T4a | Đua: chọn phông rồi bấm ngay slide khác | PASS | T4a-race-* | hai lần (Pacifico, Itim): phông được áp vào đúng ô cũ, slide kia không đổi, một Ctrl+Z về "Đã lưu", không có bước undo rỗng |
| T4a | UI-11 mã "#12345", "abc", "#FF8800"; "Màu trong bài" | PASS | UI-11-* | mã sai không áp; viền đỏ chỉ hiện sau khi rời ô, không có chữ báo (S3) |
| T4a | UI-13 sáu kiểu căn theo slide, lên trên cùng, xuống dưới cùng | PASS | UI-13-* | "Lên lớp trên", "Xuống lớp dưới": chưa chạy. "Căn phần tử" có khoảng trống lạ giữa hàng nút |
| T4a | Thanh công cụ 1 ô và nhiều ô ở 1280 | PASS | T4a-tong-hop, UI-ctrlA-slide | một hàng, không bị cắt; riêng menu Hiệu ứng xem BUG-06/07 |
| T4a | UI-08 phím tắt B/I/U/S, UI-14 | CHẶN | | thuộc T4b/T4c, chưa làm |

Ảnh cho chủ dự án: T4a-tong-hop.jpg.

Console: mọi lỗi trong bộ đệm (53) đều ghi "from an earlier page load"; không có lỗi mới từ lần tải lại cuối. Các lần tải lại trước đó trong lượt chỉ được kiểm ở cuối, cùng kết quả.

Dọn dẹp: xóa các slide TEST, lưu, mở lại: 7 slide gốc đúng tên, "Đã lưu", phiên bản 26, "Chưa sẵn sàng". Không bấm "Đánh dấu sẵn sàng". Ảnh: T4a-99-7slide-sau-don.

## Lượt T4b (thanh công cụ ảnh và hình, cắt ảnh; kiểm lại BUG-06/07/08)

1280x800, tab "seed", chuột/phím thật. JavaScript chỉ để đọc.

| Lượt | Ca | Kết quả | Ảnh | Ghi chú |
|---|---|---|---|---|
| T4b | BUG-06 menu Hiệu ứng ở thanh thu gọn | PASS | BUG-06-da-sua | có chữ Không/Bóng/Nền màu |
| T4b | BUG-07 bảng nền màu trong cửa sổ | PASS | BUG-07-da-sua | đo 1015-1272 trên 1280, đáy 481 |
| T4b | BUG-08 mã hex cho 3 ô, một Ctrl+Z | PASS | BUG-08-ap-mau-hex, BUG-08-da-sua-undo-mot-lan | khi con trỏ còn trong ô mã màu thì Ctrl+Z là của ô nhập; Esc rồi một Ctrl+Z (hoặc một lần nút Hoàn tác) trả cả ba ô |
| T4b | Cỡ chữ khác nhau: ô trống "–", + và − từng ô theo cỡ riêng | PASS | BUG-recheck-tru-*, BUG-recheck-cong-* | + : 28→30, tiêu đề→66; − : 64→62, 28→26 |
| T4b | Phông khác nhau | PASS | BUG-recheck-co-chu-khac-nhau-o-trong | "Nhiều phông". Nút B vẫn sáng khi chỉ một ô đậm (S3) |
| T4b | Mã màu sai báo lỗi | PASS | BUG-recheck-ma-mau-sai-bao-loi | "Mã màu có dạng #RRGGBB" |
| T4b | Chế độ cắt ở thanh thu gọn (khung bên mở) | FAIL | BUG-09-* | BUG-09. Đóng khung bên thì chữ Xong/Hủy hiện đủ (T4b-cat-anh) |
| T4b | Cắt: bốn cạnh, hai góc, kéo ảnh trong khung; ảnh thường | PASS | UI-crop-che-do-cat-thanh-thu-gon | phần giữ lại không dời, không đổi tỉ lệ |
| T4b | Cắt ảnh xoay 30° / lật ngang / lật + xoay | PASS | UI-crop-xoay-*, UI-crop-lat-*, UI-crop-lat-xoay-* | trước và sau "Xong" trùng nhau |
| T4b | Cắt ở 50% và 200% | PASS | UI-crop-50-*, UI-crop-200-* | ở 200% vài tay nắm nằm ngoài khung nhìn |
| T4b | Enter / Xong / bấm ra ngoài áp dụng; Esc hủy | PASS | UI-crop-esc-huy | |
| T4b | Mở lại còn nguyên ảnh; "Bỏ cắt"; một lần cắt = một Ctrl+Z | PASS | UI-crop-mo-lai-con-nguyen-anh, UI-crop-bo-cat | |
| T4b | Ctrl+Z trong khi đang cắt | ghi nhận | UI-crop-ctrl-z-khong-tac-dung | không làm gì, vẫn ở chế độ cắt (S3) |
| T4b | Sau cắt: kéo góc giữ tỉ lệ; nhân đôi; menu Sao chép + Dán | PASS | UI-sau-cat-* | |
| T4b | Sau cắt: Ctrl+C / Ctrl+V bằng bàn phím | CHẶN | | công cụ tự động có lẽ không phát sự kiện dán thật |
| T4b | Sau cắt: thay ảnh (mất phần cắt, ảnh mới không méo) | CHẶN | UI-thay-anh-thu-vien-bi-khoa | chỉ có tải tệp mới (bị cấm) và "Ảnh trong thư viện hướng dẫn" bị khóa, không giải thích; menu còn chữ "Choose file / No file chosen" (S3) |
| T4b | Kéo tay nắm CẠNH của ảnh chưa cắt | FAIL | BUG-10-keo-canh-ben-meo-anh | BUG-10 |
| T4b | UI-12 bo góc, viền, lật, độ trong + cắt: ảnh chụp và ảnh hướng dẫn, 4 nơi | PASS | UI-12-* | Khoanh tròn thêm elip đỏ. Phần "thay ảnh" của UI-12: CHẶN (xem trên) |
| T4b | Hình: chữ nhật, elip, tam giác, sao, đường thẳng, mũi tên; 4 nơi | PASS | UI-hinh-* | chỉ chữ nhật có bo góc; đường/mũi tên chỉ màu, độ dày, độ trong, Vị trí; độ dày >24 tự về 24 |
| T4b | UI-13 lên một lớp / xuống một lớp (menu Vị trí) | PASS | UI-08-len-mot-lop, UI-08-xuong-mot-lop, UI-08-lop-danh-sach | |
| T4b | Thanh công cụ một hàng, menu thanh trên hiện đủ, vật ở mép phải/dưới | PASS | | menu mở từ thanh trên không bị cắt |
| T4b | Menu "…" và chuột phải của vật ở gần đáy | FAIL | BUG-11-* | BUG-11; vật giữa trang thì đủ (UI-09-menu-ba-cham-giua-trang-day-du) |
| T4b | Console từ lần tải lại | PASS | | mọi lỗi còn trong bộ đệm ghi "from an earlier page load" (lỗi HMR lúc đang sửa mã) |

Ghi nhận thêm (S3): menu "Cắt" (cắt vào bộ nhớ tạm) trùng tên với nút "Cắt" ảnh.

Ảnh cho chủ dự án: T4b-cat-anh.jpg (chụp với khung bên đóng).

Dọn dẹp: xóa slide TEST, lưu; các slide thử thêm sau đó không lưu và đã "Bỏ" bản nháp khôi phục. Tải lại: 7 slide gốc, "Đã lưu", phiên bản 30, "Chưa sẵn sàng". Không bấm "Đánh dấu sẵn sàng". Ảnh: T4b-99-*.

## Lượt T4c

Tab "seed", 1280x800 trừ khi ghi khác. Tải lại trước khi thử.

| Lượt | Ca | Kết quả | Ảnh | Ghi chú |
|---|---|---|---|---|
| T4c | BUG-09 chữ Xong/Hủy, Bỏ cắt (panel mở) | PASS | t4c-bug09-* | Panel đóng đã đúng từ T4b |
| T4c | BUG-10 ảnh 4 tay cầm góc; hình/chữ còn tay cầm cạnh | PASS | t4c-bug10-* | Shift+kéo: CHẶN (công cụ không giữ được Shift khi kéo) |
| T4c | BUG-11 menu "…", chuột phải: đáy, góc phải dưới, cao 600; menu dải slide | PASS | t4c-bug11-* | Dải slide thử ở cao 800 và 600 |
| T4c | Nhiều chữ / một chữ, rộng 1024/1280/1440, panel mở và đóng | PASS | t4c-rong-1024-mo-nhieu, t4c-rong-1280-dong-chu | Đo: không tràn, không nút bị đè |
| T4c | Ảnh đã cắt / hình chữ nhật, 1024/1280/1440, mở và đóng (hcn 1280: chỉ đo chọn hình 1024/1440) | PASS | t4c-rong-1024-*, t4c-rong-1440-mo-anh-cat | Không nút nào vào "⋯". Hcn ở 1280 chưa đo riêng |
| T4c | UI-15 800px | FAIL | t4c-bug12-800-*, t4c-bug14-*, t4c-rong-800-dong-anh | BUG-12, BUG-14. Panel đóng: ảnh và chữ một hàng |
| T4c | Thanh công cụ khi mở khung Ghi chú | FAIL | t4c-bug12-ghi-chu-1280 | BUG-12 |
| T4c | Menu "⋯" và bảng con ở 1024 | FAIL | t4c-bug13-* | BUG-13. Từng mục riêng vẫn chạy |
| T4c | Phím tắt Ctrl+B/I/U, Ctrl+Shift+X: chọn, đang gõ, 3 chữ; ô tên slide, ghi chú | PASS | t4c-phimtat-* | Chữ tiếng Việt và con trỏ giữ nguyên; mỗi phím một bước hoàn tác. Ctrl+U không mở mã nguồn (phím tự động có thể không kích hoạt trình duyệt) |
| T4c | UI-14 cọ chữ → chữ (phông, cỡ, màu, gạch chân, nền màu), đích đã xoay | PASS | t4c-brush-chu-sang-chu-xoay | Giữ nội dung và góc xoay; một Ctrl+Z |
| T4c | Cọ hình → hình (chữ nhật → elip) | PASS | t4c-brush-hinh-sang-hinh | Một Ctrl+Z. Đường thẳng/mũi tên: chưa thử |
| T4c | Cọ ảnh đã cắt + viền → ảnh khác | PASS | t4c-brush-anh-khong-chep-cat | Chép viền, không chép cắt; một Ctrl+Z |
| T4c | Cọ sang loại khác, phần tử khóa | PASS | t4c-brush-khac-loai, t4c-brush-khoa | Có thông báo, không đổi gì |
| T4c | Cọ: Esc, bấm chỗ trống | PASS | t4c-brush-esc, t4c-brush-bam-cho-trong | Bấm chữ sau đó không đổi |
| T4c | Ctrl+Z khi đang cắt (2 lần kéo, bấm 3 lần) | PASS | t4c-ctrlz-cat-thoat | Lùi từng lần kéo rồi thoát |
| T4c | "Ảnh trong thư viện hướng dẫn"; thay ảnh đã cắt | PASS | t4c-thu-vien-bam-duoc, t4c-thay-anh-da-cat | S3: hai ảnh bước khác nhau cùng nhãn "bánh sau" |
| T4c | Lưu → tải lại, trình chiếu | PASS | t4c-luu-khong-thanh-khoi-phuc, t4c-trinh-chieu | "Đã lưu", không có thanh khôi phục |
| T4c | Sửa chưa lưu → tải lại → Khôi phục | PASS | t4c-thanh-khoi-phuc, t4c-khoi-phuc-du-kieu | Phông Montserrat, bỏ gạch chân, ảnh cắt, viền đều về |
| T4c | Lỗi console | PASS | — | Không có lỗi mới; lỗi còn lại đều đánh dấu từ lần tải trước |

Ghi chú S3: tên phông bị cắt ("Be Vietnam...") khi panel mở; Esc khi không chọn gì mở hộp "Về danh sách buổi dạy?".

Dọn dẹp: xóa slide TEST, lưu, tải lại: 7 slide gốc, "Đã lưu", phiên bản 32, "Chưa sẵn sàng". Không bấm "Đánh dấu sẵn sàng". Viewport trả về desktop. Ảnh: t4c-don-*.

## Lượt T5 (tab "seed", 1280x800 nếu không ghi khác)

| Lượt | Ca | Kết quả | Ảnh | Ghi chú |
|---|---|---|---|---|
| T5 | UI-16 kéo hình vào slide đã có nội dung (góc phải dưới, góc trái trên, mép dưới) | PASS | t5-truoc-khi-keo, t5-keo-goc-phai, t5-keo-goc-trai-nen-trong | Đúng 1 widget, nằm trọn trong slide, không đối tượng nào khác đổi; một Ctrl+Z gỡ. Nền cột chữ trong suốt: BUG-18 |
| T5 | Thả rồi bấm ngay slide khác (hình đã tải và chưa tải) | PASS | t5-keo-roi-doi-slide, t5-keo-roi-doi-slide-kq, t5-voi-doi-slide | Hình vào đúng slide đã thả |
| T5 | UI-17 bấm hình trên slide đã có nội dung | PASS | t5-bam-slide-da-co-noi-dung | Thêm đúng 1 slide "Cùng vẽ lính cứu hỏa" ngay sau |
| T5 | UI-18 slide trống bấm "mèo"; bấm đúp nhanh | PASS | T5-huong-dan-ve, t5-meo-slide-trong, t5-doubleclick-mot-slide | Lấp slide trống; bấm đúp 2 lần thử đều ra 1 slide, hoàn tác được. Xem ghi chú S3 về focus |
| T5 | Tìm (có dấu, không dấu, không kết quả), rê chuột xem trước (mèo, xe đạp, thuyền buồm, máy bay, voi, lính cứu hỏa, ô tô) | PASS | t5-guide-panel, t5-tim-linh-cuu-hoa, t5-tim-khong-dau, t5-tim-khong-ket-qua, t5-hover-meo | |
| T5 | "Thành phần": bấm hình chủ đề vẫn chèn ảnh | PASS | t5-thanhphan-chen-anh | |
| T5 | UI-19 hình vẽ ở 4 nơi, widget cỡ thường và dẹt 1000x250 | PASS | t5-widget-det, t5-sau-luu-tai-lai, t5-trinhchieu-det, t5-trinhchieu-buoc10, t5-trinhchieu-phongto | Thumbnail có hình; lưu và tải lại giữ nguyên; Bước tiếp/trước, Xem lại, Phóng to chạy |
| T5 | UI-19 widget nhỏ 360x220, cao 300x600 | FAIL | t5-widget-nho, t5-widget-cao, t5-widget-cao-zoom, t5-trinhchieu-nho, t5-trinhchieu-cao | BUG-16 |
| T5 | UI-19 nút điều khiển khi trình chiếu | FAIL | t5-trinhchieu-nut-mo, t5-trinhchieu-nut-mo-zoom | BUG-15 |
| T5 | Widget câu hỏi, từ mới, clip: thumbnail có nội dung (không còn ô xám); 7 slide block cũ vẫn hiện | PASS | t5-thumb-cauhoi, t5-thumb-tumoi, t5-thumb-clip | |
| T5 | BUG-12 (1280 mở 2 panel: 1 chữ, nhiều chữ, ảnh cắt; 800x800 "Chỉnh sửa") | PASS | t5-bug12-* | "⋯" và "Vị trí" luôn thấy. 1280 với chữ: thanh xuống 2 hàng |
| T5 | BUG-13 (1024x800, nhiều chữ: Giãn cách → Hiệu ứng → Nền màu) | PASS | t5-bug13-1024-* | Mỗi lúc 1 mục, nằm trên mọi thứ, vừa màn hình. Menu dài che luôn nút "⋯"/"Vị trí" khi đang mở |
| T5 | BUG-14 (800x800, ảnh cắt: Chỉnh sửa → ⋯ → Viền) | PASS | t5-bug14-800-vien, t5-bug14-800-cuon, t5-bug14-800-vitri | Cuộn không làm panel lệch (thanh công cụ đứng yên); kéo trên canvas thì panel đóng |
| T5 | Lỗi console | PASS | — | Không có lỗi mới; lỗi còn lại đều "from an earlier page load" |

Ghi chú S3 (không chắc do T5):
- Hoàn tác sau khi thêm slide thì chọn slide 1, không phải slide trước đó.
- Một lần sau bấm đúp, focus nằm ở ô tìm nên Ctrl+Z không ăn (nút hoàn tác vẫn ăn); lần sau không lặp lại.
- Ctrl+A khi focus ở ngoài canvas (vừa bấm thumbnail) bôi đen chữ cả trang thay vì chọn đối tượng.
- Ảnh kéo được ra hẳn ngoài slide và biến mất (Ctrl+Z lấy lại được).

Chưa chạy: app phụ huynh (DrawBlock, code mobile); xoay widget hình vẽ.

Dọn dẹp: xóa 9 slide TEST, lưu, tải lại: 7 slide gốc đúng tên, "Đã lưu", phiên bản 34, "Chưa sẵn sàng", ghi chú slide 1 giữ nguyên. Không bấm "Đánh dấu sẵn sàng" (auto mode đã chặn 1 loạt thao tác có toạ độ rơi vào nút đó; không thao tác nào trong loạt chạy). Viewport trả về desktop. Ảnh: t5-don-dep-7-slide, t5-phien-ban-34.

## Lượt T6 (Mẫu, bộ bài vẽ, xem trước, Hoạt động; kiểm lại BUG-15..19)

Tab "seed", 1280x800 (riêng preview thử thêm 1024x800). Không đăng nhập, không bấm "Đánh dấu sẵn sàng".

| Lượt | Ca | Kết quả | Ảnh | Ghi chú |
|---|---|---|---|---|
| T6 | BUG-15 nút khi trình chiếu (hình vẽ, câu hỏi, từ mới, nút clip) | FAIL | t6-trinhchieu-nut-ro, t6-dap-an-mo, -zoom | Nút đã rõ; đáp án sau khi mở gần như vô hình (BUG-21) |
| T6 | BUG-16 cỡ ~300x600: sửa, thumbnail, lưu+tải lại, trình chiếu | PASS | t6-widget-cao, -tai-lai, -trinhchieu | Cỡ ước theo ảnh chụp |
| T6 | BUG-16 cỡ ~360x220: sửa, thumbnail, lưu+tải lại, trình chiếu | PASS | t6-widget-nho-360, t6-widget-360-tai-lai, -trinhchieu | |
| T6 | BUG-16 cỡ nhỏ nhất ~240x200: sửa, thumbnail, trình chiếu | PASS | t6-widget-min, -trinhchieu | Chưa thử riêng lưu+tải lại ở cỡ này. Nút ‹ › rất nhỏ khi chiếu lớp |
| T6 | BUG-18 nền widget đè lên chữ và ảnh (slide đang sửa) | PASS | t6-widget-de-len-chu, t6-cat-anh | Chưa thử đè khi trình chiếu |
| T6 | BUG-19 zoom 150%; ⋯, danh sách font, chuột phải, cắt ảnh | PASS | t6-zoom150, t6-menu-ba-cham, t6-danh-sach-font, t6-menu-chuot-phai, t6-cat-anh | Menu thử ở mức vừa khung; chỉ cửa sổ 1280 |
| T6 | BUG-17 thông báo widget luôn nằm trên (Vị trí → Lên trên cùng) | PASS | t6-thong-bao-luon-tren | Chưa thử kéo lớp; thông báo không tự tắt (BUG-25) |
| T6 | Hoàn tác sau khi thêm slide | PASS | t6-them-slide, t6-hoan-tac-them-slide | Chọn lại slide trước đó |
| T6 | Ctrl+A ngay sau khi bấm dải slide | PASS | t6-ctrl-a | |
| T6 | UI-20 ba kệ, mũi tên chuột/phím, cuộn ngang, cuộn dọc, Xem tất cả và quay lại, tìm "meo" | PASS | t6-mau-ba-ke, t6-ke-*, t6-cuon-doc, t6-xem-tat-ca, t6-quay-lai, t6-tim-meo | |
| T6 | UI-20 Shift + bánh xe | CHẶN | — | Không giả lập được; chỉ thử cuộn ngang |
| T6 | UI-21 Dùng cả bài (mèo 3-4): đếm 15, 7→22, một Ctrl+Z, lần hai vẫn 22, lưu+tải lại | PASS | t6-bo-ve-* | Brief ghi máy bay, lượt này dùng mèo |
| T6 | UI-21 an toàn: chỉ thêm slide mở đầu, đặt slide riêng tên "Ôn lại", rồi Dùng cả bài | FAIL | t6-antoan-* | BUG-20. Một Ctrl+Z lấy lại đủ; không lưu lúc đang mất |
| T6 | Chọn lẻ slide 2 và 4 (bộ vẽ; bài mẫu) | PASS | t6-chon-le-*, t6-bai-mau-* | Đúng thứ tự, sau slide hiện tại |
| T6 | UI-22 xem trước: chủ thể, bài mẫu, bố cục, ảnh, hoạt động; Esc; lướt nhanh; cuộn; 1024; bấm và kéo | PASS | T6-mau-xem-truoc, t6-preview-*, t6-esc-dong-preview, t6-luot-nhanh, t6-keo-sau-preview | Lướt 7 thẻ (brief: 10). Preview hoạt động chỉ là ảnh chủ thể |
| T6 | UI-22 preview tắt đúng lúc ĐANG kéo | CHẶN | — | Không chụp được giữa thao tác kéo; sau khi thả thì không còn preview |
| T6 | UI-23 Câu hỏi (mèo, 6 câu), Từ mới (máy bay, 7 từ): bấm và kéo, không bị cắt; chủ thể thiếu video bị mờ | PASS | T6-hoat-dong, t6-tumoi-*, t6-video-mo-chu-de | |
| T6 | UI-23 Video vẽ mẫu (cá) | FAIL | t6-video-ca, t6-clip-bi-cat | BUG-22, BUG-23 |
| T6 | UI-24 "Học liệu", "Bộ slide theo chủ đề", "Slide chữ cổ điển" ở cả 5 tab | PASS | — | Đọc chữ trong trang (chỉ đọc) |
| T6 | Chữ trên màn hình cho giáo viên | PASS | — | Không thấy tiếng Anh; "Video vẽ mẫu" sai nghĩa (BUG-23) |
| T6 | Lỗi console từ khi tải lại | PASS | — | Chỉ còn lỗi "from an earlier page load" |

Ghi nhận thêm (không tính lỗi): nút "Thêm N slide đã chọn" nằm tận cuối danh sách dài; ở 1024 mũi tên của kệ đè lên ảnh thẻ.

Dọn dẹp: xóa các slide TEST, lưu, tải lại: 7 slide gốc đúng tên, "Đã lưu", phiên bản 40, "Chưa sẵn sàng", ghi chú slide 1 giữ nguyên. Viewport trả về desktop. Ảnh: t6-don-dep-7-slide, t6-phien-ban-40.

## Lượt cuối T7

Tab "seed", 1280x800 (trừ UI-15), chuột/phím thật, JavaScript chỉ để đọc. Ảnh có tiền tố `t7-`. Cả 29 ca chạy lại trong lượt này.
Tổng: **26 PASS · 2 FAIL (UI-18, UI-23) · 1 CHẶN (UI-27)**.

### Phần A (kiểm lại lỗi)

| Mục | Kết quả | Bằng chứng |
|---|---|---|
| BUG-20a (ca cũ: slide gốc + slide riêng) | PASS | 9→24, không mất slide nào, bộ mới chèn sau slide đang chọn, một Ctrl+Z về 9 (t7-A-bug20a-*) |
| BUG-20b (bộ đủ, chèn một slide riêng vào giữa) | PASS | 23→38, không mất gì, một Ctrl+Z về 23 (t7-A-bug20b-*) |
| BUG-20c (bộ đủ, chưa sửa) | PASS | 22 giữ 22, chỉ bộ cũ bị thay, slide gốc còn đủ (t7-A-bug20c-*). Ở ca này chưa kiểm riêng Ctrl+Z; UI-21 có kiểm |
| Mũi tên kệ ở đầu/cuối | PASS | ẩn đúng (t7-A-mui-ten-dau, -cuoi) |
| Nút ‹ › widget nhỏ khi chiếu | PASS | nút ~54px, bấm được; ký tự mũi tên rất bé (BUG-31) (t7-ui19-nut-mui-ten) |
| Đáp án đọc được | PASS | chữ đậm rõ (t7-ui23-BUG30-cau6-mat); nhưng câu cuối bị khuất, xem BUG-30 |
| Clip trọn khi phát | PASS | t7-ui23-clip-tron, -clip-dang-phat |
| Thông báo tự tắt | PASS | dải "Đã thêm …" mất sau vài giây |
| BUG-15 phần còn lại | PASS | nút trong trình chiếu nhìn rõ (t7-ui19-trinhchieu) |

### Phần B

| Ca | Kết quả | Bằng chứng / phần chưa chạy |
|---|---|---|
| UI-01 nghiêng | PASS | Lora đúng ở 4 nơi (t7-ui01-*) |
| UI-02 sửa chữ nghiêng | PASS | t7-ui02-* |
| UI-03 tên slide | PASS | đủ các ca tên; thanh trên không có ô tên (t7-ui03-*) |
| UI-04 menu phông | PASS | t7-ui04-menu, -hover |
| UI-05 tất cả phông | PASS | 18 phông, thường/đậm/nghiêng, không ô vuông (t7-ui05-*) |
| UI-06 giữ phông | PASS | Pacifico + Lora đúng sau tải lại, thumbnail, trình chiếu (t7-ui06-*) |
| UI-07 B/I/U/S | PASS | 4 nơi (t7-ui07-*) |
| UI-08 phím tắt | PASS | khi chọn ô và khi đang gõ; một lần Ctrl+B đầu không ăn, không lặp lại được (t7-ui08) |
| UI-09 aA/căn/danh sách/600 ký tự | PASS | 4 nơi; quá 600 ký tự bị cắt im lặng (BUG-32) |
| UI-10 giãn cách/độ trong/hiệu ứng | PASS | bóng và nền đúng 4 nơi (t7-ui10-*) |
| UI-11 màu | PASS | chưa chạy: hộp chọn màu của hệ điều hành ("Màu khác") |
| UI-12 ảnh | PASS | cắt, lật, bo góc, viền, độ trong, khoanh tròn, thay ảnh, 4 nơi (t7-ui12-*) |
| UI-13 thứ tự/căn | PASS | lên/xuống cùng, lên/xuống một lớp, 6 kiểu căn (t7-ui13*). Chưa bấm tab "Lớp" |
| UI-14 chép kiểu | PASS | t7-ui14 |
| UI-15 cửa sổ hẹp | PASS | 1280/1024/800 không tràn; ở 800 bảng "Chỉnh sửa" xếp 2 hàng. Chưa mở từng bảng con trong "⋯" ở 800 (t7-ui15-*) |
| UI-16 kéo hướng dẫn vẽ | PASS | một widget gần chỗ thả, số slide giữ nguyên, một Ctrl+Z (t7-ui16-*) |
| UI-17 bấm khi slide có nội dung | PASS | +1 slide ngay sau, tiêu đề + widget, không đè, một Ctrl+Z (t7-ui17-*) |
| UI-18 slide trắng + nhấp đúp | PASS (lượt ngắn; trước FAIL) | bấm đơn điền vào slide trắng, nhấp đúp chỉ thêm một (t8-ui18-*, t8-BUG29-*) |
| UI-19 widget vẽ | PASS | chuyển/thu/phóng, Bước tiếp đến 10/10, Bước trước, Xem lại, Phóng to; 4 nơi (t7-ui19-*) |
| UI-20 cuộn ngang | PASS | mũi tên, cuộn ngang, lăn dọc cuộn panel, Xem tất cả/Quay lại. **Chưa chạy được: Shift+lăn** (công cụ không gửi phím Shift kèm lăn) |
| UI-21 Dùng cả bài 2 lần | PASS | báo trước khi thay; 9→23→23; mỗi Ctrl+Z lùi một lần, về 9 (t7-ui21-*) |
| UI-22 preview | PASS | chủ thể, bài mẫu, bố cục, ảnh, hoạt động, thẻ sát đáy, rê nhanh, kéo khi đang preview (t7-ui22-*) |
| UI-23 Câu hỏi/Từ mới/Video | PASS (lượt ngắn; trước FAIL) | câu hỏi mèo, từ mới máy bay, clip cá phát khi chiếu; đáp án mở hết vẫn đọc được (t8-BUG30-*, t8-ui23-video-chieu) |
| UI-24 mục đã bỏ | PASS | không còn ở các tab (t7-ui24-*) |
| UI-25 hoàn tác | PASS | 10 thao tác, Ctrl+Z x10 về "Đã lưu" 12 slide, Ctrl+Y x10 khôi phục đúng (t7-ui25-*) |
| UI-26 bài cũ | PASS | bài 7 slide và bài thứ hai "Buổi vẽ con mèo (thử)" 24 slide đều mở "Đã lưu"; bài thứ hai chỉ mở và chiếu slide 1, không sửa/lưu (t7-ui26-*) |
| UI-27 mất mạng | PASS (lượt ngắn; trước CHẶN) | giả lập bằng cách thay window.fetch trong trang, đã trả lại; không đụng server (t8-ui27-*) |
| UI-28 console | PASS | tải mới không có lỗi mới; lỗi còn trong console đều ghi "from an earlier page load" (HMR lúc đang sửa code) |
| UI-29 bài "Vẽ con mèo" 5 slide | PASS | tiêu đề, ảnh khoanh tròn, hướng dẫn vẽ, câu hỏi, kết; chiếu đủ 5 (t7-ui29-*) |

### Chỗ cô giáo phải dừng lại nghĩ (UI-29, chưa tính là lỗi)
1. "Thêm tiêu đề" đặt chữ "Gõ nội dung" nhưng chưa vào chế độ gõ, phải nhấp đúp.
2. "Khoanh tròn" đặt vòng nhỏ giữa ảnh, phải tự kéo và chỉnh cỡ.
3. Không có bố cục "Kết thúc"; phải dùng "Mở đầu" rồi sửa chữ.
4. Bấm một bố cục khi đang ở slide trắng thì thêm slide mới, slide trắng còn lại (hướng dẫn vẽ và hoạt động thì điền vào slide trắng).
5. Slide câu hỏi/từ mới/video đều tên "Trang tự do".
6. Phím Delete không xóa slide đang chọn ở dải dưới, phải "⋯ → Xóa".
7. Slide kiểu cũ của bài thứ hai: trình chiếu (nền tối, ảnh lệch trái) khác hẳn lúc soạn (thẻ trắng).

### Trạng thái để lại
Bài "Buổi vẽ chú cá nhỏ": đúng 7 slide gốc (Vẽ con cá, Quan sát, Bước 1: Vẽ thân, Bước 2: Gắn đuôi, Bước 3: Thêm mặt và vây, Tô màu, Cùng ôn lại), "Đã lưu", "Chưa sẵn sàng" (phiên bản 51), ghi chú slide 1 không đổi. Không bấm "Đánh dấu sẵn sàng". Đã bỏ giả lập kích thước cửa sổ; vẫn đăng nhập.

## Lượt ngắn sau T7 (bản sửa IMPL_T7)

Tab "seed", 1280x800, tải lại trước khi thử, không gặp trang đăng nhập. Chuột/phím thật; JavaScript chỉ đọc, trừ UI-27 (thay window.fetch rồi trả lại). Ảnh tiền tố `t8-`.
Bảng Phần B ở trên đã cập nhật UI-18, UI-23, UI-27: **29 PASS · 0 FAIL · 0 CHẶN** (các ca không nằm trong lượt ngắn giữ kết quả T7).

| Mục | Kết quả | Ghi nhận |
|---|---|---|
| BUG-28 | PASS | thông báo (thêm và thay bộ) nhắc nút "Lưu". Tooltip nút vẫn là "Lưu bản nháp mới" (t8-BUG28-*) |
| BUG-29 | PASS | nhấp đúp mèo, xe đạp, cá, ở Thành phần, Hoạt động (câu hỏi, video), bố cục, bài mẫu, chủ thể máy bay: không lần nào thêm slide thừa. Nhấp đúp thẻ Bài mẫu: lần hai rơi vào ô tích slide 1 của màn hình bộ (S3, chưa lập lỗi) |
| BUG-30 | PASS | mèo 6 câu, công an 6 câu mở hết đáp án đều thấy; từ mới máy bay/ô tô 7 từ đủ. Khung thu nhỏ: cuộn được khi chiếu tới câu 6, khi soạn thấy thanh cuộn nhưng không cuộn được. Chữ đáp án nhỏ nhưng đọc được |
| BUG-31 | PASS | ký tự ‹ › rõ, bấm được (t8-BUG31-*) |
| BUG-32 | FAIL một phần | gõ thêm phím khi đã đủ 600: có thông báo. Đưa hơn 600 ký tự vào một lần (602): cắt còn 600, không báo. Dán: chưa chạy (công cụ không dán được) |
| UI-18 | PASS | xem bảng |
| UI-23 | PASS | xem bảng |
| "Thêm tiêu đề" bấm và kéo | PASS | gõ được ngay, tiếng Việt đúng. Esc khi chưa gõ để lại ô "Gõ nội dung"; kéo sát mép trái thì chữ lòi một phần ra ngoài. Hoàn tác thừa một bước (BUG-33) |
| Bố cục | PASS | slide trắng được điền; slide có nội dung thì thêm một slide |
| Tên slide | PASS | "Cùng vẽ …", "Câu hỏi: …", "Video: cá", "Từ mới: ô tô"; slide cô tự đặt tên giữ tên |
| Delete trên dải | PASS | xóa một slide, một Ctrl+Z về. Không xóa khi đang gõ ô chữ, tên slide, ghi chú, tìm kiếm; đang chọn phần tử thì xóa phần tử; slide cuối không xóa được |
| Thông báo | PASS | nằm góc dưới trái vùng soạn, không che thanh công cụ, zoom, thẻ trong bảng; tự mất |
| UI-27 | PASS | app dùng window.fetch. Lưu: "Dịch vụ tạm thời chưa sẵn sàng. Hãy thử lại sau.", vẫn "Chưa lưu", slide còn đủ. Thêm hình chưa tải: "Chưa tải được hình vẽ. Hãy thử lại.", không để lại gì. Trả fetch: Lưu được |
| BUG-19 (zoom 150%) | PASS | widget bị cắt theo vùng soạn, không đè lên bảng |
| BUG-16 (widget cao) | PASS | khoảng 310x540, soạn và chiếu đều thấy hình và "Bước tiếp" |
| UI-01 | PASS | nghiêng với Be Vietnam Pro; phông khác không chạy lại |
| UI-07 | PASS | B/I/U/S cùng lúc, một dòng, phông mặc định; hoàn tác/làm lại đúng |
| UI-12 | PASS | cắt, Esc hủy cắt, lật, bo góc, viền đỏ, độ trong 50%, khoanh tròn, "Thay ảnh" từ thư viện. Không kiểm lại 4 nơi |
| UI-16 | PASS | kéo một widget, một Ctrl+Z |
| UI-21 | PASS | thay bộ giữ nguyên các slide khác |
| UI-25 | PASS | Ctrl+Z x10 rồi Ctrl+Y x10 khôi phục đúng |
| UI-26 | PASS | bài 7 slide tải lại "Đã lưu", nút Lưu mờ; bài mèo 24 slide mở "Đã lưu", không sửa/lưu |
| Console | PASS | chỉ còn lỗi HMR ghi "from an earlier page load" |

Trong "Chỗ cô giáo phải dừng lại nghĩ": mục 1, 4, 5, 6 đã hết.

Trạng thái để lại: 7 slide gốc đúng tên, đã lưu (bản nháp phiên bản 53), "Chưa sẵn sàng", ghi chú slide 1 giữ nguyên; viewport trả về desktop.
