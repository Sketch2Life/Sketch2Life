# T5 và sửa BUG-12, 13, 14 (người triển khai)

Trạng thái: **XONG NHƯNG CÒN LO** (xem mục 4.1: app Phụ huynh sẽ cắt mất hình vẽ trong widget). Không dùng trình duyệt, không commit.

Đường dẫn dưới đây tính từ `apps/web/src/`.

## 1. Đã đổi

### A. Lỗi thanh công cụ và việc kèm theo
- BUG-12: `modules/teacher/canvas/ContextBar.tsx` tự đo bề rộng thật (hàng trừ phần "Vị trí"). `bars/FitRow.tsx` sau khi vẽ kiểm tra nút nào vượt mép phải thì đẩy thêm một mục vào "⋯"; khi chỉ còn mục bắt buộc thì nút phông co tới 90px, rồi mới xuống dòng. "Vị trí" không co (`editor-chrome.css`).
  - Đo bằng khung của từng nút, không dùng `scrollWidth`, để chú thích nổi (tooltip) không làm đẩy nhầm.
- BUG-13, 14: mọi bảng của `Pop` và bảng phông (`FontPicker.tsx`) lên lớp trên cùng (`popover`). `useKeepInside.ts` đặt bảng dưới nút (hoặc trên), giữ trong cửa sổ, cuộn khi cao; `OverflowMenu.tsx` dùng chung hàm này.
- Trong "⋯" mỗi lúc chỉ mở một mục (`OneSection` trong `bars/barParts.tsx`).
- Test "warns before unload…": đổi sang `waitFor`. Không đổi sản phẩm.
- "Unhandled error" ở `GuideGallery.tsx:148`: do mock thiếu (`sampleRunRoute.test.tsx` trả `{items: []}` cho mọi API nên `subjects` là `undefined`; API thật luôn trả danh sách). Sửa mock.
- Hai ảnh cùng tên "bánh sau": `ImagePicker.tsx` ghi "Bước n: tên", ảnh thứ hai của cùng bước thêm "(ảnh 2)". Chữ thay thế (alt) giữ tên cũ.

### B. T5
- `panel/GuideTab.tsx`: chỉ còn lưới ảnh chủ thể và ảnh phóng to khi rê chuột. Bỏ màn các bước, chip, ô chọn tuổi, nút "Thêm cả hướng dẫn vào bài".
  - Đã xác nhận ở backend (`guide_slides.py`): tuổi không đổi nét vẽ, chỉ đổi câu hỏi.
- `canvas/useGuideDrawing.ts` (mới): tải và nhớ khung `DRAW_STEPS` theo bài và chủ thể; tải sẵn khi rê chuột hoặc bắt đầu kéo.
  - Bấm: slide FREE trống thì đặt tiêu đề "Cùng vẽ X" (64,40,1152×88, cỡ 52) và khung vẽ (64,148,1152×540), giữ màu nền. Ngược lại thêm một slide ngay sau và chọn nó. Đủ 100 slide thì báo.
  - Kéo: một widget 720×400 tại chỗ thả, nằm trọn trong slide, đè lên trên và không dời phần tử cũ. Đủ 60 phần tử thì báo.
  - Đang tải thì các ô bị khóa. Tải lỗi: "Chưa tải được hình vẽ. Hãy thử lại." (lần sau tải lại). Không có nét: "Chủ thể này chưa có hình vẽ từng bước."
- Thumbnail (`CanvasStage.tsx`): vẽ mọi nét; câu hỏi và từ mới hiện 4 dòng đầu; clip hiện nút phát; thiếu dữ liệu giữ ô xám.
- Widget vẽ (`WidgetLayer.tsx`, `shared/slides/slide-blocks.css`): hình tính theo khung chứa, chỉ trong widget canvas; phần chữ bên phải cuộn khi thiếu chỗ.
- Xóa `guideStepItems.ts`, test của nó và CSS `ed-guide-*` không còn dùng. `addGuideSlides`, `deckWithGuide` giữ lại (nút "Cập nhật bản mới và lưu" và T6).
- Backend: `DRAW_STEPS` bắt buộc 1–12 bước, không giới hạn số widget trên một slide. Không bao giờ ghi khung rỗng vào bài.

### Test
- Mới: `canvas/__tests__/barFit.test.tsx`, `useGuideDrawing.test.tsx`, `drawingThumbnail.test.tsx`, `ImagePicker.library.test.tsx`.
- Viết lại vì hành vi đổi: `GuideTab.test.tsx`; test "một bộ hướng dẫn mỗi bài" nay đi qua nút cập nhật; test thả nhóm trong `libraryDropGeometry` dùng nhóm tự dựng; `konvaFree.test.tsx` đổi tên mô-đun.
- `barFit` và `useGuideDrawing` viết trước và thấy đỏ. `drawingThumbnail` viết cùng lúc với mã.

## 2. Lệnh và kết quả

- `npx tsc --noEmit -p tsconfig.app.json`: chỉ 4 lỗi cũ.
- `npx vitest run src/modules/teacher src/shared`: `Test Files  5 failed | 197 passed (202)`, `Tests  5 failed | 2037 passed (2042)`, không còn `Errors`.
- Chạy riêng tuần tự (5 file trên và `sampleRunRoute`): `Test Files  7 passed (7)`, `Tests  177 passed (177)`. 5 test đỏ là loại chập chờn khi chạy song song (SessionLimitGuard, T05ClassesScreen, TeacherSlidesPage canvas/decks/test).
- `npx vite build` ra thư mục tạm: thành công (đã xóa).

## 3. Khác kế hoạch

- "Ô chờ" là lớp phủ trên khung soạn, không phải phần tử trong slide (lưu lúc đang tải sẽ bị backend từ chối). Bấm thì chỉ hiện "Đang tải hình vẽ…" ở bảng trái.
- Thả xong chuyển sang slide khác: khung vẽ vẫn vào đúng slide đã thả. Slide bị xóa, đổi loại, đóng trình soạn: không ghi gì. Bài đang lưu lúc tải xong: không ghi, có báo.
- Từ giờ đến T6 **không còn cách thêm cả bộ hướng dẫn từ giao diện**, trừ nút cập nhật bộ cũ.

## 4. Chưa chắc, cần tester xem

1. **App Phụ huynh** (đọc mã, chưa chạy máy): `CanvasSlide.tsx` có vẽ widget `DRAW_STEPS` qua `BlockSlide.tsx` `DrawBlock`, nên slide mới có hiện. Nhưng `DrawBlock` xếp dọc và cho hình vuông rộng bằng cả khung: trong khung 1152×540 hình cao khoảng 1152, **bị cắt, mất nửa dưới và các nút bước**. Khung 720×400 cũng vậy. Cần sửa `apps/ui-mobile` (bố cục ngang cho widget rộng); tôi chưa sửa vì ngoài phạm vi bước này.
2. jsdom không có bố cục: cần nhìn thật vị trí bảng lớp trên cùng, nút phông co, hàng xuống dòng (1280 mở hai bảng bên, 800 mở "Chỉnh sửa", 1024 "⋯").
3. Hình vẽ trong widget ở khung nhỏ, rất dẹt, trong trình chiếu và thumbnail.
4. Cuộn thanh hoặc trang khi bảng đang mở: bảng không chạy theo nút (đổi cỡ cửa sổ thì đặt lại).

## 5. Trạng thái

XONG NHƯNG CÒN LO. Dừng sau T5.
