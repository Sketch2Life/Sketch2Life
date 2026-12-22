# FEAT-121: làm lại giao diện trình soạn slide giáo viên

Trạng thái: P1 APPROVED (revision 2), P2–P4 chờ duyệt. Research: `../research/RESEARCH.md`. Mock: `../evidence/mock/editor-mock.html`.

## 1. Mục tiêu

Giáo viên mầm non mở editor là biết thêm gì ở đâu, sửa gì ở đâu, đọc được mọi chữ.

Ba quy tắc, mọi màn hình phải theo:
1. **Trái = thêm nội dung. Trên = sửa thứ đang chọn. Dưới = quản lý slide.** Không công cụ nào nằm ở hai chỗ.
2. Một loại trình soạn, một bộ công cụ.
3. Chữ giao diện tối thiểu 13px; không đoạn giải thích dài; không hình giữ chỗ giả.

## 2. Bố cục mới

```
┌──────────────────────────────────────────────────────────────────────┐
│ ✕  Tên buổi · Slide 4/15     ↶ ↷  Đã lưu   [Tệp ▾] [▶ Trình chiếu] [Lưu] │ 56px
├─────┬──────────────┬─────────────────────────────────────────────────┤
│Mẫu  │ Panel 300px  │     ( thanh công cụ nổi, chỉ khi chọn )         │
│Thành│ (thu vào     │            ┌───────────────────────┐            │
│phần │  được)       │            │      Slide 16:9       │            │
│Văn  │              │            └───────────────────────┘            │
│bản  │              │                                                 │
│Tải  │              │                                                 │
│lên  │              │                                                 │
│Hướng│              │                                                 │
│ dẫn │              │                                                 │
├─────┴──────────────┴─────────────────────────────────────────────────┤
│ [1][2][3][4▣][5][6] [+]        thumbnail thật 144×81, số ở góc       │ 104px
│ Ghi chú         ──●── 68%   Vừa khung   4/15   Lưới   Toàn màn hình  │ 40px
└──────────────────────────────────────────────────────────────────────┘
```

### 2.1 Rail: 5 tab (bỏ "Khối chữ")

| Tab | Trong đó |
| --- | --- |
| Mẫu | Bài mẫu, bố cục slide |
| Thành phần | Ô danh mục có hình: Hình khối, Câu hỏi, Từ mới, An toàn, Danh sách |
| Văn bản | Nút lớn "Thêm ô văn bản" + 3 kiểu mẫu đúng cỡ chữ (như Canva) |
| Tải lên | "Tải ảnh lên", tab Ảnh / Video (link), lưới ảnh đã tải |
| Hướng dẫn vẽ | Lưới chủ thể, hover xem trước, các bước |

Panel có tay gạt thu vào; slide tự co cho vừa. Không đoạn giải thích trong panel.

### 2.2 Thanh công cụ: viên nổi giữa, phía trên slide

Không chọn gì thì **không có thanh**. Bấm vào nền slide thì thanh của trang hiện ra.

| Đang chọn | Nội dung, trái → phải |
| --- | --- |
| Nền slide | Màu nền, Áp dụng cho mọi slide |
| Chữ | phông, cỡ (− n +), màu, B, I, căn lề, Vị trí, cọ sao chép kiểu |
| Hình khối | màu tô, viền, độ dày, bo góc, Vị trí, cọ sao chép kiểu |
| Ảnh | Thay ảnh, mô tả ảnh, Vị trí |
| Video | Đổi link, Vị trí |
| Nhiều | Căn, phân bố, Vị trí |

**Thanh nổi nhỏ** sát phần tử đang chọn: khóa, nhân đôi, xóa, ⋯. Ba nút này không lặp trên thanh công cụ.

U, S, danh sách, khoảng cách chữ, cắt ảnh, lật, hiệu ứng của Canva chưa có trong dữ liệu slide nên không đưa vào (mục 6).

### 2.3 Một trình soạn cho mọi slide

Vấn đề: slide chữ (khối) và slide tự do là hai editor khác nhau.

- Slide mới luôn là slide tự do.
- Slide chữ cũ: hiển thị **đúng như khi trình chiếu**, thanh công cụ chỉ có nút **"Sửa tự do"**. Bấm thì đổi thành slide tự do (chữ → hộp chữ, ảnh → ảnh, câu hỏi/từ mới/an toàn → học liệu), hoàn tác được. Sửa nội dung kiểu cũ vẫn làm được trực tiếp trên trang.
- Không tự đổi hàng loạt. Bản gốc còn nguyên trong revision trước.
- Rủi ro cần kiểm tra ở bước P2: có khối nào không có phần tử canvas tương đương (ví dụ khối "vẽ theo bước" có lớp đánh dấu trên ảnh, nút clip). Khối đó giữ nguyên, nút "Sửa tự do" bị tắt kèm lý do.

### 2.4 Filmstrip

- Thumbnail là hình render thật của slide, cả slide chữ (thu nhỏ từ chính component trình chiếu). Bỏ vạch xám, ô tím, nhãn loại slide.
- 144×81; tên slide hiện khi hover.
- Lăn chuột cuộn ngang (đã có), kéo đổi thứ tự, chuột phải: nhân đôi, xóa, thêm sau.
- Thêm chế độ lưới (xem mọi slide, kéo đổi chỗ).

### 2.5 Menu Tệp

Nhập PPTX · Xuất PDF · Xuất PPTX.

## 3. Thao tác

| Thao tác | PowerPoint | Canva | Hệ thống | Việc cần làm |
| --- | --- | --- | --- | --- |
| Thêm chữ | Insert > Text box | T | T | Nút `+ Chữ` trên thanh |
| Sửa chữ | Enter / bấm | bấm đúp | Enter | Kiểm tra bấm đúp |
| Nhân đôi | Ctrl+D, Ctrl+kéo | Ctrl+D | Ctrl+D, Alt+kéo | Thêm Ctrl+kéo |
| Sao chép/dán | Ctrl+C/V | Ctrl+C/V | có | Dán ảnh từ clipboard: kiểm tra trên máy thật |
| Sao chép kiểu | Ctrl+Shift+C/V | Ctrl+Alt+C | Ctrl+Alt+C/V | Giữ; thêm nút cọ trên thanh |
| Khóa | — | Alt+Shift+L | Ctrl+L | Thêm Alt+Shift+L |
| Lớp | Ctrl+Shift+[ ] | menu Lớp | Ctrl+[ ] | Giữ |
| Zoom | Ctrl+lăn | Ctrl+lăn | có ở slide tự do | Một kiểu cho mọi slide |
| Slide mới | Ctrl+M | Ctrl+Enter | nút + | Thêm Ctrl+Enter |
| Nhân đôi slide | Ctrl+Shift+D | menu | menu | Thêm phím |
| Đổi thứ tự slide | Ctrl+↑↓ | kéo | kéo, Alt+←→ | Giữ |
| Trình chiếu | F5 | — | nút | Không chiếm F5 (tải lại trang), giữ nút |

## 4. Nhập và xuất (đợt riêng, cần thêm thư viện)

- **Nhập PPTX** (`jszip`, chạy trong trình duyệt): chữ, ảnh, hình cơ bản, vị trí, màu nền → slide tự do. Canva không có đường nối trực tiếp; giáo viên xuất PPTX từ Canva rồi nhập. Bỏ: chart, SmartArt, animation, phông lạ. Hiện báo cáo "đã bỏ gì" trước khi thêm. Giới hạn: 50 MB, 100 slide (bằng giới hạn deck), ≤60 phần tử mỗi slide, ảnh đi qua đường tải lên hiện có.
- **Xuất PDF** (`jspdf`): mỗi slide một trang ảnh, video thành ảnh kèm link.
- **Xuất PPTX** (`pptxgenjs`): chữ và hình sửa được trong PowerPoint; học liệu xuất thành ảnh.
- An toàn: file nhập là dữ liệu không tin cậy; chặn zip bomb, không đọc link ngoài, không chạy macro.

## 5. Các đợt và nghiệm thu

| Đợt | Việc | Nghiệm thu |
| --- | --- | --- |
| P1 Bố cục | Rail 5 tab, thanh công cụ nổi theo bảng 2.2, thanh nổi trên phần tử, hàng đáy có zoom, menu Tệp (chưa có nhập/xuất thì chưa hiện), cỡ chữ ≥13px | Ảnh chụp 1280×800 và 1440×900 khớp mock; không công cụ nào xuất hiện hai nơi; không cuộn ngang |
| P2 Một trình soạn | Đổi slide chữ sang tự do, xem trước đúng | Đổi 15 slide của bài "chú cá nhỏ", hình giống trình chiếu; hoàn tác trả lại đúng; test hợp đồng lưu qua |
| P3 Filmstrip + phím | Thumbnail thật, lưới, phím ở mục 3 | Đọc được tiêu đề trên thumbnail; 15 slide không giật khi cuộn |
| P4 Nhập/xuất | Mục 4 | 3 file mẫu (Canva, PowerPoint, Google Slides) nhập được; PDF và PPTX mở được |

Mỗi đợt: test trước, `tsc`, `vitest`, kiểm tra trên trình duyệt thật, gửi ảnh cho bạn duyệt rồi mới sang đợt sau.

## 6. Ngoài phạm vi

Phông mới, gạch chân/danh sách trong hộp chữ, tải video file, hiệu ứng chuyển cảnh, cộng tác nhiều người (đều cần đổi backend và mobile).

## 7. Cần bạn chốt

1. Giữ tab Văn bản như Canva, chỉ bỏ tab Khối chữ? (đề xuất: giữ. Canva thật có tab Văn bản; thanh công cụ chỉ để sửa chữ đang chọn.)
2. Slide chữ cũ đổi bằng nút "Sửa tự do", không tự đổi? (đề xuất: có)
3. Làm P4 nhập/xuất, thêm 3 thư viện? (đề xuất: có, sau P1–P3)
