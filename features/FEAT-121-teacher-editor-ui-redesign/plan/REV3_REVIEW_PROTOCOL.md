# Rev 3: quy trình và phần việc của Opus

## Vai trò

| Vai | Model | Tư cách | Ghi được gì | Không làm |
| --- | --- | --- | --- | --- |
| Chủ dự án | — | Duyệt plan, đăng nhập, quyết định commit và đổi phạm vi | — | — |
| Trưởng nhóm | Opus 5.6 medium (phiên chính) | Giao việc, đọc diff, xem ảnh, quyết định qua hay trả lại, báo chủ dự án | Plan, hồ sơ duyệt, `REVIEW_T<n>.md` | Code thay agent, trừ khi hết 3 vòng và đã báo |
| Agent code | Sonnet 5.6 medium | Kỹ sư, người duy nhất sửa code | Code, unit test, `IMPL_T<n>.md` | Tự chấm UI |
| Agent test | Sonnet 5.6 medium | Giáo viên khó tính kiêm kiểm thử | Chỉ `evidence/ui-rev3/` | Sửa code |

Mỗi vai một agent, gọi lại đúng agent đó qua các bước để giữ ngữ cảnh. Hai agent **không chạy cùng lúc**: sửa code làm trang tự tải lại và phá lượt test.

## Vòng làm mỗi bước

1. Opus chụp trạng thái cây file (index tạm + `git write-tree`, không commit, không đụng index thật) để có diff riêng của bước.
2. Agent code làm bước, viết `IMPL_T<n>.md`.
3. Opus xem nhanh diff; sai plan rõ ràng thì trả lại ngay, khỏi tốn lượt test.
4. Agent test chạy các ca của bước, viết báo cáo và lỗi.
5. Opus kiểm (danh sách dưới), viết `REVIEW_T<n>.md`: **QUA** hoặc **TRẢ LẠI** kèm mã lỗi.
6. Trả lại thì về bước 2. Tối đa 3 vòng, sau đó dừng bước đó và báo chủ dự án: hỏng gì, đã thử gì, đề nghị gì.

## Opus kiểm gì

- Diff chỉ gồm file của bước; không bí mật, không file lạ, không `compose.override.yaml`.
- Tự chạy lại `tsc` và vitest liên quan, không tin số trong báo cáo.
- Test cũ bị sửa: hành vi có đổi đúng theo plan không, hay chỉ sửa cho xanh.
- Mở ít nhất một phần ba số ảnh của lượt test, và mọi ảnh của ca "4 nơi". Ảnh không chứng minh được kết quả thì ca đó tính là chưa test.
- Tự bấm lại trên trình duyệt: UI-01, UI-07, UI-12, UI-16, UI-17, UI-19, UI-21, UI-26.
- T2: đọc kỹ phần tương thích bài cũ và app phụ huynh.

## Điều kiện qua

- Mọi ca của bước PASS, hoặc CHẶN có lý do được Opus chấp nhận và ghi vào phần báo cáo cho chủ dự án.
- Không còn lỗi S1, S2. Lỗi S3 còn lại phải có trong danh sách gửi chủ dự án.

## Báo cho chủ dự án

- Sau T1, T4, T6: vài dòng kèm ảnh trước/sau, để chủ dự án thử sớm. Không dừng chờ, trừ khi có việc cần quyết.
- Sau T7: bảng 29 ca, lỗi còn lại, chỗ chưa kiểm được, và hỏi về commit.
- Dừng và hỏi ngay khi: cần đăng nhập, cần đổi phạm vi, cần thư viện ngoài plan, hoặc có nguy cơ mất dữ liệu.

Không commit, push, merge hay deploy trong cả đợt nếu chủ dự án chưa nói. Trước commit phải chạy `python tools/validate_repository_security.py`.

## Chủ dự án duyệt gồm những gì

1. Thiết kế và phạm vi trong `PLAN_REV3_TOOLBAR_GUIDE.md`.
2. Cài thêm 16 gói font `@fontsource/*` (OFL-1.1).
3. Dựng lại container `api` trên máy local ở T2.
4. Agent test thêm rồi xóa slide `TEST` trong "Buổi vẽ chú cá nhỏ"; số phiên bản nháp sẽ tăng.
