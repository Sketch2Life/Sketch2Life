# Kế hoạch FEAT-115 — bản 2: trang chủ một nút, Cài đặt theo chuẩn, Nhóm phụ huynh chi tiết

- Status: APPROVED (2026-12-07, "Duyệt theo đề xuất"); implementation IN_PROGRESS
- Plan revision: 2 (bản 1 đã duyệt và đã code xong, lưu ở `PLAN_REV1.md`)
- Implementation status: NOT_STARTED

## 1. Vì sao làm

Yêu cầu của chủ dự án ngày 2026-12-07:
- Trang chủ chỉ để **một nút chụp**, nhiều nút dễ rối.
- **Tối ưu Cài đặt** và rà lại UI trong Cài đặt cho đúng chuẩn quốc tế.
- **Nhóm phụ huynh** cần hiện chi tiết hơn.

## 2. Chuẩn tham chiếu (đã research)

| Nguồn | Điều dùng cho app này |
|---|---|
| Apple HIG – Settings | Ít mục nhất có thể, mặc định tốt. Không lặp lại cài đặt của hệ thống. Tùy chọn của một tác vụ để ngay trong tác vụ đó. |
| Apple HIG – Lists and tables | Danh sách nhóm có tiêu đề nhóm và khoảng cách giữa nhóm. Mũi tên ">" cho mục mở trang con. |
| Apple HIG – Toggles | Công tắc chỉ dùng cho hai giá trị đối lập (bật/tắt). |
| Android – App settings pattern | Cài đặt gọn, dễ đoán. Chỉ để mục ít dùng. Mục hay dùng để gần tính năng. Dùng list hoặc list-detail. Hiện giá trị hiện tại ở dòng phụ. |
| Android platform settings guidelines | Mỗi màn hình không quá 10–15 mục. Tên nhóm cụ thể, không dùng "Khác" hay "Chung". Công tắc thay cho checkbox. |
| Apple HIG – Tab bars | Thanh tab dùng để **điều hướng giữa các khu**, không dùng làm nút hành động. |
| WCAG 2.2 – 2.5.8 (AA) | Vùng bấm tối thiểu 24×24. App giữ 44×44 (iOS) và 48dp (Android), cao hơn chuẩn AA. |
| App Store 5.1.1(v) | App cho tạo tài khoản thì phải cho **xóa tài khoản ngay trong app**, đặt ở phần tài khoản, dễ tìm. |
| Google Play – Account deletion | Phải có đường xóa tài khoản trong app **và** một link web để yêu cầu xóa. Khai báo trong Data safety. |

## 3. Hiện trạng (đọc code và chụp emulator)

**Trang chủ có 3 lối chụp cùng lúc:** nút "Chụp tranh" trên ảnh, nút chọn ảnh thư viện, và nút camera tròn giữa thanh tab. Màn chụp (`CaptureScreen`) vốn đã có sẵn "Chọn từ thư viện".

**Cài đặt (`ProfileScreen`) dài và lẫn nhiều loại việc:**
- Thẻ lượt video to chiếm nửa màn hình đầu.
- Hồ sơ bé có nút "Dùng hồ sơ này". Nút này trùng với chip chọn bé ở trang chủ.
- Có link "Sửa / Yêu cầu xóa" và các khối giải thích đồng ý dữ liệu dài.
- Có chữ kỹ thuật như "Nhóm 36-71, phiên bản 1" (đọc trong accessibility label).
- Không có tiêu đề nhóm, chỉ có các khối trắng.
- **Thiếu các mục chuẩn:** xóa tài khoản, chính sách quyền riêng tư, điều khoản, trợ giúp/liên hệ, phiên bản app.
- Đăng xuất là text link nằm lẻ loi.

**Nhóm phụ huynh (`ParentGroupsScreen`):**
- Mỗi thẻ chỉ ghi "Nhóm phụ huynh" + trạng thái + ngày. **Không có tên nhóm, không có tên trường.**
- API `ParentGroupMembershipV1` hiện chỉ trả id, trạng thái và ngày. Trong khi đó DB có sẵn:
  - `be1_parent_groups.display_name`
  - `be1_organizations.display_name`
  - số thành viên (`ParentGroupV1.member_count`, hiện chỉ có ở API phía trường)
  - các giáo án chia sẻ cho nhóm (`lesson.access_grants` với `audience_kind = 'PARENT_GROUP'`)
- Chưa có chức năng rời nhóm.

**Backend:** chưa có route xóa tài khoản Parent, cũng chưa có route xuất dữ liệu.

## 4. Phạm vi

### Phần A — Trang chủ một nút (chỉ sửa mobile)

1. Ảnh chính chỉ còn **một nút lớn "Chụp tranh"**. Bỏ nút thư viện, vì màn chụp đã có lựa chọn này.
2. Bỏ nút camera tròn giữa thanh tab. Thanh tab còn 4 khu: Trang chủ · Giáo án · Truyện · Cài đặt. Lý do: theo HIG, tab chỉ dùng để điều hướng.
   - Khi đang có buổi dở, thẻ "Tiếp tục" ở trang chủ là lối quay lại.
   - Phương án thay thế (mục 7, câu 1): giữ nút tròn ở thanh tab và bỏ nút trên ảnh.
3. Giữ nguyên các phần khác: video gần đây, giáo án, lối tắt.

### Phần B — Cài đặt theo chuẩn (chủ yếu mobile)

Bố cục mới. Danh sách có nhóm, mỗi nhóm có tiêu đề, mục mở trang con có ">", giá trị hiện ở dòng phụ, không quá 12 mục:

```
Cài đặt
┌ [H]  Đỗ ...  ·  email@...                         > ┐   → Tài khoản
└─────────────────────────────────────────────────────┘
HỒ SƠ CỦA BÉ
 (T) Test 4t   (H) Heo3D 4t8th   (+) Thêm bé            → bấm bé: trang "Hồ sơ bé"
GÓI VÀ LƯỢT VIDEO
 🎬 Lượt tạo video                    101 còn lại  >   → trang Lượt (đã có)
GIA ĐÌNH VÀ TRƯỜNG
 👥 Nhóm phụ huynh                    1 lời mời •  >
ỨNG DỤNG
 🔔 Thông báo                          3 chưa đọc  >
 🪄 Gợi ý nét vẽ                            [bật]
HỖ TRỢ
 ❓ Trợ giúp và liên hệ                              >
 🔒 Chính sách quyền riêng tư                        >
 📄 Điều khoản sử dụng                               >
 ℹ  Phiên bản                                  1.x.x
          [ Đăng xuất ]
```

1. **Thẻ tài khoản ở đầu trang:** chữ cái đầu, tên và email. Bấm vào mở "Tài khoản".
2. **Trang Tài khoản:** đổi mật khẩu (đã có), và thêm "Xóa tài khoản" ở cuối trang, màu cảnh báo, hỏi xác nhận hai bước. Cần backend (Phần D).
3. **Trang "Hồ sơ bé" mới** (bấm vào avatar một bé). Gom vào một chỗ:
   - Sửa hồ sơ
   - Ghi chú về bé
   - Giáo viên (trang gộp từ bản 1)
   - Trạng thái đồng ý dữ liệu, rút gọn thành một dòng
   - "Xóa hồ sơ" ở cuối trang

   Sau thay đổi này, Cài đặt không còn nút "Dùng hồ sơ này" và các khối giải thích dài. Việc chọn bé chỉ làm ở chip trên trang chủ.
4. **Lượt video:** đổi thẻ to thành một dòng có giá trị "101 còn lại". Thẻ chi tiết vẫn nằm ở trang Lượt.
5. **Badge số:** số lời mời nhóm và số thông báo chưa đọc hiện ở dòng phụ, không cần mở trang mới biết.
6. **Nhóm "Hỗ trợ":**
   - Trợ giúp/liên hệ, Chính sách, Điều khoản mở trang web trong trình duyệt của máy. Cần URL thật (mục 7, câu 3).
   - Phiên bản lấy từ `expo-constants`.
7. **Đăng xuất:** nút viền ở cuối trang, có hỏi xác nhận.
8. **Bỏ chữ kỹ thuật khỏi UI và accessibility label:** "Nhóm 36-71, phiên bản …", "Máy chủ đã xác nhận…".
9. **Rà chung cho mọi trang trong Cài đặt:**
   - Tiêu đề trang giống tên dòng đã bấm.
   - Nút quay lại ở cùng một chỗ.
   - Viết hoa đầu câu.
   - Vùng bấm ≥ 44.
   - Chữ ≥ 13 (đã có test kiểm).
   - Màu chữ đạt tương phản AA.
   - Trạng thái loading/lỗi/trống có hình và một câu hướng dẫn.

### Phần C — Nhóm phụ huynh chi tiết (mobile + backend)

1. **Danh sách nhóm**, mỗi thẻ ghi:
   - **tên nhóm**
   - **tên trường**
   - **số phụ huynh trong nhóm**
   - **số giáo án được chia sẻ**
   - ngày tham gia

   Lời mời đang chờ ở trên cùng, dạng "Trường X mời bạn vào nhóm Y", kèm nút Tham gia và Từ chối.
2. **Trang chi tiết nhóm** (bấm một nhóm đã tham gia):
   - phần đầu có hình, tên nhóm, tên trường, số thành viên
   - danh sách **giáo án chia sẻ cho nhóm**, có hình chủ đề, bấm vào mở giáo án
   - nút "Rời nhóm" ở cuối trang, hỏi xác nhận
3. **Quyền riêng tư:** không hiện tên hay email của phụ huynh khác, chỉ hiện số lượng.

### Phần D — Backend cần thêm (Railway, theo hợp đồng có phiên bản)

1. **Thông tin nhóm cho Parent:** thêm tên nhóm, tên trường và số thành viên vào phản hồi `GET /me/parent-group-memberships` và `GET /me/parent-group-invitations`.
   - Cách làm: hợp đồng mới `ParentGroupMembershipV2`, hoặc thêm field tùy chọn vào V1 (mục 7, câu 4).
   - Cập nhật `openapi_contract`.
2. **Giáo án của nhóm:** route mới `GET /me/parent-groups/{parent_group_id}/lessons`.
   - Chỉ trả về khi phụ huynh là thành viên ACTIVE của nhóm.
   - Lấy từ `lesson.access_grants` với audience PARENT_GROUP, còn hạn.
3. **Rời nhóm:** route mới `POST /me/parent-group-memberships/{membership_id}/leave`, chuyển trạng thái sang `revoked` hoặc thêm trạng thái `left` (cần migration nếu thêm trạng thái).
4. **Xóa tài khoản Parent:** `POST /me/account/deletion-requests`. Tạo yêu cầu xóa, dùng lại cơ chế xóa hồ sơ bé đang có. Kèm trang web để yêu cầu xóa (Google Play bắt buộc).
   - Đây là phần lớn và có rủi ro pháp lý/dữ liệu, nên **có thể tách thành feature riêng** (mục 7, câu 2).
5. **Test:** test cho từng route mới (quyền, không lộ dữ liệu nhóm khác, không lộ phụ huynh khác).

Ngoài phạm vi: Teacher web, luồng tạo video, màn đăng nhập.

## 5. Tiêu chí nghiệm thu

- Trang chủ chỉ có **một** nút chụp, và không còn lối chụp nào khác trên cùng màn hình đó.
- Màn chụp vẫn chọn được ảnh từ thư viện.
- Cài đặt:
  - có tiêu đề nhóm
  - ≤ 12 dòng
  - không còn "Dùng hồ sơ này" và chữ kỹ thuật
  - có thẻ tài khoản, Hỗ trợ, Phiên bản và Đăng xuất có xác nhận
- Trang "Hồ sơ bé" mở được Sửa, Ghi chú, Giáo viên, Xóa hồ sơ.
- Nhóm phụ huynh:
  - thẻ có tên nhóm, tên trường, số thành viên
  - trang chi tiết có danh sách giáo án của nhóm
  - Rời nhóm chạy được và danh sách cập nhật lại
- Backend:
  - route mới có test
  - Parent không đọc được nhóm mình không thuộc về
  - không trả về danh tính phụ huynh khác
- Kiểm tra mobile: `tsc` sạch, `vitest` pass, `validate-ui-copy` pass. Kiểm tra backend: các test liên quan pass, so với baseline trên HEAD (baseline backend vốn đang đỏ).
- Có ảnh chụp emulator của trang chủ, Cài đặt, Hồ sơ bé, Nhóm, Chi tiết nhóm, Tài khoản, lưu trong `evidence/screenshots/`.

## 6. Thứ tự làm

1. Phần A — trang chủ một nút. Nhỏ, làm và cho xem trước.
2. Phần B — Cài đặt và trang Hồ sơ bé (chỉ mobile). Xóa tài khoản để sau Phần D.
3. Phần D1–D3 — backend nhóm, rồi Phần C — UI nhóm.
4. Phần D4 — xóa tài khoản, nếu được duyệt nằm trong feature này.
5. Build APK, chụp evidence, cập nhật STATUS.

## 7. Câu hỏi cần chủ dự án quyết

1. Nút chụp duy nhất: giữ **nút trên ảnh trang chủ** và bỏ nút tròn ở thanh tab (đề xuất), hay ngược lại?
2. Xóa tài khoản Parent: làm trong FEAT-115 hay tách thành feature riêng (đề xuất: tách riêng)?
3. URL cho Trợ giúp, Chính sách quyền riêng tư, Điều khoản: đã có trang chưa? Nếu chưa, tạm ẩn ba dòng này.
4. Hợp đồng nhóm: thêm field tùy chọn vào V1 hay tạo V2?

## 8. Rủi ro

- **Đổi hợp đồng API khi mobile cũ còn chạy:** dùng field tùy chọn hoặc V2, mobile vẫn chạy khi thiếu field.
- **Test ghim chữ cũ:** sửa cùng lúc và ghi rõ test nào.
- **Cài APK làm emulator đăng xuất:** chủ dự án đăng nhập lại trước khi chụp evidence.
- **Dữ liệu phụ huynh khác:** chỉ trả số lượng, có test chặn.

## 9. Nguồn

- https://developer.apple.com/design/human-interface-guidelines/settings
- https://developer.apple.com/design/human-interface-guidelines/lists-and-tables
- https://developer.apple.com/design/human-interface-guidelines/toggles
- https://developer.android.com/design/ui/mobile/guides/patterns/settings
- https://source.android.com/docs/core/settings/settings-guidelines
- https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum
- https://developer.apple.com/help/app-review/guideline-reference/5-1-1-account-deletion
- https://support.google.com/googleplay/android-developer/answer/13327111

Không được code khi `approvals/TASK_APPROVAL.md` chưa ghi `APPROVED` cho bản 2.
