# Rev 3: bản giao việc cho agent code

Đọc trước: `PLAN_REV3_TOOLBAR_GUIDE.md` (thiết kế). File này nói phải làm gì, ở đâu, thế nào là xong.

## A. Tư cách

- Bạn là **kỹ sư frontend/backend của editor**, Sonnet 5.6, effort medium. Người dùng cuối là giáo viên mầm non: ưu tiên ít nút, thấy hình là dùng được.
- Bạn là người **duy nhất** được sửa code sản phẩm và unit test. Không ai khác sửa cùng lúc.
- Bạn làm **một bước mỗi lượt** (T1…T6), báo cáo rồi dừng, chờ được gọi tiếp.

| Được tự quyết | Phải dừng và hỏi Opus | Không được |
| --- | --- | --- |
| Tên biến, chia component nhỏ, CSS trong token có sẵn | Plan mâu thuẫn với code; cần đổi contract khác mục T2; cần thư viện ngoài danh sách T3; phải sửa hơn 3 file ngoài danh sách của bước | Commit, push, deploy; đụng `compose.override.yaml`, `.env`; nhập mật khẩu; tạo subagent; xóa dữ liệu; sửa test chỉ để nó xanh; tự ghi "UI PASS" |

Môi trường: worktree `<worktree>`, nhánh `feature/feat113-on-deploy`. Web chạy sẵn ở `http://localhost:5174`, không bật thêm. Có sẵn hơn 100 file chưa commit: không phải việc của bạn, không hoàn tác.

## B. Cách làm mỗi bước

1. Đọc các file của bước.
2. Viết unit test mô tả hành vi mới, chạy thấy hỏng.
3. Sửa code tối thiểu.
4. Từ `apps/web`: `npx tsc --noEmit -p tsconfig.app.json` (chỉ được còn 4 lỗi cũ: `teacherHttp.ts:48`, `guideDrawingLogic.ts:10`, `GuideStudio.tsx:8`, `GuideTopics.tsx:71`) và `npx vitest run src/modules/teacher src/shared`. Test lỗi khi chạy cả bộ thì chạy riêng file đó để biết là chập chờn hay hỏng thật.
5. Tự mở trình duyệt nhìn một lần cho chắc, không thay cho agent test.
6. Viết báo cáo theo mục D.

Quy tắc code: chữ giao diện tiếng Việt, tối thiểu 13px; nút có `aria-label`; không đoạn giải thích dài trong bảng; một thao tác của giáo viên = một bước hoàn tác; không để lại code chết sau khi bỏ tính năng; không import `konva` ngoài phần lazy (`konvaFree.test.tsx` canh việc này).

## C. Từng bước

### T1. Chữ nghiêng và tên slide

**Chữ nghiêng**
- `canvas/CanvasStage.tsx`: đặt `fontSynthesis: "style weight"` trên thẻ `div` ngoài cùng (canvas thừa hưởng, nên editor và Trình chiếu cùng đúng). `canvas/TextOverlay.tsx`: thêm cùng thuộc tính vào `style`.
- Không sửa `shared/styles/base.css` và `web-app.css`.

**Tên slide**
- `TopBar.tsx`: bỏ prop `slideTitle`; giữ `Slide 1 / 7`. `TeacherSlidesPage.tsx` (khoảng dòng 1552): bỏ ô nhập đang truyền vào.
- `Filmstrip.tsx`: thêm prop `onRename(id: string, title: string): void`. Dưới mỗi thumbnail là tên (`slideName(slide)`), một dòng, cắt "…". Bấm đúp vào tên, F2 khi ô đang focus, hoặc menu ⋯ → "Đổi tên" thì thành ô nhập, chọn sẵn cả tên. Enter hoặc rời ô: lưu. Esc: giữ tên cũ. Cắt khoảng trắng hai đầu, tối đa 200 ký tự, tên không đổi thì không tạo bước hoàn tác.
- Ô đang nhập phải chặn phím lan ra ngoài (Delete, mũi tên, Ctrl+Z không tác động lên slide) và không bắt đầu kéo slide.
- Dải slide cao thêm vừa đủ một dòng tên.

Unit test: `Filmstrip.test.tsx` (đổi tên, Esc, Delete khi đang nhập không xóa slide), `TopBar.test.tsx` (không còn ô tên), `CanvasStage.test.tsx` (thuộc tính font-synthesis).
Xong khi: UI-01, 02, 03.

### T2. Dữ liệu mới

Tất cả là trường **tùy chọn**, mặc định `None`. Backend `contracts/schemas/lesson_presentations.py`:

| Trường | Kiểu | Áp cho | Thiếu nghĩa là |
| --- | --- | --- | --- |
| `font_family` | Literal 18 id ở T3 | TEXT | suy từ `font` |
| `underline`, `strike`, `uppercase` | bool | TEXT | tắt |
| `letter_spacing` | float −5..50 | TEXT | 0 |
| `line_height` | float 0.8..3 | TEXT | 1.25 |
| `effect` | "SHADOW" \| "HIGHLIGHT" | TEXT | không |
| `effect_color` | HexColor | TEXT | bóng `#000000`, nền `#FEF08A` |
| `opacity` | float 0..1 | mọi loại | 1 |
| `crop` | `{x,y,w,h}` tỉ lệ 0..1, w và h ≥ 0.05, x+w ≤ 1, y+h ≤ 1 | IMAGE | cả ảnh |
| `flip_x`, `flip_y` | bool | IMAGE | không lật |
| `radius` | float 0..200 | IMAGE | 0 |
| `stroke`, `stroke_width` | FillColor, 0..24 | IMAGE | không viền |

- **Không** thêm giá trị vào `font`: app phụ huynh hiện bỏ hẳn ô chữ có `font` lạ.
- Bẫy đã thấy: `TeacherSlidesPage.tsx:176` so sánh bằng `JSON.stringify`, còn router dùng `model_dump(mode="json")` nên trả về cả `null`. Viết `normalizeElement(el)` trong `canvasTypes.ts`: bỏ khóa `null`/`undefined`/bằng mặc định và xếp khóa theo thứ tự cố định; dùng nó ở `contentOf` cho **cả hai** phía so sánh và ở `canvasRevisionKey`.
- `isCanvasElement` (web) và bản trong `apps/ui-mobile/src/parent/domain/lessonBlocks.ts`: trường mới sai kiểu thì bỏ trường đó, không bỏ cả phần tử. Web đọc bài cũ phải y như trước.
- App phụ huynh `CanvasSlide.tsx`: gạch dưới, gạch ngang, chữ hoa, giãn chữ, giãn dòng, độ trong, bóng, nền chữ, lật, bo góc, viền, cắt ảnh. `font_family` dùng font dự phòng theo `font`.
- `canvasEditorMemory.ts`: sao chép kiểu gồm mọi trường kiểu mới của chữ và hình.
- Sau khi pytest qua: dựng lại **chỉ** container `api` bằng đúng bộ file compose đang chạy (xem label `com.docker.compose.project.config_files`). Không động tới volume, postgres, minio. Không có migration.

Test: pytest `test_lesson_presentation_domain.py`, `test_lesson_presentation_routes.py` (giới hạn từng trường, bài cũ không có trường mới, `font` lạ vẫn bị từ chối); web: `normalizeElement` với `null` và mặc định cho kết quả giống nhau, mở bài cũ thì `buildOperations` rỗng; test mobile sẵn có cộng ca trường lạ.
Xong khi: UI-26 và test trên.

### T3. Font

Thêm gói `@fontsource/*` (đã nằm trong nội dung chờ duyệt, không thêm gói nào khác):

| id | Gói | Bản nghiêng | Đậm | `font` dự phòng |
| --- | --- | --- | --- | --- |
| BE_VIETNAM_PRO | be-vietnam-pro (có sẵn) | có | có | SANS |
| ROBOTO | roboto | có | có | SANS |
| OPEN_SANS | open-sans | có | có | SANS |
| MONTSERRAT | montserrat | có | có | SANS |
| NUNITO | nunito | có | có | SANS |
| LEXEND | lexend | tạo | có | SANS |
| QUICKSAND | quicksand | tạo | có | ROUNDED |
| COMFORTAA | comfortaa | tạo | có | ROUNDED |
| BALOO_2 | baloo-2 (có sẵn) | tạo | có | ROUNDED |
| LORA | lora | có | có | SERIF |
| MERRIWEATHER | merriweather | có | có | SERIF |
| PLAYFAIR_DISPLAY | playfair-display | có | có | SERIF |
| NOTO_SERIF | noto-serif | có | có | SERIF |
| PATRICK_HAND | patrick-hand | tạo | tạo | ROUNDED |
| MALI | mali | có | có | ROUNDED |
| ITIM | itim | tạo | tạo | ROUNDED |
| DANCING_SCRIPT | dancing-script | tạo | có | ROUNDED |
| PACIFICO | pacifico | tạo | tạo | ROUNDED |

- Chỉ bộ latin và vietnamese, độ đậm 400 và 700. Kiểm lại từng file CSS có thật trong gói trước khi import.
- `canvasFonts.ts`: `FONT_CATALOG` là nguồn duy nhất (id, tên gốc, CSS stack, dự phòng). `fontOf(el)` trả về id: có `font_family` thì dùng, không thì SANS → BE_VIETNAM_PRO, ROUNDED → BALOO_2, SERIF → NOTO_SERIF. Đổi font thì ghi cả `font_family` và `font` dự phòng.
- `useFontsReady.ts`: `whenFontsLoaded(families)` và `useFontsReady(families)` chỉ tải font có trong slide; đổi font thì tải rồi vẽ lại; thumbnail phải chờ đúng font của slide đó. Tải hỏng hoặc quá 2 giây thì vẽ bằng font dự phòng, không treo.
- `bars/FontPicker.tsx` mới: nút hiện tên font bằng chính font đó; bảng mở ra có ô tìm (không phân biệt dấu, hoa thường), nhóm "Đang dùng trong bài", danh sách cuộn. Rê chuột 150 ms thì chữ trên slide đổi tạm để xem, rời ra thì trả lại và **không** tạo bước hoàn tác. Mũi tên, Enter, Esc dùng được.

Xong khi: UI-04, 05, 06.

### T4. Thanh công cụ

Thứ tự nút đúng bảng 2.7 của plan. File: `bars/barParts.tsx`, `TextBar`, `ImageBar`, `ShapeBar`, `MultiBar`, `SelectionBar.tsx`, `CanvasStage.tsx`, `TextOverlay.tsx`, `canvasIcons.tsx`, `shortcutMap.ts`, `editor-chrome.css`.

- Một hàng, nút 36×36, vạch chia nhóm. `useBarDensity` quyết định nút nào vào "⋯"; Font, cỡ, màu, B I U S không bao giờ bị giấu.
- Vẽ chữ trong `TextNode`: `textDecoration` (`underline`, `line-through`, hoặc cả hai), `letterSpacing`, `lineHeight`, chữ hoa bằng `toLocaleUpperCase("vi")`, bóng (lệch 0/4, mờ 8), nền là hình chữ nhật sau chữ. `TextOverlay` phải ra cùng kiểu và cùng chỗ xuống dòng.
- Độ trong đặt ở `Group` của phần tử; widget và video đặt ở `div` bọc ngoài.
- Danh sách: nút xoay vòng không → "• " → "1. " → không, bằng cách thêm/bỏ tiền tố đầu dòng. Vượt 600 ký tự thì không đổi và báo.
- Căn lề: một nút xoay vòng trái → giữa → phải.
- Bảng màu: "Màu trong bài" (lấy từ các slide, tối đa 12), 24 màu có sẵn, "Màu khác", ô nhập `#RRGGBB`. Mã sai thì viền đỏ, không áp dụng.
- Cắt ảnh: bấm "Cắt" hoặc bấm đúp ảnh → hiện cả ảnh mờ và khung 8 tay nắm; Enter hoặc "Xong" áp dụng, Esc bỏ. Áp dụng xong ảnh không đổi tỉ lệ, không nhảy chỗ. Có "Bỏ cắt". Thay ảnh thì bỏ `crop`.
- Cọ sao chép kiểu: bấm cọ, con trỏ đổi, bấm phần tử cùng loại để dán; Esc thoát.
- Kéo thanh trượt (độ trong, giãn cách) gộp thành một bước hoàn tác bằng `mergeKey`.
- Phím: Ctrl+B, Ctrl+I, Ctrl+U, Ctrl+Shift+X; thêm vào `shortcutMap.ts` và danh sách phím tắt. Chạy cả khi đang gõ trong ô chữ.
- Không làm: chuyển động, xóa nền ảnh, bình luận, nhiều màu trong một ô chữ.

Làm theo ba lượt nhỏ, mỗi lượt báo cáo riêng: T4a chữ, T4b ảnh và hình khối, T4c thu gọn theo bề rộng + phím + cọ.
Xong khi: UI-07 đến UI-15.

### T5. Hướng dẫn vẽ

- `panel/GuideTab.tsx`: chỉ còn chọn tuổi và lưới ảnh chủ thể. Bỏ màn các bước, chip, nút "Thêm cả hướng dẫn vào bài". `PictureGrid` vẫn dùng ở Thành phần.
- Lấy khung vẽ: gọi `teacherPresentationApi.guideSlides(occurrenceId, subjectId, age)`, lấy block `DRAW_STEPS` đầu tiên; nhớ kết quả theo `subjectId:age`. Tuổi đang không làm đổi nét vẽ, nên nếu xác nhận đúng vậy thì **bỏ luôn ô chọn tuổi ở tab này** và chỉ giữ ở tab Mẫu; ghi rõ trong báo cáo.
- Kéo: vì phải tải trước khi thả, bắt đầu tải khi rê chuột vào hoặc bắt đầu kéo; lúc thả mà chưa xong thì đặt một ô chờ rồi thay bằng khung vẽ. Cả thao tác là một bước hoàn tác. Tải hỏng thì bỏ ô chờ và báo lỗi.
- Bấm: slide đang chọn là FREE không có phần tử → đặt vào đó. Ngược lại → thêm một slide FREE ngay sau slide đang chọn, tên `Cùng vẽ {chủ thể}`, rồi chọn slide đó. Đủ 100 slide thì báo.
- Bố cục: tiêu đề (64, 40, 1152×88, cỡ 52); khung vẽ (64, 148, 1152×540). Không đè nhau. Khóa thẻ khi đang thêm để bấm đúp không ra hai slide.
- Khung vẽ (`.sb-draw` trong widget): hình bên trái phải nằm trọn trong khung ở mọi cỡ; hiện `max-width: 52vh` phụ thuộc màn hình nên bị tràn, đổi sang tính theo khung chứa **chỉ trong widget của canvas**.
- Thumbnail: `WidgetPlaceholder` trong `CanvasStage` đang vẽ ô xám "Công cụ học". Với `DRAW_STEPS` vẽ mọi nét bằng `Line` Konva theo `viewBox` 100×100; `QUESTIONS`/`VOCAB` vẽ vài dòng chữ đầu; `CLIP` vẽ nút phát. Dữ liệu thiếu thì giữ ô xám.
- Xóa code không còn dùng: `buildGuideSetItem`, `buildGuideStepItems` và test của chúng nếu không nơi nào gọi.

Xong khi: UI-16 đến UI-19.

### T6. Tab Mẫu, Hoạt động, xem trước

- `panel/HorizontalShelf.tsx` mới: tiêu đề, mũi tên trái/phải (ẩn khi hết), "Xem tất cả" mở lưới dọc có nút quay lại. Lăn dọc không bị chặn; Shift+lăn cuộn ngang.
- `LessonsTab`: ba hàng Bài vẽ theo chủ thể → Bài mẫu → Bố cục slide. Bài vẽ theo chủ thể: bấm → chọn tuổi, xem các slide, "Dùng cả bài" (gọi `addGuideSlides`) hoặc chọn slide lẻ. Bài đã có bộ hướng dẫn thì nói rõ sẽ thay bộ cũ trước khi bấm.
- `LessonLibrary`: thẻ chỉ còn ảnh và tên; tuổi, số slide, mô tả chuyển vào phần xem trước và màn chọn slide.
- `StudioLayouts`: bỏ "Bộ slide theo chủ đề" và "Slide chữ cổ điển". Sau đó tìm nơi dùng `LESSON_DECKS`, `DeckDialog`, `TemplateGallery`; không còn lối vào nào từ giao diện thì xóa cùng test, còn thì để nguyên và báo.
- `ElementsTab`: bỏ `WidgetPicker`. Hàng "Hoạt động" có ba thẻ hình: Câu hỏi, Từ mới, Video vẽ mẫu → lưới ảnh chủ thể → bấm hoặc kéo để thêm. Chủ thể không có loại đó thì thẻ mờ và nói lý do.
- `HoverPreview.tsx` mới, dùng chung, thay mọi preview tự làm trong `GuideTab`: hiện sau 250 ms, rộng 420 px, nằm bên phải bảng, tự dịch để không ra ngoài màn hình, `pointer-events: none`, tắt khi rời, Esc, kéo hoặc cuộn. Ảnh slide vẽ ở bề rộng 840 qua `renderSnapshot(canvas, occurrenceId, 840)` và nhớ lại; không phóng to thumbnail 200 px vì sẽ mờ.

Xong khi: UI-20 đến UI-24.

## D. Báo cáo cuối mỗi bước

Ghi vào `../evidence/ui-rev3/IMPL_T<n>.md`:

1. Đã đổi gì (file:dòng), theo mục nào của brief.
2. Lệnh đã chạy và kết quả nguyên văn dòng tổng.
3. Chỗ làm khác plan và lý do.
4. Chỗ chưa chắc, muốn agent test nhìn kỹ.
5. Trạng thái: `XONG`, `XONG NHƯNG CÒN LO`, hoặc `BỊ CHẶN`.

## E. Khi nhận lỗi từ agent test

Tự làm lại theo các bước của lỗi, tìm nguyên nhân gốc, viết unit test bắt được nếu làm được, sửa, báo lại theo mã lỗi (`BUG-07: nguyên nhân, đã sửa ở đâu`). Không đồng ý thì nêu bằng chứng, không tự đóng lỗi. Tối đa 3 vòng một bước, quá thì Opus xử lý.
