# Lỗi

Lượt T1-1: không có lỗi S1 hoặc S2.

BUG-01 · S3 (nghi ngờ, cần xem lại ở UI-05) · UI-01 · lượt 1
Bước: chữ "Bé vẽ cá ẵm ộ", font Có chân, nghiêng, đậm; trình chiếu.
Mong đợi: các chữ cùng một kiểu nét.
Thực tế: "ẽ", "ẵ", "ộ" trông khác nét so với chữ bên cạnh (có thể font dự phòng cho dấu tiếng Việt).
Nơi sai: slide / tải lại / trình chiếu
Ảnh: UI-01-trinhchieu-cochan-can-canh.png

BUG-02 · S3 · UI-03 · lượt 1
Bước: đổi tên slide thành toàn dấu cách, Enter.
Mong đợi: giữ tên đang có.
Thực tế: tên cũ ("TEST con cá vàng ...") mất, trở về "Trang tự do", không báo gì. Ctrl+Z chưa thử.
Ảnh: UI-03-toan-dau-cach.jpg

BUG-03 · S3 · quan sát ngoài kịch bản (có thể có từ trước) · lượt 1
Bước: hai ô chữ gần nhau, chọn một ô.
Thực tế: thanh nổi (sao chép / khóa / xóa) che mất chữ của ô bên cạnh.
Ảnh: UI-02-sau-esc.jpg

## Lượt T2-3

BUG-01 · ĐÓNG (kiểm lại lượt T2-3) · "Bé vẽ cá ẵm ộ" bằng Noto Serif, đậm + nghiêng, lưu, trình chiếu: "ẽ", "ẵ", "ộ" cùng kiểu nét. Phông "Có chân" cũ không còn trong menu nên không lặp lại đúng điều kiện cũ. Ảnh: BUG-01-recheck-noto-serif-dam-nghieng.jpg

BUG-02 · ĐÓNG (kiểm lại lượt T2-3) · Đổi tên slide thành 5 dấu cách, Enter: tên cũ giữ nguyên ("TEST font 1", "TEST B"), trạng thái vẫn "Đã lưu". 2/2. Ảnh: BUG-02-recheck-go-khoang-trang.jpg, BUG-02-recheck-ten-giu-nguyen.jpg

BUG-04 · S2 · UI-05 / đổi phông · lượt T2-3
Bước: thêm tiêu đề cỡ 64, đậm, gõ "Ấ ệ ữ Ẵ ỡ đ Bé học vẽ cho mẹ xem nào các bạn" (Be Vietnam Pro, 2 dòng, xuống dòng đúng giữa các từ). Đổi phông sang Montserrat hoặc Comfortaa, không sửa chữ.
Mong đợi: xuống dòng theo từ, khung cao thêm nếu cần.
Thực tế: từ "cho" bị cắt giữa chữ: "vẽ c / ho mẹ" (Montserrat), "vẽ ch / o mẹ" (Comfortaa). Không mất chữ.
Nơi sai: slide / thumbnail / lưu + tải lại / trình chiếu (cả 4).
Ghi thêm: chỉ cần đôi bấm vào ô rồi Esc (không gõ gì) thì chữ xuống dòng lại đúng, 3 dòng ("vẽ / cho mẹ xem nào các / bạn"), khung cao thêm và bài thành "Chưa lưu". Suy đoán (chưa đọc code): ngắt dòng được tính bằng số đo của phông trước khi phông mới tải xong và không tính lại.
Ảnh: BUG-04-montserrat-cat-chu.jpg, BUG-04-comfortaa-cat-chu.jpg, BUG-04-mo-lai-van-cat.jpg, BUG-04-trinh-chieu.jpg, BUG-04-sua-chu-thi-xuong-dong-dung.jpg
Lặp lại được: Montserrat 1/1, Comfortaa 1/1.

BUG-05 · S3 · UI-04 · lượt T2-3
Thực tế: chú thích "Phông chữ" đè lên ô tìm kiếm khi menu vừa mở; nút phông cắt cụt tên ("Be Vietna...", "Comfort...", "Montserr..."), cô giáo không đọc được tên đầy đủ trên thanh công cụ. Menu che khoảng 40-60% bên trái ô chữ đang chọn khi xem trước.
Ảnh: UI-04-menu.jpg, UI-04-xem-truoc-mali.jpg

Ghi nhận (chưa kết luận là lỗi): Montserrat và Comfortaa bản thường trông rất mảnh trên slide, khó đọc khi chiếu; Lexend bản thường trông gần như đậm (đậm vẫn đậm hơn, khoảng +40% mực).

## Lượt T4a

BUG-03 · ĐÓNG (quan sát) · thanh nổi đặt phía dưới, không che chữ ô bên. Ảnh: BUG-03-recheck-thanh-noi

BUG-04 · ĐÓNG · Montserrat, Comfortaa ngắt theo từ, khung cao thêm, đúng 4 nơi, một Ctrl+Z. Ảnh: BUG-04-recheck-*

BUG-05 · ĐÓNG · chú thích không còn đè ô tìm; nút phông hiện đủ tên đã thử. Ảnh: BUG-05-recheck-menu-phong

BUG-06 · S2 · UI-07/10 hiệu ứng chữ · lượt T4a
Bước: 1280x800, khung bên mở, thanh công cụ ở dạng thu gọn, bấm "Hiệu ứng".
Mong đợi: ba lựa chọn có chữ "Không / Bóng / Nền màu".
Thực tế: ba ô vuông trống, chỉ ô đang chọn có nền tím nhạt; không biết bấm cái nào.
Nguyên nhân nhìn thấy trong CSS của trang: quy tắc .ed-canvas-bar--compact .ed-canvas-bar__txt { display: none } ẩn cả chữ trong menu. Khi thanh ở dạng "full" (đóng rồi mở lại trang/khung rộng hơn) chữ hiện bình thường.
Ảnh: BUG-06-menu-hieu-ung-o-trong, BUG-06-doi-chung-menu-co-chu-khi-khong-thu-gon

BUG-07 · S3 · menu Hiệu ứng · lượt T4a
Bước: mở "Hiệu ứng", bấm "Nền màu".
Thực tế: bảng màu nở ra ngoài mép phải cửa sổ (đo được left 1065, right 1322 trên 1280), "Màu trong bài" bị cắt. Đóng mở lại thì nằm gọn.
Ảnh: BUG-07-bang-nen-tran-mep-phai

BUG-08 · S3 · UI-06/11 · lượt T4a
Bước: chọn 3 ô chữ, mở màu chữ, gõ #FF8800, Enter, bấm Ctrl+Z một lần.
Mong đợi: cả ba ô về màu cũ.
Thực tế: không thấy gì đổi; lần Ctrl+Z thứ hai mới về (có một bước undo rỗng). Chọn ô màu sẵn thì một lần là đủ.
Ảnh: BUG-08-hex-ap-dung, BUG-08-undo-lan-1-van-cam, BUG-08-undo-lan-2-moi-ve
Lặp lại được: 2/2.

## Lượt T4b
BUG-06, BUG-07, BUG-08: đã kiểm lại, ĐÓNG.

BUG-09 · S2 · UI-12 cắt ảnh · lượt T4b
Bước: 1280x800, khung bên mở (thanh công cụ thu gọn), chọn ảnh, bấm "Cắt".
Mong đợi: thấy nút "Xong" và "Hủy"; sau khi cắt thấy nút "Bỏ cắt".
Thực tế: hai nút trắng trơn không chữ, không biểu tượng; "Bỏ cắt" là một khoảng trống. Đo: chữ trong .ed-canvas-bar__txt bị display:none, nút không có svg.
Nơi sai: slide đang soạn. Đóng khung bên thì chữ hiện.
Ảnh: BUG-09-thanh-cat-hai-nut-trong, BUG-09-nut-bo-cat-trong
Lặp lại được: mọi lần thử.

BUG-10 · S2 · UI-12 co giãn ảnh · lượt T4b
Bước: thêm ảnh mèo (chưa cắt), kéo tay nắm ở cạnh bên.
Mong đợi: ảnh giữ tỉ lệ (hoặc cạnh bên dùng để cắt).
Thực tế: ảnh bị kéo méo. Ctrl+Z trả lại. Kéo góc thì giữ tỉ lệ.
Nơi sai: slide đang soạn (chưa kiểm 3 nơi còn lại với ảnh méo).
Ảnh: BUG-10-keo-canh-ben-meo-anh
Lặp lại được: 1/1.

BUG-11 · S2 · UI-09 menu của đối tượng · lượt T4b
Bước: kéo một hình xuống góc dưới phải, bấm "…" trên thanh nổi (hoặc bấm chuột phải).
Mong đợi: thấy và bấm được mọi mục.
Thực tế: menu chui xuống dưới dải slide. Menu "…": mất "Dán kiểu", "Lên lớp trên", "Xuống lớp dưới", "Căn giữa trang". Chuột phải: mất "Xóa", "Khóa". Menu không cuộn, không lật lên trên.
Nơi sai: slide đang soạn.
Ảnh: BUG-11-menu-ba-cham-bi-che, BUG-11-menu-chuot-phai-bi-che
Lặp lại được: "…" 2/2, chuột phải 1/1.

## Lượt T4c

Kiểm lại: BUG-09 ĐÓNG, BUG-10 ĐÓNG (chưa thử Shift+kéo), BUG-11 ĐÓNG.

BUG-12 · S2 · UI-15 thanh công cụ hẹp · lượt T4c
Bước: (a) 1280x800, mở khung bên trái và khung "Ghi chú và bản dạy", chọn nhiều ô chữ. (b) 800x800, mở khung bên trái, chọn 1 ô chữ, bấm "Chỉnh sửa".
Mong đợi: một hàng, không tràn, nút dư nằm trong "⋯" và bấm được.
Thực tế: thanh rộng hơn cột (a: 490/445px; b: 479/431px), không cuộn. (a) "⋯" bị nút "Vị trí" đè; (b) nút S bị cắt nửa, "⋯" mất hẳn ngoài mép. Không tới được aA, căn lề, danh sách, giãn cách, hiệu ứng, độ trong, sao chép kiểu.
Nơi sai: slide đang sửa (thanh công cụ).
Ảnh: t4c-bug12-ghi-chu-1280, t4c-bug12-zoom, t4c-bug12-800-panel-mo
Lặp lại được: có.

BUG-13 · S2 · UI-15 menu "⋯" của thanh công cụ · lượt T4c
Bước: 1024x800, mở khung bên, chọn nhiều ô chữ, "⋯", mở Giãn cách rồi Hiệu ứng (hoặc bảng Nền màu), cuộn xuống hết.
Mong đợi: mọi mục và bảng con nhìn thấy, bấm được.
Thực tế: menu chui xuống dưới dải slide/chân trang. "Độ trong" và "Căn phần tử" (y 705–779) bị che, cuộn hết vẫn không hiện; phần dưới bảng màu và ô "Màu khác" bị che; bảng con "Căn phần tử" bị cắt. Đóng rồi mở lại "⋯", mỗi lần mở một mục thì dùng được.
Nơi sai: slide đang sửa (menu).
Ảnh: t4c-bug13-bang-mau-bi-che, t4c-bug13-can-phan-tu-bi-che
Lặp lại được: có.

BUG-14 · S2 · UI-15 menu "⋯" ở cửa sổ hẹp · lượt T4c
Bước: 800x800, mở khung bên, chọn ảnh đã cắt, "Chỉnh sửa", "⋯", rồi "Viền".
Mong đợi: menu và bảng Viền hiện đủ.
Thực tế: menu và bảng Viền chui xuống dưới khung bên: mất biểu tượng và đầu chữ ("oanh tròn"), mất phần trái bảng màu (gồm ô "Độ dày" một phần).
Nơi sai: slide đang sửa (menu).
Ảnh: t4c-bug14-800-menu-duoi-panel, t4c-bug14-800-vien-duoi-panel
Lặp lại được: thấy 1 lần, không thử lại.

## Lượt T5

Kiểm lại: BUG-12, BUG-13, BUG-14 đã hết (ảnh t5-bug12-*, t5-bug13-*, t5-bug14-*).

BUG-15 · S2 · UI-19 trình chiếu hướng dẫn vẽ · lượt T5
- Bước: mở slide có widget hình vẽ → Trình chiếu.
- Mong đợi: thấy "Bước trước", "Xem lại nét vẽ", "Phóng to hình", chấm bước.
- Thực tế: gần như vô hình (chữ rgb(251,247,255), nền trong, viền mờ trên slide trắng); chỉ thấy "Bước tiếp" và chấm đang chọn. Vẫn bấm được.
- Nơi sai: trình chiếu. Ảnh: t5-trinhchieu-nut-mo, -zoom. Lặp lại được: có, mọi cỡ.

BUG-16 · S2 · UI-19 widget cao/nhỏ · lượt T5
- Bước: kéo tay nắm cạnh cho widget ~300x600, rồi thử ~360x220.
- Mong đợi: hình vẽ đủ, đủ lớn, có nút "Bước tiếp".
- Thực tế: 300x600 vẫn xếp ngang, ô vẽ rất nhỏ và bị cắt mép trái. 360x220: hình đủ nhưng "Bước tiếp" khuất, phải cuộn cột rất hẹp. Cỡ 1000x250 ổn.
- Nơi sai: slide đang sửa, trình chiếu. Ảnh: t5-widget-cao, -cao-zoom, t5-trinhchieu-cao, t5-widget-nho, t5-trinhchieu-nho. Lặp lại được: có.

BUG-17 · S2 · thứ tự lớp widget · lượt T5 (có thể là thiết kế overlay có từ trước)
- Bước: trên slide có hình vẽ, thêm chữ rồi kéo đè lên widget; Vị trí → Lên trên cùng; Trình chiếu.
- Mong đợi: chữ nằm trên.
- Thực tế: chữ bị widget che, "Lên trên cùng" không có tác dụng, không báo gì.
- Nơi sai: slide đang sửa, trình chiếu. Ảnh: t5-chu-duoi-widget, -trinhchieu, t5-len-tren-cung-van-an. Lặp lại được: có.

BUG-18 · S3 · nền widget hình vẽ · lượt T5
- Bước: kéo hình vẽ đè lên ảnh/chữ.
- Thực tế: cột chữ và nút không có nền, nội dung bên dưới lộ xuyên qua, khó đọc.
- Ảnh: t5-keo-goc-trai-nen-trong. Lặp lại được: có.

BUG-19 · S3 · zoom canvas · lượt T5
- Bước: zoom 150% trên slide có widget.
- Thực tế: widget vẽ đè lên panel bên trái, không bị cắt theo vùng canvas.
- Ảnh: t5-zoom150-tran-panel. Lặp lại được: có.

## Lượt T6 — trạng thái lỗi cũ
BUG-15: còn một phần (xem BUG-21). BUG-16: hết. BUG-17: đã có thông báo. BUG-18: hết (slide đang sửa). BUG-19: hết (cửa sổ 1280).

BUG-20 · S1 · UI-21 "Dùng cả bài" xóa slide của giáo viên · lượt T6
- Bước: bài 7 slide; từ bộ vẽ mèo chỉ thêm slide mở đầu (sau slide 1); thêm slide riêng ở cuối, đặt tên "Ôn lại"; bấm "Dùng cả bài".
- Mong đợi: chỉ thay slide của bộ vẽ.
- Thực tế: còn slide 1 + 15 slide mới; cả 6 slide gốc (Quan sát … Cùng ôn lại) và slide "Ôn lại" riêng bị thay. Câu báo chỉ nói "Bài đã có một bộ vẽ (8 slide)", không nói đó là slide của giáo viên. Một Ctrl+Z lấy lại đủ; lưu rồi rời trang thì mất trên bản nháp.
- Nơi sai: slide đang sửa, dải slide. Ảnh: t6-antoan-*. Lặp lại được: thử 1 lần.

BUG-21 · S2 · đáp án câu hỏi khi trình chiếu · lượt T6
- Bước: thêm Câu hỏi (mèo), Trình chiếu, "Xem đáp án".
- Thực tế: đáp án chữ rgb(215,201,232) trên nền tím nhạt, gần như không đọc được.
- Ảnh: t6-dap-an-mo, -zoom. Lặp lại được: có.

BUG-22 · S2 · UI-23 clip bị cắt khi trình chiếu · lượt T6
- Bước: thêm Video vẽ mẫu (cá), Trình chiếu, "Xem clip".
- Thực tế: video chỉ hiện một dải trong khung widget thấp (~430x126).
- Ảnh: t6-clip-bi-cat. Lặp lại được: thử 1 lần.

BUG-23 · S2 · UI-23 "Video vẽ mẫu" không phải video vẽ · lượt T6
- Thực tế: cá cho clip "Cá vàng bơi", mèo cho clip "Ngáp"; không clip nào minh họa cách vẽ (có thể do dữ liệu nội dung).
- Ảnh: t6-video-ca, t6-clip-bi-cat.

BUG-24 · S3 · viền trái khung vẽ bị cắt · lượt T6
- Bước: mở slide "Cùng vẽ mèo" của bộ vẽ (sửa và trình chiếu).
- Ảnh: t6-vien-trai-bi-cat, t6-trinhchieu-nut-ro. Lặp lại được: có.

BUG-25 · S3 · thông báo nhỏ không tự tắt · lượt T6
- Thực tế: "Khung vẽ và video luôn nằm trên cùng" còn trên màn hình hơn 1 phút; "Đã thêm bác sĩ" còn sau khi Hoàn tác và đổi tab. Chỉ mất khi có thao tác/thông báo khác hoặc tải lại.
- Ảnh: t6-thong-bao-luon-tren, t6-menu-chuot-phai. Lặp lại được: có.

BUG-26 · S3 · preview bật che kết quả vừa thêm · lượt T6
- Bước: Thành phần → Hoạt động → bấm chọn một chủ thể.
- Thực tế: thông báo hiện ra đẩy lưới xuống/lệch, thẻ khác nằm dưới chuột và preview của nó che canvas.
- Ảnh: t6-preview-che-sau-khi-them. Lặp lại được: thấy 1 lần.

BUG-27 · S3 · chữ tìm kiếm giữ qua tab làm mất mục "Hoạt động" · lượt T6
- Bước: tab Mẫu gõ "meo", chuyển sang Thành phần.
- Thực tế: mục Hoạt động và hình khối không còn, dễ tưởng bị mất.
- Ảnh: t6-tim-an-hoat-dong. Lặp lại được: có.

## Lượt cuối T7

### Lỗi mới

BUG-28 · S3 · UI-21 chữ trong thông báo · lượt T7
- Bước: "Dùng cả bài" rồi đọc dải thông báo.
- Mong đợi: nhắc đúng tên nút.
- Thực tế: bảo bấm "Lưu bản nháp mới", nút trên màn hình tên "Lưu".
- Nơi sai: slide đang sửa (thông báo). Ảnh: t7-A-bug20a-4, t7-A-bug20c-2. Lặp lại được: có.

BUG-29 · S2 · UI-18 nhấp đúp hướng dẫn vẽ ra thêm slide khác loại · lượt T7
- Bước: slide trắng, tab "Hướng dẫn vẽ", nhấp đúp "mèo".
- Mong đợi: một widget mèo, số slide giữ nguyên.
- Thực tế: slide trắng nhận mèo, đồng thời thêm một slide "Cùng vẽ xe đạp". Dải "Đã thêm khung vẽ mèo" hiện ngay, đẩy lưới xuống khoảng một hàng, lần bấm thứ hai rơi vào "xe đạp". Bấm một hình khi dải vừa hiện cũng dễ bấm nhầm hàng.
- Nơi sai: slide đang sửa, dải slide. Ảnh: t7-ui18-BUG29-nhap-dup-ra-xe-dap. Lặp lại được: 3/4 (nhấp đúp bằng công cụ, chưa thử tay người).

BUG-30 · S2 · UI-23 câu hỏi bị cắt khi trình chiếu sau khi mở đáp án · lượt T7
- Bước: slide Câu hỏi (mèo, 6 câu), Trình chiếu, "Xem đáp án" ở câu 1 và 4 (thêm câu 5).
- Mong đợi: vẫn đọc được cả 6 câu (thu nhỏ hoặc cuộn).
- Thực tế: câu 6 và nút "Xem đáp án" của nó khuất hẳn, lăn chuột không cuộn (khung cao 600, nội dung 734, overflow hidden). Chỉ lấy lại được khi bấm "Ẩn" bớt đáp án.
- Nơi sai: trình chiếu. Ảnh: t7-ui23-BUG30-cau6-mat, -cau5. Lặp lại được: có.

BUG-31 · S3 · UI-19 ký tự ‹ › trên widget nhỏ quá bé · lượt T7
- Bước: thu widget vẽ cho nhỏ, trình chiếu.
- Thực tế: nút tròn ~54px nhưng ký tự ‹ › cỡ 17px, nhìn như dấu chấm. Vẫn bấm được.
- Nơi sai: slide đang sửa, trình chiếu. Ảnh: t7-ui19-nut-mui-ten. Lặp lại được: có.

BUG-32 · S3 · UI-09 ô chữ quá dài · lượt T7
- Bước: gõ hoặc dán hơn 600 ký tự vào một ô chữ.
- Thực tế: phần dư bị cắt, không báo; chữ dài chạy ra ngoài slide, không cảnh báo.
- Nơi sai: slide đang sửa. Ảnh: t7-ui09-600kytu. Lặp lại được: có.

### Trạng thái cuối của mọi lỗi

| Lỗi | Mức | Trạng thái | Ghi chú |
|---|---|---|---|
| BUG-01, 02 | S3 | đóng | T2-3 |
| BUG-03, 05 | S3 | đóng | T4a |
| BUG-04 | S2 | đóng | T4a |
| BUG-06 | S2 | đóng | T4b |
| BUG-07, 08 | S3 | đóng | T4b |
| BUG-09, 11 | S2 | đóng | T4c |
| BUG-10 | S2 | đóng | T4c; Shift+kéo chưa thử |
| BUG-12, 13, 14 | S2 | đóng | T5; UI-15 T7 không tràn |
| BUG-15 | S2 | đóng | T7 |
| BUG-16 | S2 | đóng | T6; lượt ngắn sau T7 kiểm lại widget cao |
| BUG-17 | S2 | hoãn | widget vẫn luôn nằm trên (giới hạn thiết kế), đã có thông báo từ T6 |
| BUG-18 | S3 | đóng | T6 |
| BUG-19 | S3 | đóng | T6; lượt ngắn sau T7 kiểm lại zoom 150% |
| BUG-20 | S1 | đóng | T7, cả ba ca |
| BUG-21 | S2 | đóng | T7 (câu bị khuất là lỗi khác, BUG-30) |
| BUG-22 | S2 | đóng | T7 |
| BUG-23 | S2 | đóng | ô đổi tên thành "Video ngắn" |
| BUG-24 | S3 | đóng | T7 |
| BUG-25 | S3 | đóng | T7 thấy dải "Đã thêm …" tự tắt; không gặp lại thông báo "luôn nằm trên cùng" để đo |
| BUG-26 | S3 | đóng | T7 |
| BUG-27 | S3 | đóng | T7 |
| BUG-28 | S3 | đóng | lượt ngắn sau T7; tooltip nút vẫn ghi "Lưu bản nháp mới" |
| BUG-29 | S2 | đóng | lượt ngắn sau T7 |
| BUG-30 | S2 | đóng | lượt ngắn sau T7 |
| BUG-31 | S3 | đóng | lượt ngắn sau T7 |
| BUG-32 | S3 | đóng | Opus thử lại 2026-12-22: đưa 602 ký tự một lần, cắt còn 600 và có báo |
| BUG-33 | S3 | đóng | Opus thử lại 2026-12-22: thêm tiêu đề, Esc, một lần Ctrl+Z là hết |

Còn mở: không có. Hoãn: BUG-17 (S2).

## Lượt ngắn sau T7

BUG-32 (còn một phần) · S3
- Bước: ô chữ trống, đưa 602 ký tự vào trong một lần.
- Mong đợi: thông báo "Mỗi ô chữ tối đa 600 ký tự".
- Thực tế: cắt còn 600, không báo. Gõ thêm một phím sau đó thì có báo. Ô 600 ký tự cỡ 28px còn chạy ra ngoài đáy slide.
- Nguyên nhân (đọc mã, không sửa): TextOverlay gọi onLimit (đặt thông báo) rồi onChange; bước ghi thay đổi trong CanvasSlideEditor gọi setNotice(null) và xóa ngay thông báo đó. Đường dán đi cùng lối (chưa chạy thử).
- Ảnh: t8-BUG32-cat-im-lang, t8-BUG32-go-them-co-thong-bao.

BUG-33 · S3 · "Thêm tiêu đề" tạo thêm một bước hoàn tác rỗng
- Bước: bấm "Thêm tiêu đề", Esc (không gõ), Ctrl+Z.
- Mong đợi: ô chữ mất sau một lần.
- Thực tế: lần đầu không đổi gì, lần hai mới mất. Có gõ tiêu đề thì cần 3 lần (chữ về "Gõ nội dung"; không đổi; mất ô).
- Ảnh: t8-BUG33-hoantac-lan1-khong-doi, -lan2-xoa. Lặp lại được: có.
