# IMPL T6: lỗi khung vẽ (BUG-15..19) và T6 (Mẫu, Hoạt động, HoverPreview)

Đường dẫn gốc: `apps/web/src/`. `m/` = `modules/teacher/`.

## 1. Đã đổi

### A. Lỗi
- BUG-15: nguyên nhân là khung vẽ thừa hưởng màu chữ của nền tối. `.sb.sb--widget` có màu chữ tối, `color-scheme: light`, nền sáng cố định (`shared/slides/slide-blocks.css:98`). Áp cho mọi widget: vẽ, câu hỏi, từ mới, video.
- BUG-16: nguyên nhân là chỉ có một bố cục hai cột. `drawLayout(w,h)` (`m/canvas/WidgetLayer.tsx:19`) chọn `wide` / `tall` / `small` theo kích thước của khung; `small` chỉ còn hình và "‹ Bước n/m ›" (`compact`). Cỡ chữ tính theo khung, không cuộn. Cỡ nhỏ nhất 240×200 (`m/canvas/canvasModel.ts:130`).
- BUG-18: một nền đặc phủ cả khung (cùng dòng với BUG-15).
- BUG-19: `.ed-canvas-work` thêm `isolation: isolate; contain: paint` (`m/canvas/editor-chrome.css:99`). Chưa tái hiện được vì không dùng trình duyệt.
- BUG-17 (chỉ thông báo): `overlayNotice` (`canvasModel.ts:146`), gọi ở `canvasCommands.ts:156` và khi kéo thứ tự lớp `CanvasSlideEditor.tsx:776`.
- Hoàn tác sau khi thêm slide chọn lại slide trước đó: `m/pages/TeacherSlidesPage.tsx:461`.
- Ctrl+A từ dải slide: nguyên nhân là trình soạn toàn màn hình cũng là `role="dialog"`. Nay chỉ bỏ qua hộp thoại không chứa vùng vẽ (`CanvasSlideEditor.tsx:574`).

### B. T6
- `m/canvas/panel/HorizontalShelf.tsx` (mới): hàng cuộn ngang, mũi tên, "Xem tất cả" / "Quay lại", giữ vị trí cuộn. Không chặn lăn dọc.
- Tab Mẫu có ba hàng: Bài vẽ theo chủ thể (`panel/GuideSetShelf.tsx`, mới), Bài mẫu (`LessonLibrary.tsx`), Bố cục slide (`StudioLayouts.tsx`). Thẻ chỉ có ảnh và tên.
- Màn một bộ vẽ: chọn tuổi, "Dùng cả bài (N slide)", báo thay bộ cũ (kèm số slide) trước khi bấm, hoặc chọn slide lẻ (chèn sau slide hiện tại). Một lần bấm = một bước hoàn tác; khóa bấm đôi; kiểm tra 100 slide, 50 thao tác, 1 MiB (`TeacherSlidesPage.tsx:1128`, `1228`).
- "Hoạt động" (`panel/ActivityShelf.tsx`, mới): Câu hỏi, Từ mới, Video vẽ mẫu → lưới chủ thể → bấm hoặc kéo thêm một widget. Dùng chung quy tắc tải và an toàn của `useGuideDrawing` (`dropActivity`, `hasActivity`, dòng 175-186). Chủ thể không có nội dung thì thẻ mờ và ghi lý do. Bấm thì đặt giữa slide hiện tại.
- `HoverPreview.tsx` + `previewShots.ts` (mới): sau 250 ms, rộng 420 px (hẹp hơn nếu thiếu chỗ), ảnh chính vẽ ở 840, tối đa 2 ảnh vẽ cùng lúc, nhớ 40 ảnh; lỗi vẽ thì dùng ảnh nhỏ của thẻ; không có với cảm ứng; tắt khi rời, nhấn/kéo, cuộn, lăn chuột, Esc, đổi tab. Dùng cho thẻ chủ thể, bài mẫu, bố cục, ảnh, hoạt động.

### Đã xóa
- `canvas/WidgetPicker.tsx`: lối vào duy nhất là nút "Học liệu".
- `canvas/TemplateGallery.tsx` và `__tests__/TemplateGallery.test.tsx`: không nơi nào trong giao diện dựng thành phần này. Kiểu `TemplateChoice` chuyển sang `canvas/templateChoice.ts`.
- Nút "Slide chữ cổ điển", danh sách "Bộ slide theo chủ đề", CSS `ed-gallery-*`, `ed-studio-layout*`, `ed-subject-preview*` và CSS thẻ bài cũ.

### Giữ lại và lý do
- `DeckDialog`, `LESSON_DECKS`: màn "Bài chưa có slide" vẫn mở chúng. Lối "thay thế bài hiện tại" trong hộp thoại đó nay không còn đường vào từ giao diện; mã vẫn để nguyên.
- Kiểu slide `BLOCKS`: slide cũ vẫn mở và sửa được.

### Test đã đổi vì yêu cầu đổi
- `TeacherSlidesPage.decks.test.tsx`: xóa 7 test đi qua "Bộ slide theo chủ đề" trên bài đã có slide (nối thêm, lưu ADD_SLIDE, thay thế ×2, từ chối 95 slide, quá 50 thao tác ×2). Đường đó không còn. Test "chủ đề rỗng" chuyển sang màn bài rỗng.
- `TeacherSlidesPage.canvas.test.tsx`: xóa test mở hộp thoại bộ slide từ tab Mẫu; test "slide chữ cổ điển" nay kiểm tra nút không còn.
- `LessonLibrary.test.tsx`, `GuideTab.test.tsx`, `konvaFree.test.tsx`: theo giao diện mới.
- Bản trước khi sửa của các test và tệp bị xóa nằm ở scratchpad `backup/`.

## 2. Lệnh và kết quả
- `npx tsc --noEmit -p tsconfig.app.json`: chỉ còn 4 lỗi cũ.
- `npx vitest run src/modules/teacher src/shared`: `Test Files  1 failed | 203 passed (204)`, `Tests  1 failed | 2056 passed (2057)` (test "gallery template", đã biết chập chờn khi chạy song song).
- Sau đó sửa 3 lỗi tsc do biến thừa trong test decks, chạy tuần tự decks + canvas + SessionLimitGuard: `Test Files  4 passed (4)`, `Tests  90 passed (90)`.
- `npx vite build` (ra scratchpad, đã xóa): đạt.
- `apps/ui-mobile`: không đụng.

## 3. Khác kế hoạch
- Slide chọn lẻ từ bài mẫu mặc định chèn sau slide hiện tại; vẫn còn lựa chọn "Cuối bài". "Dùng cả bài" mẫu cũng theo lựa chọn này (trước đây mặc định cuối bài).
- `guideRange` nay đòi có slide "Ôn lại" (`TeacherSlidesPage.tsx:217`). Trước đó, thiếu "Ôn lại" thì "bộ vẽ" tính tới hết bài, nên thêm lẻ slide mở đầu rồi "Dùng cả bài" sẽ xóa cả các slide phía sau. Đổi lại: bộ cũ đã bị xóa "Ôn lại" sẽ không bị thay mà được thêm mới.
- Khi mở một hoạt động, lưới Hình ảnh và Hình khối được ẩn để không có hai lưới chủ thể giống nhau.
- Trong widget vẽ, ảnh thật tham chiếu bị ẩn (vẫn xem được trong "Phóng to hình").
- Widget câu hỏi và từ mới là 640×600.
- Xem trước thẻ phông chữ chưa làm (không thuộc danh sách T6).

## 4. Chưa chắc, nhờ tester xem trên trình duyệt
Không dùng trình duyệt, nên toàn bộ phần nhìn chưa được kiểm chứng:
- Ba bố cục khung vẽ: 300×600, 360×220, 1000×250, 1152×540; hình có nguyên vẹn, nút có bị cắt không.
- BUG-19 ở zoom 150% và cửa sổ hẹp. Kiểm cả menu chuột phải và chọn phông sau khi thêm `contain: paint`.
- Vị trí bản xem trước ở cửa sổ hẹp (≤ 1000 px có thể che một phần thẻ); Esc khi đang xem trước chỉ được tắt bản xem trước.
- Ảnh xem trước 840 có nét, có nét vẽ và ảnh trong slide.
- Hàng cuộn: mũi tên, Shift+lăn, lăn dọc trên hàng.
- Câu hỏi / Từ mới nhiều mục trong khung 640×600 có bị cắt không (khung không cuộn).
- "Video vẽ mẫu" lấy video đầu tiên trong bộ slide của chủ thể.
- Mở hoạt động gọi `guide slides` cho mọi chủ thể (3 yêu cầu một lúc) để biết thẻ nào cần mờ.

## 5. Trạng thái
XONG NHƯNG CÒN LO (chưa kiểm trên trình duyệt).

## Vòng sửa 1 (BUG-20..27, mũi tên hàng cuộn, nút ‹ ›)

Đường dẫn gốc: `apps/web/src/`, `m/` = `modules/teacher/`. Không dùng trình duyệt, không đụng `apps/ui-mobile`, không commit.

### 1. Đã sửa
- **BUG-20** (nguyên nhân: nhận bộ vẽ theo vị trí giữa hai tên slide). Luật mới ở `m/canvas/guideSet.ts`:
  - Một slide thuộc bộ vẽ khi **tên trùng hẳn** với một slide của bộ dựng sẵn của chủ thể đó **và nội dung cũng khớp**: chung ảnh (`photo_id`), hoặc chung một câu từ 8 ký tự trở lên (không tính tên slide), hoặc cùng có khung vẽ từng bước. Đọc được cả slide tự do và slide khối kiểu cũ.
  - Bộ chỉ được thay khi đoạn bắt đầu bằng slide mở đầu, kết thúc bằng "Ôn lại", **mọi** slide được nhận ra và không slide nào trùng hai lần (slide nhân bản tính là của giáo viên). Ngược lại không xóa gì, chèn sau slide đang chọn.
  - Hai bộ: thay bộ cùng chủ thể, không có thì bộ đầu tiên.
  - Chữ trước khi bấm: "Thêm N slide sau slide đang chọn." hoặc "Thay bộ vẽ {tên} đang có (N slide) bằng M slide mới. Chỗ đã sửa trong bộ đó sẽ mất." Trong lúc tra bộ dựng sẵn: "Đang kiểm tra bài…" và nút bị khóa. Lúc bấm dùng đúng dữ liệu đã dùng để viết câu đó.
  - Banner "Bộ hướng dẫn có phiên bản mới" và nút "Cập nhật bản mới và lưu" dùng cùng hàm; nếu bộ đã bị sửa đến mức không nhận ra thì không thêm, không xóa, báo lỗi. `guideRange` đã bỏ.
  - Test: `m/canvas/__tests__/guideSet.test.ts` (ca của tester, slide giáo viên ở giữa, xóa một slide, đổi tên, nhân bản, hai bộ, nguyên vẹn, bộ khối cũ), thêm một test trang cho đúng ca của tester.
  - Đã chạy một test tạm trên bộ dựng sẵn thật của backend (30 bộ: mọi chủ thể × 2 tuổi): tất cả được nhận ra, cả dạng slide tự do và dạng khối. Test tạm và tệp dữ liệu đã xóa.
- **BUG-21** (`shared/slides/slide-blocks.css`): mọi chữ trong widget lấy màu do chính widget đặt, với độ ưu tiên cao hơn theme của cổng giáo viên. Gồm đáp án, nút "Xem đáp án"/"Ẩn", gợi ý, thẻ từ mới, nút bước, nút bị khóa (bỏ làm mờ bằng opacity), hình phóng to. `fixRound1.test.tsx` tính độ tương phản từng cặp màu (đều ≥ 4,5). Đây là kiểm trên mã màu, chưa đo trên trình duyệt.
- **BUG-22**: video `object-fit: contain`, nằm trọn trong khung; khung mặc định 640×360.
- **BUG-23**: thẻ, thông báo và câu báo thiếu đổi thành "Video ngắn".
- **BUG-24**: khung vẽ có đệm 0.3em để viền quanh hình không bị cắt.
- **BUG-25** (`m/canvas/useAutoDismiss.ts`): thông báo ngắn tự tắt sau 5 giây, đứng yên khi đang rê chuột hoặc focus. Áp cho thông báo trang và thông báo trên canvas. Lỗi, cảnh báo và "slide đã đầy" giữ nguyên.
- **BUG-26** (`m/canvas/HoverPreview.tsx`): sau khi bấm, không mở preview cho tới khi con trỏ thật sự di chuyển sang thẻ khác.
- **BUG-27**: chọn cách xóa chữ tìm kiếm khi đổi tab, áp cho mọi tab.
- **Mũi tên hàng cuộn**: chỉ hiện khi còn hơn 4 px bị khuất (phần đệm 2 px khiến mũi tên trái hiện ngay từ đầu).
- **Nút ‹ › của khung vẽ nhỏ**: 60 đơn vị slide (từ 44 px trở lên khi slide hiển thị ≥ 73%).

### 2. Lệnh và kết quả
- `npx tsc --noEmit -p tsconfig.app.json`: 4 lỗi cũ.
- `npx vitest run src/modules/teacher src/shared --no-file-parallelism`: `Test Files  1 failed | 205 passed (206)`, `Tests  1 failed | 2078 passed (2079)`. Test trượt chờ thông báo tắt ở 4 giây; đổi mốc theo 5 giây, chạy lại riêng test đó: `1 passed`.
- `npx vite build`: đạt.

### 3. Test đã sửa vì yêu cầu đổi
- `TeacherSlidesPage.test.tsx`: các bộ vẽ giả trước đây có slide rỗng, nay thêm nội dung; câu chữ theo luật mới.
- `TeacherSlidesPage.canvas.test.tsx`: mốc thời gian của thông báo.

### 4. Còn lo / nhờ tester
- Bộ vẽ cũ mà nội dung dựng sẵn đã đổi nhiều sẽ không được nhận ra: bộ mới được thêm bên cạnh, không thay.
- Slide do giáo viên tự làm, đặt đúng tên và chứa đúng nội dung của bộ vẽ, đứng trong đoạn, thì không phân biệt được.
- Slide ảnh của bộ vẽ có clip nằm trong một dải thấp (cao ~96): khi phát, video nằm trọn nhưng nhỏ. Nếu cần to hơn thì phải đổi bố cục `blocksToCanvas` hoặc mở clip toàn màn hình.
- Widget "Video ngắn" đã thêm trước đó giữ cỡ 480×140.
- Cần xem trên trình duyệt: màu đáp án khi trình chiếu (nền sáng và tối), clip đang phát, viền khung vẽ, cỡ nút ‹ › ở màn 1280, thông báo tự tắt, preview sau khi bấm.

### 5. Trạng thái
XONG NHƯNG CÒN LO (chưa kiểm trên trình duyệt).
