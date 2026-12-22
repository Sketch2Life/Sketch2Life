# T4b: thanh ảnh và thanh hình, cùng các lỗi nhỏ sau T4a

Trạng thái: **XONG NHƯNG CÒN LO** (chưa xem được trên trình duyệt: trang demo hiện màn đăng nhập).

Đường dẫn dưới đây tính từ `apps/web/src/modules/teacher/canvas/`.

## 1. Đã đổi gì

### A. Lỗi nhỏ
- BUG-06: chữ trong menu không còn bị CSS thu gọn giấu (`editor-chrome.css:62`, áp cho mọi bảng `.ed-canvas-pop__panel`). Mỗi hiệu ứng có mẫu "Aa" và tên (`bars/TextBar.tsx`).
- BUG-07: `useKeepInside.ts` (mới) giữ bảng trong cửa sổ ở cả 4 phía, đặt lại khi nội dung hoặc cửa sổ đổi cỡ. Dùng cho `Pop` (`bars/barParts.tsx`) và `OverflowMenu.tsx`.
- BUG-08: `setCanvas` bỏ qua lần ghi không đổi gì (`CanvasSlideEditor.tsx:414`), nên áp cho mọi ô (màu, cỡ, giãn cách).
- Nhiều chữ khác nhau: ô cỡ chữ trống, hiện "–"; + / − đổi từng chữ từ cỡ của nó; B/I/U/S có trạng thái "lẫn" (`aria-pressed="mixed"`, gạch chân nút); phông khác nhau hiện "Nhiều phông".
- Mã màu sai: viền đỏ ngay khi không thể thành mã đúng, hoặc khi Enter/rời ô; có dòng "Mã màu có dạng #RRGGBB".
- "Căn phần tử": bỏ vạch chia trong bảng (`bars/MultiBar.tsx`).
- `editTexts`: không ghi gì nếu đã rời slide hoặc chữ đã bị xóa trong lúc chờ phông (`CanvasSlideEditor.tsx:451`). Có 3 test với phông chậm.

### B. T4b
- Thanh ảnh (`bars/ImageBar.tsx`): Khoanh tròn (như cũ), Thay ảnh, Cắt, Bỏ cắt (chỉ khi đã cắt), Lật ▾, Bo góc, Viền ▾, Độ trong ▾. Khi đang cắt chỉ còn Xong / Hủy / Bỏ cắt.
- Thanh hình (`bars/ShapeBar.tsx`, `bars/BorderPop.tsx`): Màu nền, Viền ▾, Bo góc (chỉ hình chữ nhật), Độ trong ▾. Đường và mũi tên chỉ có Màu đường, Độ dày, Độ trong.
- Cắt ảnh (`CropOverlay.tsx`, `cropGeometry.ts`, `CanvasSlideEditor.tsx:465-505`): nút "Cắt" hoặc bấm đúp; 8 tay nắm; kéo trong khung để dời ảnh; phím mũi tên (Shift: 10 đơn vị); Enter, "Xong" hoặc bấm ra ngoài để áp dụng; Esc hủy. Phần giữ lại đứng yên, cùng tỉ lệ, kể cả khi ảnh xoay hoặc lật. Tối thiểu 0.05. Ảnh chưa tải thì nút mờ và không cắt được. Thay ảnh thì bỏ `crop`.
- Vẽ (`CanvasStage.tsx:96`): cắt, lật, bo góc, viền (viền nằm trong khung, giống app Phụ huynh). Trình chiếu và ảnh thu nhỏ dùng cùng component này.
- Bấm đúp ảnh: `CanvasEditor.tsx`. Sau khi cắt, kéo góc giữ tỉ lệ của phần nhìn thấy (vì khung mới mang tỉ lệ đó).

## 2. Lệnh và kết quả
- `npx tsc --noEmit -p tsconfig.app.json`: chỉ còn 4 lỗi cũ (`teacherHttp.ts:48`, `guideDrawingLogic.ts:10`, `GuideStudio.tsx:8`, `GuideTopics.tsx:71`).
- `npx vitest run src/modules/teacher src/shared`: `Test Files  4 failed | 193 passed (197)`, `Tests  4 failed | 2000 passed (2004)`. Đây là 4 test chập chờn đã biết.
- Chạy riêng 4 file đó (`--no-file-parallelism`): `Test Files  5 passed (5)`, `Tests  138 passed (138)`.
- `npx vite build` (ra thư mục tạm, đã xóa): thành công.

Test mới: `cropGeometry.test.ts`, `CanvasSlideEditor.styling.test.tsx`, `ImageShapeBar.test.tsx`, `useKeepInside.test.tsx`, thêm vào `TextBar.test.tsx` và `CanvasStage.test.tsx`.

Test cũ đã sửa vì yêu cầu đổi: `CanvasEditor.test.tsx` (bấm đúp ảnh giờ mở cắt), `SelectionBar.test.tsx`, `ContextBar.test.tsx`, `CanvasSlideEditor.test.tsx`, `CanvasSlideEditor.zoom.test.tsx` (độ dày viền và bo góc nằm trong menu; chọn màu viền ghi kèm độ dày), `TextBar.test.tsx` (trạng thái "lẫn").

## 3. Khác kế hoạch
- Chọn màu viền khi chưa có viền thì đặt độ dày 4; đổi độ dày khi chưa có màu thì dùng màu tối. Nếu không, chọn xong không thấy gì.
- "Vị trí" không nằm trong ImageBar/ShapeBar mà do thanh chung thêm vào, như trước.
- Menu "Viền" và "Bo góc" dùng cho mọi bề rộng (không còn bản riêng cho chế độ thu gọn).
- Chưa làm (T4c): màn hẹp, phím tắt, cọ sao chép kiểu.

## 4. Chỗ chưa chắc, tester nên xem
- **Web và app Phụ huynh khác nhau với ảnh chưa cắt:** web kéo ảnh cho đầy khung, app dùng `contain` (giữ tỉ lệ, chừa lề). Chỉ thấy khác khi tỉ lệ khung khác tỉ lệ ảnh (ví dụ kéo tay nắm cạnh, hoặc `newImage` với tỉ lệ giả định 1 ở thẻ hướng dẫn vẽ). Ảnh đã cắt thì cả hai đều kéo đầy. Không đổi cách vẽ cũ trong bước này; cần Opus quyết định.
- Ảnh giáo viên tải lên (`asset_ref`) trên app chỉ là ô giữ chỗ, nên không so được cắt/lật.
- Cần thử thật bằng chuột: kéo tay nắm và kéo ảnh trên ảnh xoay, lật, khi thu phóng 50% và 200%; bấm đúp; thanh một hàng ở 1280 px; menu gần mép phải và mép dưới (đặc biệt "Nền màu" và "Viền"); ảnh thu nhỏ và trình chiếu.
- Ảnh bo góc đang cắt thì khung cắt vẫn vuông góc (chỉ lúc cắt).
- Phím gõ trong khung cắt bị chặn lại (để Delete không xóa ảnh), nên Ctrl+Z khi đang cắt có thể không chạy; chưa có test cho việc này.
- Ảnh đang khóa thì không có nút Cắt.

## 5. Trạng thái
XONG NHƯNG CÒN LO. Không commit, không push, không lưu bài học demo, không khởi động lại server.
