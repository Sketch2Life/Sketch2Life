# T1: chữ nghiêng và tên slide dưới thumbnail

## 1. Đã đổi gì (trong `apps/web/src/modules/teacher`)

Chữ nghiêng (brief T1):
- `canvas/CanvasStage.tsx`: `fontSynthesis: "style weight"` trên `div` ngoài cùng.
- `canvas/TextOverlay.tsx`: thêm cùng thuộc tính vào `style`.
- Không sửa `base.css`, `web-app.css`.

Tên slide:
- `canvas/TopBar.tsx`, `canvas/EditorShell.tsx`: bỏ prop `slideTitle`.
- `pages/TeacherSlidesPage.tsx`: nhãn trên thanh trên cùng chỉ còn `Slide i / n`; bỏ ô nhập tên; truyền `onRename` (một bước hoàn tác, không `mergeKey`).
- `canvas/Filmstrip.tsx`: prop `onRename`; component `NameField`; tên một dòng dưới thumbnail; đổi tên bằng bấm đúp, F2, menu ⋯ → Đổi tên; Enter/rời ô lưu, Esc bỏ; cắt khoảng trắng, tối đa 200; đang nhập thì chặn phím và không kéo slide. Bấm một lần vào tên thì chọn slide.
- `canvas/editor-chrome.css`: dải slide 120 → 140px, style tên, nút "+" giữa hai ô đặt theo tâm thumbnail, ô "+" cuối chừa chỗ bằng dòng tên, bỏ `.ed-top-slide-title`.

Test:
- Mới: `Filmstrip.test.tsx` (7 ca), `TopBar.test.tsx` (1), `CanvasStage.test.tsx` (1).
- Sửa vì hành vi đổi theo plan: menu ⋯ có thêm "Đổi tên"; các test trang (`TeacherSlidesPage.test`, `.canvas`, `.polish`, `.decks`) đọc/đổi tên qua filmstrip thay cho ô trên thanh trên; thêm `onRename` vào chỗ render `Filmstrip` (`CanvasEditor`, `chromeCss`, `chromeHooks`, `Filmstrip.cardDrop`, `Filmstrip.thumbnails`).

## 2. Lệnh và kết quả

`npx tsc --noEmit -p tsconfig.app.json`: chỉ còn 4 lỗi cũ (`teacherHttp.ts(48,3)`, `guideDrawingLogic.ts(10,7)`, `GuideStudio.tsx(8,1)`, `GuideTopics.tsx(71,198)`).

`npx vitest run src/modules/teacher src/shared` (lần cuối):

    Test Files  4 failed | 183 passed (187)
         Tests  4 failed | 1901 passed (1905)

4 ca hỏng: 2 quá thời gian (`SessionLimitGuard`, "50-operation limit"), 2 không tìm thấy phần tử tải lười (`.canvas` gallery template, `.decks` deck A). Lần chạy trước đó bộ ca hỏng khác một phần. Chạy riêng 4 file đó với `--no-file-parallelism`:

    Test Files  4 passed (4)
         Tests  130 passed (130)

Kết luận: chập chờn khi chạy cả bộ.

## 3. Khác plan

- Sửa thêm `EditorShell.tsx` (chỉ truyền tiếp `slideTitle`, không sửa thì prop chết).
- Đổi tên có cho mọi slide, kể cả slide dạng khối (ô cũ chỉ hiện với slide tự do). Với slide khối, tên cũng là tiêu đề trên slide.
- Ô tên ở chân `CanvasSlideEditor` (`showTitle`) giữ nguyên: trang giáo viên đã tắt nó.

## 4. Chưa kiểm, nhờ agent test nhìn kỹ

- **Chưa xem trên trình duyệt**: trang demo chuyển về màn đăng nhập (`/login?role=teacher`), tôi dừng, không nhập mật khẩu.
- Chữ nghiêng thật trên canvas (test chỉ kiểm thuộc tính CSS), cả Trình chiếu và ô đang sửa chữ.
- Bố cục dải slide 140px: tên không bị thanh cuộn ngang che, style toàn trang của portal không làm ô nhập cao lên, menu ⋯ (thêm một mục) không bị cắt ở màn thấp.
- Bấm đúp vào tên của slide chưa được chọn; gõ tên bằng Telex rồi Enter.

## 5. Trạng thái

XONG NHƯNG CÒN LO (chưa nhìn bằng trình duyệt).
