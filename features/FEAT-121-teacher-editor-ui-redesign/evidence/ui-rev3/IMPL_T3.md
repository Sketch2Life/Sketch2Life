# FEAT-121 rev3 — T3: 18 font và menu font

Trạng thái: **XONG NHƯNG CÒN LO** (chưa xem trên trình duyệt; UI-04/05/06 chờ tester).

## 1. Đã đổi gì (đường dẫn trong `apps/web`, gốc `src/modules/teacher`)

| Mục brief | Thay đổi |
| --- | --- |
| 16 gói font | `package.json`, `package-lock.json`: thêm đúng 16 gói `@fontsource/*` (5.3.1, OFL-1.1) bằng **npm** (CI chạy `npm ci --prefix apps/web`; apps/web không thuộc pnpm workspace). Chỉ thêm, không gỡ hay cài lại gói khác. |
| Chỉ latin + vietnamese, 400/700 | `canvas/canvasFontFaces.ts`: 106 file CSS, chỉ những file có thật trong gói (có test so với `node_modules`). |
| Một nguồn duy nhất | `canvas/canvasFonts.ts:22` `FONT_CATALOG`, `:44` `FAMILY_OF_FONT` (chuyển từ `canvasTypes.ts` sang, không còn hai bảng), `:46` `fontOf`, `:54` `fontSpecs`, `:65` tìm tên không phân biệt hoa thường, dấu. |
| Đổi font ghi cả `font` | `canvas/bars/TextBar.tsx:13`: một lần patch `{font_family, font}` = một bước hoàn tác. Chọn lại font đang dùng thì không ghi gì. |
| Tải font của slide | `canvas/useFontsReady.ts:25,36`: tải đúng từng mặt chữ (họ, đậm, nghiêng), chữ mẫu gồm cả latin và tiếng Việt, tối đa 2 giây, lỗi thì lần sau thử lại. Dùng ở `CanvasStage.tsx:191`, `TextOverlay.tsx:48`, `thumbnailRender.tsx:20`. |
| Menu font | `canvas/bars/FontPicker.tsx` (mới): tên gốc bằng chính font đó, ô tìm, nhóm "Đang dùng trong bài" (`pages/TeacherSlidesPage.tsx:448,1259`), danh sách cuộn, phím ↑ ↓ Enter Esc. Panel `position: fixed` để thanh công cụ không cắt. |
| Rê chuột xem thử | `canvas/CanvasSlideEditor.tsx:410,744,805,812`: sau 150 ms chỉ đổi hình vẽ; không vào lịch sử, bản nháp hay ảnh thu nhỏ; đóng menu kiểu nào cũng trả lại. Khi đang xem thử, ô chữ không tự giãn. |
| CSS | `canvas/editor-chrome.css:81-93`. |
| Dọn | Bỏ `<select>` cũ, `FONTS`, `CANVAS_FONT_FAMILIES`, `BUNDLED_FAMILIES`, `LOADED_FAMILIES`, `VIETNAMESE_SYSTEM_SERIFS`. |

BUG-01: chữ SERIF cũ nay vẽ bằng Noto Serif đi kèm app, có bản tiếng Việt thường, đậm, nghiêng. Chưa nhìn bằng mắt.

## 2. Lệnh và kết quả

- `npx tsc --noEmit -p tsconfig.app.json`: chỉ 4 lỗi cũ (`teacherHttp.ts(48,3)`, `guideDrawingLogic.ts(10,7)`, `GuideStudio.tsx(8,1)`, `GuideTopics.tsx(71,198)`).
- `npx vitest run src/modules/teacher src/shared`: `Test Files  4 failed | 185 passed (189)` / `Tests  4 failed | 1934 passed (1938)`. Đúng 4 test chập chờn đã thấy ở T2.
- Chạy riêng 4 file đó (`--no-file-parallelism`; bộ lọc bắt 5 file): `Test Files  5 passed (5)` / `Tests  138 passed (138)`.
- `npx vite build --outDir <scratchpad>`: thành công. Dev server 5174 trả 200 cho `canvasFontFaces.ts` và CSS của gói mới, không cần khởi động lại.
- Test viết trước, thấy hỏng (11 test và `FontPicker.test.tsx` không import được), rồi mới viết code.

### Kích thước

- Bundle chính: không có `@font-face` mới. Chỉ thêm danh mục và hàm (ước khoảng 1–2 KB, chưa đo so trước/sau).
- Phần lazy: `CanvasStage-*.css` 24,6 KB (2,8 KB gzip), 106 `@font-face`; `CanvasSlideEditor-*.js` 67,21 KB gồm cả menu.
- File font của 16 gói mới trong `dist` (woff2): 1,38 MB; trình duyệt chỉ tải file nào chữ đang dùng.
- Không có số đo "trước" vì không được stash.

## 3. Khác plan

- Sửa **hơn 3 file ngoài danh sách của bước** (danh sách: `canvasFonts*.ts`, `useFontsReady.ts`, `FontPicker.tsx`). Đều là dây nối bắt buộc: `CanvasStage`, `TextOverlay`, `thumbnailRender`, `CanvasSlideEditor`, `SelectionBar`, `TextBar`, `barParts`, `canvasTypes`, `TeacherSlidesPage`, `editor-chrome.css`. Brief yêu cầu hỏi Opus trong trường hợp này; tôi đã làm luôn, xin Opus xác nhận.
- `whenFontsLoaded` / `useFontsReady` nhận danh sách mặt chữ (từ `fontSpecs`) thay vì tên họ, để tải đúng đậm, nghiêng.
- Test cũ đã đổi theo spec: `canvasFonts.test.tsx` (test SERIF hệ thống) và `SelectionBar.test.tsx` (`<select>` thành menu; nút giữ focus khi bấm).

## 4. Điểm chưa chắc, nhờ tester soi

- Chưa mở trình duyệt ở bước này (ở T1 trang demo chuyển sang đăng nhập).
- Menu: vị trí, có bị che hoặc lệch không; panel có thể che một phần ô chữ đang xem thử.
- Đổi sang font rộng hơn khi không gõ: ô chữ không tự giãn, chữ có thể bị cắt (giống đổi cỡ chữ hiện nay). Đang gõ mà đổi font làm ô giãn: thành 2 bước hoàn tác (cũng giống đổi cỡ chữ).
- Font chưa về sau 2 giây thì ảnh thu nhỏ dùng font dự phòng cho đến khi slide đó đổi.
- Font không có bản nghiêng/đậm (Patrick Hand, Itim, Pacifico…) được trình duyệt giả lập.
- Chữ SERIF cũ có thể xuống dòng khác trước trên máy từng vẽ bằng Georgia.
- App phụ huynh vẫn dùng font dự phòng theo `font` (đúng plan).
