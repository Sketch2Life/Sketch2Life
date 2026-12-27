# FEAT-121 rev3 — T4a: thanh công cụ chữ, sửa BUG-03, 04, 05

Trạng thái: **XONG NHƯNG CÒN LO** (chưa xem trên trình duyệt; mọi phần nhìn thấy được chờ tester).

Đường dẫn gốc: `apps/web/src/modules/teacher/canvas`.

## BUG-04 (S2): từ bị cắt giữa chữ

Đã đọc code và đồng ý với review: `updateTextWrap` chuyển sang ngắt theo ký tự khi ngắt theo từ cao hơn ô. Font tải muộn không phải nguyên nhân.

- `textFit.ts:26` `fitTexts` (đo bằng chính `Konva.Text`, `textHeight` ở `:11`, cùng thuộc tính với lúc vẽ): ô chữ nào đổi nội dung, font, cỡ, đậm, nghiêng, giãn chữ, giãn dòng, chữ hoa, hoặc bị thu hẹp thì cao thêm. Không bao giờ thấp đi, không đổi bề ngang, không đụng ô không ai sửa.
- Gọi ở một chỗ duy nhất, `CanvasSlideEditor.tsx:408` (`setCanvas`), nên thanh công cụ, gõ chữ, kéo thu hẹp và dán kiểu đều chung **một bước hoàn tác**.
- Đổi từ thanh công cụ mà font chưa tải: đợi tải (tối đa 2 giây) rồi mới ghi (`CanvasSlideEditor.tsx:434` `editTexts`).
- Quy tắc cũ cho ô đã lưu giữ nguyên: mở bài không đổi gì. **Ô đã bị cắt từ trước vẫn cắt cho đến khi được sửa.**
- Bước hoàn tác thứ hai khi đang gõ: ô chữ phủ chỉ còn tự giãn khi **nội dung** đổi (`TextOverlay.tsx:39,57`), đổi kiểu thì để `fitTexts` lo.

## BUG-05 (S3)

- Chú thích ẩn khi menu của nút đó đang mở (font và mọi nút `Pop`); không hiện lại khi focus trả về từ menu (`Tooltip.tsx`).
- Nút font rộng 150 px; bỏ luật thu còn 104 px ở chế độ compact.

## BUG-03 (S3)

- `miniPlace.ts` (mới): thử trên, dưới, phải, trái; chọn chỗ che phần tử khác ít nhất, nằm trong vùng nhìn thấy (`CanvasSlideEditor.tsx:719`). Khi đang kéo thanh vẫn ẩn như cũ.

## T4a: đã làm gì

| Mục | Thay đổi |
| --- | --- |
| Thứ tự nút | Font · − cỡ + · màu · B · I · U · S · aA · căn lề xoay vòng · danh sách · giãn cách · hiệu ứng · độ trong · Vị trí (`bars/TextBar.tsx`) |
| Vẽ | `CanvasStage.tsx:74`: gạch dưới, gạch ngang (cả hai cùng lúc), chữ hoa `toLocaleUpperCase("vi")`, giãn chữ, giãn dòng, bóng; độ trong đặt ở `Group` và `div` widget |
| Nền chữ | **Theo từng dòng** (không phải cả ô): trên slide vẽ hình chữ nhật sau từng dòng Konva đã ngắt; khi đang gõ dùng một bản sao chữ trong suốt có nền, đặt sau textarea |
| Ô gõ chữ | `TextOverlay.tsx`: cùng gạch, chữ hoa, giãn, bóng, độ trong, nền |
| Bảng màu | `bars/barParts.tsx:121`: "Màu trong bài" (tối đa 12, lấy từ mọi slide), 24 màu, "Màu khác", ô `#RRGGBB` viền đỏ khi sai. Dùng chung cho hình khối và nền slide |
| Danh sách | `textList.ts`: không → "• " → "1. " → không; chỉ thêm, bỏ tiền tố. Quá 600 ký tự thì không đổi và báo |
| Chữ hoa | Chỉ là cờ, không sửa nội dung đã gõ |
| Chọn nhiều ô chữ | Đủ các nút chữ, một bước hoàn tác; căn và giãn đều phần tử nằm sau nút "Căn phần tử" để hàng không tràn |
| Ctrl+A | Chọn các phần tử của slide kể cả khi focus ở ngoài slide; không can thiệp khi đang gõ trong ô nhập |
| Hình dáng | Một viên thuốc trắng (ghép cụm "Vị trí"), nút không viền, nút đang bật nền nhạt, nút 36 px |

## Lệnh và kết quả

- `npx tsc --noEmit -p tsconfig.app.json`: chỉ 4 lỗi cũ.
- `npx vitest run src/modules/teacher src/shared`: `Test Files  4 failed | 189 passed (193)` / `Tests  4 failed | 1965 passed (1969)`. 4 test chập chờn như các bước trước.
- Chạy riêng các file đó (`--no-file-parallelism`): `Test Files  5 passed (5)` / `Tests  138 passed (138)`. Một lần chạy cả bộ có thêm "warns before unload" lỗi; chạy riêng thì qua, lần cả bộ sau cùng cũng qua.
- `npx vite build --outDir <scratchpad>`: thành công. `CanvasSlideEditor-*.js` 67,21 → 74,86 KB (25,6 KB gzip).

## Khác plan / đổi test

- Test đổi theo spec: `ContextBar.test.tsx` và `SelectionBar.test.tsx` (một nút căn lề, 24 màu, căn lề không còn chui vào "Vị trí"); `TeacherSlidesPage.canvas.test.tsx` (hai dòng: mở "Căn phần tử" rồi đóng); `konvaFree.test.tsx` (thêm `textFit` vào nhóm được dùng konva); mock `react-konva` thêm `Shape`; `CanvasSlideEditor.test.tsx` giả lập `textFit`.
- Test mới: `textFit`, `textList`, `miniPlace`, `TextBar`, thêm ca ở `CanvasSlideEditor` và `CanvasStage`.
- File ngoài danh sách T4 (dây nối): `CanvasSlideEditor`, `TeacherSlidesPage`, `Tooltip`, `FontPicker`, `canvasFonts`, `canvasTypes`, `useFontsReady`.
- Chưa làm, đúng theo lượt: phím Ctrl+B/I/U, Ctrl+Shift+X, thu gọn theo bề rộng, cọ sao chép kiểu (T4c); ảnh và hình khối (T4b).

## Nhờ tester soi

- Ở 1280 px với bảng bên đang mở: hàng công cụ vừa khít theo tính toán (khoảng 800 / 830 px), **chưa đo trên màn hình**.
- BUG-04: thử lại đúng câu của tester với Montserrat, Comfortaa; thử tăng cỡ, giãn chữ, thu hẹp ô; một Ctrl+Z phải trả cả font lẫn chiều cao.
- Gạch dưới, gạch ngang với căn giữa, căn phải, nghiêng, giãn chữ, nhiều dòng.
- Nền chữ: lúc gõ và lúc thôi gõ có trùng chỗ không (hai cách vẽ khác nhau, có thể lệch vài px theo chiều dọc).
- Chỗ xuống dòng giữa ô gõ (trình duyệt) và slide (Konva) có thể lệch một từ khi giãn chữ lớn.
- Thanh nổi ở gần mép slide; bảng của nút gần mép phải cửa sổ.
- Kéo thanh trượt chậm (dừng quá 1,2 giây) sẽ thành hai bước hoàn tác, giống cách lịch sử đang gộp.
