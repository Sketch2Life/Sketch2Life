# FEAT-121 revision 3: hướng dẫn vẽ, bảng Mẫu, thanh công cụ, font

Trạng thái: APPROVED (2026-12-22). Nền: `IMPLEMENTATION_PLAN.md` (P1 đã làm), `../research/RESEARCH.md` mục 1b (quan sát Canva trực tiếp).

Vai trò: Opus 5.6 viết plan và kiểm tra lại; Sonnet 5.6 medium số 1 code; Sonnet 5.6 medium số 2 test trên UI. Chỉ một agent ghi code mỗi lúc. Chưa commit/push nếu chủ dự án chưa nói.

## 1. Nguyên nhân đã xác minh

| Hiện tượng | Nguyên nhân |
| --- | --- |
| Bấm Nghiêng, chữ không nghiêng | `font-synthesis: none` ở `shared/styles/base.css:18` và `web-app.css:15`. Canvas gắn trong trang thừa hưởng nó, còn Baloo 2 và Be Vietnam Pro chỉ nạp kiểu thường. Đo trong trình duyệt: canvas gắn trang, chữ nghiêng = chữ thường; canvas rời, khác nhau. Dữ liệu và nút đều đúng. |
| Test cũ không bắt được | Vitest giả lập canvas, không vẽ chữ thật |
| Bấm chủ thể ra cả bộ | `GuideTab` có "Thêm cả hướng dẫn vào bài" → `addGuideSlides` chèn cả bộ; thẻ bước chèn ảnh cận cảnh chứ không phải khung vẽ từng bước |
| Khung vẽ đè lên tiêu đề | `blocksToCanvas` đặt widget sát vùng tiêu đề |
| Thumbnail của khung vẽ là ô xám | `WidgetPlaceholder` trong `CanvasStage` chỉ vẽ ô "Công cụ học" cho mọi widget |
| Không có gạch ngang/gạch dưới | Contract `CanvasTextV1` không có trường này |

## 2. Thiết kế

### 2.1 Hướng dẫn vẽ
- Tab chỉ còn lưới ảnh chủ thể + chọn tuổi 3–4 / 5–6. Bỏ màn các bước, chip Ảnh/Vòng/Chữ và nút thêm cả bộ.
- **Kéo** chủ thể vào slide: thêm đúng một khung vẽ từng bước (widget `DRAW_STEPS`) tại chỗ thả.
- **Bấm** chủ thể: slide đang chọn trống thì đặt vào đó; không trống thì thêm đúng **một** slide mới ngay sau, gồm tiêu đề và khung vẽ, không đè nhau.
- Đang tải thì thẻ hiện trạng thái chờ; bấm đúp không thêm hai lần; lỗi thì báo và cho thử lại.
- Cả bộ slide của chủ thể chuyển sang tab Mẫu, hàng "Bài vẽ theo chủ thể".

### 2.2 Tab Mẫu
- Ba hàng cuộn ngang, có mũi tên trái/phải và "Xem tất cả": **Bài vẽ theo chủ thể**, **Bài mẫu**, **Bố cục slide**.
- Thẻ chỉ có ảnh và tên. Bấm thẻ bài → xem các slide, rồi "Dùng cả bài" hoặc chọn slide.
- Bỏ "Bộ slide theo chủ đề" (3 bộ khung rỗng, trùng Bài mẫu) và "Slide chữ cổ điển" (loại không kéo thả được). Slide cũ đã lưu vẫn mở được.
- Lăn chuột dọc vẫn cuộn cả bảng; Shift+lăn, trackpad và mũi tên cuộn ngang.

### 2.3 Thành phần
- Bỏ nút "Học liệu" và danh sách chữ. Thay bằng hàng "Hoạt động" có ba thẻ hình: Câu hỏi, Từ mới, Video vẽ mẫu. Bấm thẻ → lưới ảnh chủ thể → bấm hoặc kéo để thêm.

### 2.4 Xem trước khi rê chuột
- Một component `HoverPreview` dùng cho mọi thẻ: chủ thể, bài mẫu, bố cục, ảnh, hoạt động, font.
- Hiện sau 250 ms, cạnh phải bảng, rộng khoảng 420 px, không che thẻ, không chặn chuột, luôn nằm trong màn hình. Bài mẫu hiện slide đầu to và các slide còn lại nhỏ bên dưới. Có cả khi focus bằng bàn phím; Esc, kéo hoặc cuộn thì tắt.

### 2.5 Tên slide
- Bỏ ô tên trên thanh trên cùng. Tên nằm dưới từng thumbnail; bấm đúp (hoặc F2, hoặc menu ⋯ → Đổi tên) để sửa. Enter lưu, Esc bỏ. Tên dài cắt bằng "…".

### 2.6 Font (18, hiện tên gốc)
Be Vietnam Pro, Roboto, Open Sans, Montserrat, Nunito, Lexend, Quicksand, Comfortaa, Baloo 2, Lora, Merriweather, Playfair Display, Noto Serif, Patrick Hand, Mali, Itim, Dancing Script, Pacifico.
- Đã kiểm qua API Fontsource: tất cả có bộ chữ tiếng Việt và giấy phép OFL-1.1. Tự lưu qua `@fontsource/*`, không gọi Google.
- Menu font có ô tìm, nhóm "Đang dùng trong bài", mỗi tên viết bằng chính font đó, rê chuột xem trước.
- Chỉ tải font khi slide hoặc menu cần; hiện `useFontsReady` tải hết, phải đổi.
- Nghiêng thật cho font có bản nghiêng; font không có thì trình duyệt tạo nghiêng. Sửa bằng `font-synthesis: style weight` trên vùng chứa canvas và ô sửa chữ (editor và trình chiếu), không đổi CSS toàn trang.

### 2.7 Thanh công cụ
Một hàng, nút 36 px, chia nhóm bằng vạch ngăn, nút không vừa vào "⋯". Khóa/nhân đôi/xóa vẫn ở thanh nhỏ cạnh phần tử.

| Đang chọn | Trái → phải |
| --- | --- |
| Chữ | Font · − cỡ + · A màu · **B** · *I* · U · S · aA · căn lề (1 nút xoay vòng) · danh sách · giãn cách ▾ · hiệu ứng ▾ · độ trong ▾ · Vị trí ▾ · cọ sao chép kiểu |
| Ảnh | Thay ảnh · Khoanh tròn · Cắt · Lật ▾ · bo góc · viền ▾ · độ trong ▾ · Vị trí ▾ |
| Hình khối | màu nền · viền ▾ · bo góc · độ trong ▾ · Vị trí ▾ · cọ sao chép kiểu |
| Nhiều | Căn · phân bố · độ trong ▾ · Vị trí ▾ |

- Màu: "Màu trong bài" ở trên, bảng 24 màu, "Màu khác", ô nhập mã màu.
- Vị trí: thứ tự lớp + căn theo trang. Giãn cách: chữ và dòng. Hiệu ứng: không, bóng, nền màu.
- Phím: Ctrl+B/I/U, Ctrl+Shift+X gạch ngang.
- Chưa làm: chuyển động, xóa nền ảnh, bình luận, màu khác nhau trong cùng một ô chữ.

### 2.8 Contract (chỉ thêm, mọi trường tùy chọn)
- Text: `font_family` (danh sách 18 id), `underline`, `strike`, `uppercase`, `letter_spacing` −5..50, `line_height` 0.8..3, `effect` SHADOW|HIGHLIGHT, `effect_color`.
- Mọi phần tử: `opacity` 0..1. Ảnh: `crop {x,y,w,h}` tỉ lệ 0..1, `flip_x`, `flip_y`, `radius`, `stroke`, `stroke_width`.
- Giữ `font` SANS/ROUNDED/SERIF làm dự phòng: app phụ huynh bỏ qua hẳn ô chữ có `font` lạ, nên **không** thêm giá trị vào enum này.
- Thiếu trường, `null` và mặc định phải coi là như nhau, để mở bài cũ không bị báo "Chưa lưu".
- App phụ huynh (`lessonBlocks.ts`, `CanvasSlide.tsx`): đọc và vẽ các trường mới; font chưa có trên điện thoại dùng font dự phòng gần nhất. Không bản dựng app nào nằm trong đợt này.

## 3. Các bước giao việc

| # | Việc | File chính | Xong khi |
| --- | --- | --- | --- |
| T1 | Sửa chữ nghiêng, tên slide dưới thumbnail | `editor-chrome.css`, `CanvasStage`, `TextOverlay`, `TopBar`, `Filmstrip` | UI-01..03 |
| T2 | Contract + backend + validator web + app phụ huynh | `lesson_presentations.py`, `domain/.../presentation.py`, `canvasTypes.ts`, `lessonBlocks.ts`, `CanvasSlide.tsx` | pytest và test cũ qua, bài cũ đọc được |
| T3 | 18 font và menu font | `canvasFonts*.ts`, `useFontsReady.ts`, `bars/FontPicker.tsx` mới | UI-04..06 |
| T4 | Thanh công cụ mới | `bars/*`, `SelectionBar`, `CanvasStage`, `shortcutMap` | UI-07..15 |
| T5 | Hướng dẫn vẽ một khung/một slide | `GuideTab`, `AddPanel`, `TeacherSlidesPage`, `blocksToCanvas` | UI-16..19 |
| T6 | Tab Mẫu, Hoạt động, xem trước | `LessonsTab`, `StudioLayouts`, `ElementsTab`, `HoverPreview.tsx` mới | UI-20..24 |
| T7 | Chạy lại toàn bộ + trình chiếu | — | UI-01..29 |

Thứ tự T1 → T7. Sau mỗi bước: agent code chạy `tsc` và vitest phần liên quan → agent test chạy kịch bản trên trình duyệt → Opus đọc diff và ảnh. Lỗi trả về agent code, tối đa 3 vòng một bước, quá thì báo chủ dự án.
T2 cần dựng lại container `sketch2life-api-1` trên máy local; không có migration.

## 4. Tài liệu giao việc

- Agent code: `REV3_IMPLEMENTER_BRIEF.md`
- Agent test, đủ 29 ca: `REV3_TESTER_BRIEF.md`
- Vai trò, vòng làm việc, điều kiện qua: `REV3_REVIEW_PROTOCOL.md`

App phụ huynh: kiểm bằng unit test phần đọc và vẽ, cộng một lần mở slide trên emulator nếu máy ảo đang đăng nhập; không thì ghi "chưa kiểm".

## 5. Rủi ro
- Tên font trên điện thoại phụ huynh khác web cho tới khi app được nhúng font.
- Cắt ảnh là phần tốn công nhất của T4; nếu quá 3 vòng thì tách ra báo riêng.
- Bỏ các mục ở tab Mẫu làm một số test cũ phải sửa theo; test chỉ được sửa khi hành vi đổi đúng plan này.
