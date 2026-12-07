# Lesson Library, Clear History, Settings First (FEAT-105, revision 1)

- Status: IN_PROGRESS (`../approvals/TASK_APPROVAL.md`)
- Request (owner, 2026-11-30, verbatim, with four emulator screenshots): "bỏ nút tập vẽ, mục này research lại giao
  diện, tôi muốn kiểu là: 1 cái kho giáo án, có thể search đc, 2 cái nút còn lại thì để đâu đó tạm trong đó, ko hiện
  lên 2 nút như v, cái lấy list này ghi rõ ra là hoạt động gì, kiểu có thêm nút chi tiết đi, nút gia đình ở dưới
  chuyển thành cài đặt, chuyển thành kiểu 1 dạng là: vừa vào là thấy cái quota luôn, thử research thử giao diện và
  fix lại đi"

## Research

Today: "Khám phá" opens as three large closed rows; the history shows only a date and a state; the quota is one row
deep in "Gia đình"; home has a "Tập vẽ" tile. Web guidance used (general app search and settings guidance, none
specific to lesson libraries): search always visible near the top, never an empty screen under it, filter chips, a
no-result state with a way out; the usage summary first on the screen it belongs to, then short grouped rows.

## Changes

1. **Home:** the "Tập vẽ" tile and its wiring are removed; "Bài học" becomes one full-width entry "Kho giáo án".
2. **Library** (tab "Giáo án"): title "Kho giáo án"; a search field that ignores Vietnamese accents (title and topic);
   topic chips; a result count; the lessons listed at once; a no-result state with "Xóa tìm kiếm". All pages of the
   lesson list are read (up to 10 of 50). Lesson invitations and parent groups move behind one small button next to
   the search field, with the number waiting. The lesson picker gets the same search.
3. **History:** each session shows its story title and chosen activity, and a "Chi tiết" button. The detail view shows
   activity (goal, materials, steps, safety), story and the actions; cancel and delete move there. The history list
   stays content-free as the server designed it: the app reads each listed run's detail and keeps it in memory only,
   dropped on sign-out.
4. **Settings** (tab "Cài đặt", was "Gia đình"): the video quota first, with a way to the quota screen; then the
   children; then the rows. The row "Cài đặt" is renamed "Trong buổi vẽ".

## Acceptance

| # | Check |
|---|---|
| 1 | No "Tập vẽ" on home |
| 2 | Searching "con buom" finds a lesson titled with "con bướm"; clearing restores the list; no match offers "Xóa tìm kiếm" |
| 3 | Library opens on the list; invitations and groups are reachable from one button and keep their actions |
| 4 | Every listed session that has content names its activity or story; "Chi tiết" opens it; Android Back returns to the list |
| 5 | Opening "Cài đặt" shows the units left without another tap |
| 6 | Type check passes; no new app test failure against `db6c2441`; seen in the preview with made-up data, and on the emulator where sign-in allows |

## Not in this revision

Server-side lesson search; any backend, API or SRS change; new picture assets; commit and push.
