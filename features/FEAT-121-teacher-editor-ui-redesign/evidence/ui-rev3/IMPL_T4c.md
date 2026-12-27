# T4c: thanh hẹp, phím tắt, cọ sao chép kiểu, và BUG-09, 10, 11

Trạng thái: **XONG NHƯNG CÒN LO** (không xem trình duyệt theo yêu cầu; bề rộng thanh mới chỉ được tính, chưa đo).

Đường dẫn tính từ `apps/web/src/modules/teacher/canvas/`.

## 1. Đã đổi gì

### A. Lỗi
- BUG-09: `Btn` có thuộc tính `text` (`bars/barParts.tsx`); CSS chỉ ẩn chữ khi có icon đứng trước (`svg ~ .ed-canvas-bar__txt`). "Xong", "Hủy", "Bỏ cắt" luôn có chữ. Test `__tests__/barLabels.test.tsx` mở mọi thanh ở mọi mức thu gọn.
- BUG-10: ảnh chỉ còn 4 tay nắm góc (`CanvasEditor.tsx`); Konva giữ tỉ lệ cả khi giữ Shift. Chữ và hình giữ tay nắm cạnh. Học liệu và video không đổi.
- BUG-11: menu chuột phải và menu "…" lên lớp trên cùng của trình duyệt (`popover="manual"`), nên không bị khung slide hay dải slide che; `useKeepInside.ts` giữ trong cửa sổ và cho cuộn khi quá cao. Menu của dải slide cũng dùng `useKeepInside`.
- Ctrl+Z khi đang cắt: lùi một lần kéo/phím mũi tên; hết thì thoát, không đổi gì (`CropOverlay.tsx`).
- Ô chọn tệp: nút "Chọn ảnh" và "Chưa chọn tệp"; khi nút "Thêm ảnh" mờ có dòng "Chọn ảnh và nhập mô tả để thêm." (`ImagePicker.tsx`).
- B/I/U/S chỉ sáng khi mọi chữ đều có; bấm khi chưa đủ thì bật cho tất cả. Bỏ kiểu "lẫn".

### B. T4c
- Một hàng: `bars/FitRow.tsx` (mới). Mỗi nút khai bề rộng; thiếu chỗ thì nút cuối vào "⋯" (icon và tên; nút có bảng mở ngay trong menu). Không bao giờ ẩn: phông, cỡ, màu, B I U S; thay ảnh, cắt, bỏ cắt; màu nền hình; màu và độ dày đường.
- Ngưỡng thu gọn giờ tính theo bề rộng cột giữa: đủ từ 960, gọn từ 520, dưới 520 mới gấp sau "Chỉnh sửa" (`useBarDensity.ts`). Trước đây ở 1024 px khi mở khung bên thì cả thanh bị gấp.
- Phím Ctrl+B/I/U, Ctrl+Shift+X (`shortcutMap.ts`, `CanvasSlideEditor.tsx`): trên slide, trong ô đang gõ, nhiều chữ; không tác động ở ô khác. Trình duyệt không nhận các phím này khi trình soạn đang mở. Có trong bảng phím tắt và chú thích nút.
- Cọ "Sao chép kiểu" (`styleBrush.ts`, lớp `editor-brush`): chữ, hình, đường/mũi tên, ảnh; con trỏ đổi; bấm đúng loại thì dán một bước rồi thoát; bấm chỗ trống, Esc hoặc bấm lại nút thì thoát; khác loại thì báo lý do và vẫn giữ cọ. Phần tử khóa thì báo đang khóa.
- Ctrl+Alt+C/V và menu giờ chép được cả kiểu của ảnh (bo góc, viền, độ trong).

## 2. Lệnh và kết quả
- `npx tsc --noEmit -p tsconfig.app.json`: chỉ 4 lỗi cũ.
- `npx vitest run src/modules/teacher src/shared`: `Test Files  4 failed | 195 passed (199)`, `Tests  4 failed | 2012 passed (2016)`, `Errors  1 error`.
  - 4 test hỏng là các test chập chờn đã biết; chạy riêng: `Test Files  5 passed (5)`, `Tests  138 passed (138)`.
  - 1 lỗi không bắt được: `GuideGallery.tsx:148` (`subjects.filter` của undefined) lúc chạy `sampleRunRoute.test.tsx`. File ở `src/shared/guides`, bước này không sửa.
- `npx vite build` (thư mục tạm, đã xóa): thành công.

Test cũ sửa vì yêu cầu đổi: ngưỡng thu gọn (`ContextBar`, `useBarDensity`, `SelectionBar`, `CanvasSlideEditor.density`), vị trí menu chuột phải theo cửa sổ (`CanvasEditor`, `CanvasSlideEditor.zoom`), ảnh một mình chỉ có tay nắm góc (`CanvasEditor`), B không sáng khi lẫn (`TextBar`).

## 3. Khác kế hoạch
- Đường/mũi tên và hình kín được coi là hai loại khác nhau với cọ (dán kiểu "không viền" vào đường sẽ làm mất đường).
- Nút crop đã tên "Cắt ảnh" từ T4b; không phải đổi.
- "Ảnh trong thư viện hướng dẫn": trong mã nút này không hề bị khóa; nó chỉ quá nhạt nên trông như khóa. Đã cho chữ đậm như bình thường. Nếu tester bấm mà vẫn không được thì là lỗi khác.

## 4. Tester nên xem
- 1024, 1280, 1440 với khung bên mở và đóng, cho chữ, ảnh đã cắt (có "Khoanh tròn" và "Bỏ cắt"), hình: thanh một hàng, không tràn, không vào "⋯" quá sớm. Bề rộng trong `FitRow` là số khai tay.
- "⋯": mở Độ trong, Giãn cách, Hiệu ứng, Viền, Lật ngay trong menu.
- BUG-11: hình ở góc dưới phải, mở "…" và chuột phải; thử cửa sổ thấp; menu trang trên thanh trên cùng.
- Kéo góc ảnh khi giữ Shift và Alt.
- Ctrl+U / Ctrl+B / Ctrl+I trong trình duyệt thật, cả khi đang gõ Telex.
- Cọ: bấm lên ảnh, chữ xoay, phần tử chồng nhau.
- Bảng màu mở từ menu chuột phải hay chú thích nút có thể nằm dưới menu lớp trên cùng khi cả hai cùng mở (chưa thấy trong test).

## 5. Trạng thái
XONG NHƯNG CÒN LO. Không commit, không push, không mở trình duyệt.
