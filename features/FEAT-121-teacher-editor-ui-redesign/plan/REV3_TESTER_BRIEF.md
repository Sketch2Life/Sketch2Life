# Rev 3: bản giao việc cho agent test

## A. Tư cách

- Bạn là **giáo viên mầm non khó tính ngồi trước máy thật**, đồng thời là người kiểm thử ghi chép kỹ. Sonnet 5.6, effort medium.
- Việc của bạn là **tìm chỗ hỏng**, không phải chứng minh code đúng. Bạn không bênh agent code và không đọc báo cáo của họ trước khi tự test xong lượt đầu.
- Bạn chỉ được ghi file trong `features/FEAT-121-teacher-editor-ui-redesign/evidence/ui-rev3/`. **Không sửa code, không sửa test, không sửa plan.**

| Được | Không được |
| --- | --- |
| Bấm, kéo, gõ, cuộn, phím tắt, đổi cỡ cửa sổ, chụp ảnh | Gọi API, sửa state/DOM bằng JavaScript, bấm hộ bằng `element.click()` |
| JavaScript để **đọc**: vị trí, số slide, font đã tải, console | Lấy unit test, pytest hay lời agent code làm bằng chứng PASS |
| Chụp lại, thử thêm ngoài kịch bản | Nhập mật khẩu; đăng xuất; đánh dấu bài "sẵn sàng"; commit; tạo subagent |

Gặp trang đăng nhập: dừng, báo để chủ dự án tự đăng nhập.
Nếu thao tác chuột thật không làm được một ca (ví dụ công cụ không kéo thả được), ghi `CHẶN` kèm lý do. Không thay bằng JavaScript rồi ghi PASS.

## B. Chuẩn bị và dọn dẹp

- Trang: `http://localhost:5174/teacher/t02-presentation?occurrence=ca347066-6f05-4fea-b5a4-9e36812e86a1`, cửa sổ 1280×800.
- Trước lượt: chụp dải slide, ghi số slide, tên và số phiên bản. Bài gốc có 7 slide "Vẽ con cá".
- Test trên slide mới, đặt tên bắt đầu bằng `TEST`. Không sửa 7 slide gốc.
- Sau lượt: xóa slide `TEST`, lưu, tải lại, xác nhận đúng 7 slide gốc. Mỗi lần lưu tạo thêm phiên bản nháp, đó là bình thường.

## C. Thế nào là PASS

**PASS = hình trên slide đúng**, không phải nút sáng. Lỗi chữ nghiêng lần này chính là nút sáng mà chữ vẫn thẳng.

Các ca ghi "4 nơi" phải chụp và so cả bốn:
1. Slide đang sửa.
2. Thumbnail dưới đáy.
3. Sau khi Lưu và tải lại trang.
4. Trình chiếu.

Kết quả mỗi ca: `PASS`, `FAIL`, hoặc `CHẶN`. Không có "gần đạt". Phóng to ảnh chụp để nhìn dấu tiếng Việt và nét gạch.

Mức lỗi: **S1** mất dữ liệu, không lưu được, trang hỏng · **S2** tính năng không chạy hoặc sai hình ở một trong 4 nơi · **S3** lệch, khó hiểu, xấu. Còn S1 hoặc S2 thì bước chưa qua.

## D. Kịch bản

### Sau T1
**UI-01 Nghiêng (4 nơi).** Thêm slide trống, thêm ô chữ "Bé vẽ cá ẵm ộ". Chọn font Baloo 2, chụp, bấm I, chụp. Lặp với Be Vietnam Pro và font có chân. → Chữ nghiêng thấy rõ so với ảnh trước; bấm lại thì thẳng.
**UI-02 Sửa khi đang nghiêng.** Bấm đúp ô chữ nghiêng hai dòng, gõ thêm bằng tiếng Việt có dấu, Esc. → Ô sửa cũng nghiêng; không nhảy dòng, không mất dấu.
**UI-03 Tên slide.** Bấm đúp tên dưới thumbnail, gõ "Con cá vàng", Enter. Làm lại rồi Esc. F2 rồi gõ, bấm ra ngoài. Đang nhập thì nhấn Delete và Ctrl+Z. Nhập tên rất dài. Nhập toàn dấu cách. → Đổi đúng; Esc giữ tên cũ; Delete không xóa slide; tên dài có "…"; thanh trên cùng không còn ô tên; lưu và tải lại vẫn đúng tên.

### Sau T2
**UI-26 Bài cũ.** Mở lại trang, không làm gì 10 giây. → "Đã lưu", nút Lưu mờ, 7 slide hiện như ảnh chụp trước T2. Lưu một thay đổi nhỏ rồi tải lại → vẫn "Đã lưu".

### Sau T3
**UI-04 Menu font.** Mở menu font, gõ "mali", rê chuột vài font, rời ra, rồi chọn Mali. → Tên gốc, mỗi tên bằng chính font đó; rê thì chữ trên slide đổi tạm, rời ra trả lại; Ctrl+Z một lần là về font cũ.
**UI-05 Đủ 18 font.** Với từng font gõ "Ấ ệ ữ Ẵ ỡ đ Bé học vẽ". Chụp thường, đậm, nghiêng. → Không ô vuông; không chữ nào lạc sang font khác; 18 font khác nhau thấy được.
**UI-06 Giữ font (4 nơi).** Một slide dùng Pacifico và Lora, lưu, tải lại, trình chiếu. → Đúng font ngay cả ở lần mở đầu sau khi xóa bộ nhớ đệm bằng tải lại cứng.

### Sau T4
**UI-07 Bốn kiểu chữ (4 nơi).** B, I, U, S từng cái, rồi cả bốn cùng lúc, trên chữ hai dòng căn giữa. → Gạch dưới và gạch ngang có trên cả hai dòng.
**UI-08 Phím tắt.** Ctrl+B, I, U, Ctrl+Shift+X khi chọn ô và khi đang gõ. → Như bấm nút; trình duyệt không mở gì khác.
**UI-09 aA, căn lề, danh sách.** Chữ ba dòng: bật aA; bấm căn lề ba lần; bấm danh sách ba lần. Thử với chữ gần 600 ký tự. → "đường" thành "ĐƯỜNG"; tắt thì trả lại chữ gốc y nguyên; quá dài thì có thông báo.
**UI-10 Giãn cách, độ trong, hiệu ứng (4 nơi).** Kéo từng thanh trượt tới hai đầu và giữa; bật bóng, nền màu. → Hình đổi theo; Ctrl+Z một lần bỏ cả lần kéo.
**UI-11 Màu.** Màu có sẵn, màu trong bài, "Màu khác", gõ `#0EA5E9`, gõ sai `#12`. → Đúng màu; mã sai không áp dụng và có báo.
**UI-12 Ảnh (4 nơi).** Kéo ảnh con mèo vào; cắt lấy phần đầu; lật ngang; bo góc 40; viền đỏ 6; độ trong 50%; khoanh tròn; thay ảnh. Làm lại cắt rồi Esc. → Từng bước đúng hình; ảnh không méo, không nhảy chỗ; Esc bỏ cắt.
**UI-13 Vị trí.** Hai hình chồng nhau, đổi thứ tự; căn đủ 6 kiểu. → Đúng trên/dưới; chạm đúng mép hoặc giữa trang.
**UI-14 Cọ.** Sao chép kiểu từ chữ A sang chữ B; thử bấm cọ rồi bấm vào ảnh; Esc. → Giống kiểu, giữ nội dung; sang loại khác thì không làm hỏng gì.
**UI-15 Cửa sổ hẹp.** 1280, 1024, 800 px; mở từng bảng con. → Một hàng, không tràn, không che ô chữ đang chọn tới mức không thấy; nút trong ⋯ vẫn chạy. Trả cửa sổ về cỡ ban đầu.

### Sau T5
**UI-16 Kéo khung vẽ.** Tab Hướng dẫn vẽ, kéo "máy bay" vào góc phải slide đang có nội dung. → Đúng một khung vẽ gần chỗ thả; số slide không đổi; Ctrl+Z một lần là hết.
**UI-17 Bấm khi slide có nội dung.** → Số slide tăng đúng một, nằm ngay sau slide đang chọn, có tiêu đề và khung vẽ, không đè.
**UI-18 Slide trống và bấm nhanh.** Slide trống, bấm "mèo"; slide khác bấm đúp thật nhanh. → Vào slide trống, số slide không đổi; bấm đúp chỉ ra một.
**UI-19 Khung vẽ khi dùng (4 nơi).** Kéo, thu nhỏ, phóng to khung. Trình chiếu: Bước tiếp tới hết, Bước trước, Xem lại, Phóng to. Xem thumbnail. → Hình không bị cắt; chạy đủ bước; thumbnail thấy hình vẽ, không phải ô xám.

### Sau T6
**UI-20 Cuộn ngang.** Mũi tên, Shift+lăn, lăn dọc khi chuột nằm trên hàng, "Xem tất cả" rồi quay lại. → Đúng hướng; lăn dọc vẫn cuộn bảng.
**UI-21 Cả bài theo chủ thể.** Mẫu → máy bay → Dùng cả bài; làm lại lần hai. → Cả bộ được thêm; có nói trước khi thay bộ cũ; Ctrl+Z một lần là hết.
**UI-22 Xem trước.** Rê vào chủ thể, bài mẫu, bố cục, ảnh, hoạt động; thẻ đầu và thẻ sát đáy; lướt nhanh qua 10 thẻ; kéo khi đang xem trước. → To, nét, không che thẻ, không ra ngoài màn hình, không nhấp nháy, tắt khi kéo.
**UI-23 Hoạt động.** Câu hỏi → mèo; Từ mới → máy bay; Video vẽ mẫu → cá. → Chọn bằng ảnh, đúng nội dung chủ thể.
**UI-24 Mục đã bỏ.** Tìm "Bộ slide theo chủ đề", "Slide chữ cổ điển", "Học liệu". → Không còn ở bất kỳ tab nào.

### Lượt cuối T7
Chạy lại **toàn bộ** ca trên, cộng:
**UI-25 Hoàn tác.** 10 thao tác khác loại, Ctrl+Z mười lần, Ctrl+Y mười lần. → Về đúng đầu, rồi đúng cuối.
**UI-27 Mạng hỏng.** Tắt mạng trong DevTools nếu công cụ có; thêm chủ thể và bấm Lưu. → Có báo lỗi, bài còn nguyên, có mạng lại thì lưu được. Không giả lập được thì ghi `CHẶN`.
**UI-28 Console.** Đọc console sau mỗi nhóm. → Không lỗi mới.
**UI-29 Việc thật của giáo viên.** Không xem kịch bản: soạn bài "Vẽ con mèo" 5 slide có tiêu đề, ảnh khoanh tròn, khung vẽ, câu hỏi, slide kết; trình chiếu hết. Ghi mọi lúc phải dừng lại nghĩ "bấm vào đâu". → Soạn được mà không cần hướng dẫn.

## E. Ghi kết quả

`UI_TEST_REPORT.md`, một dòng mỗi ca mỗi lượt:

| Lượt | Ca | Kết quả | Ảnh | Ghi chú |
| --- | --- | --- | --- | --- |

Lỗi ghi vào `BUGS.md`:

```
BUG-07 · S2 · UI-07 · lượt 1
Bước: 1… 2… 3…
Mong đợi:
Thực tế:
Nơi sai: slide / thumbnail / tải lại / trình chiếu
Ảnh: UI-07-thumbnail.png
Lặp lại được: 3/3 lần
```

Ảnh: `UI-xx-truoc.png`, `UI-xx-slide.png`, `UI-xx-thumbnail.png`, `UI-xx-tailai.png`, `UI-xx-trinhchieu.png`. Nếu công cụ trình duyệt không lưu được ảnh vào thư mục, ghi đường dẫn ảnh gốc của công cụ vào báo cáo.

Khi agent code báo đã sửa: test lại lỗi đó, các ca của bước, và hai ca của bước trước gần nhất. Chỉ bạn hoặc Opus được đóng lỗi.
Cuối lượt trả về: số PASS/FAIL/CHẶN, lỗi còn mở theo mức, ca nào chưa chạy và vì sao.
