"""FEAT-102: words on screen before, in the mockup and in the app after, for three screens.

    backend/.venv/Scripts/python.exe <this file, from the repository root>

"Today" and "after" are typed from the screenshots in ``before/`` and ``after/`` (what is visible
without scrolling); the mockup
is read from ``assets/generated/mockup.html``. The bottom tab bar is left out of both.
"""

from __future__ import annotations

import sys
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
TODAY = {
    "home": (
        "Chào mừng trở lại! Cùng bé biến nét vẽ thành những câu chuyện kỳ diệu. ĐANG CÙNG BÉ "
        "Chọn hồ sơ của bé Từ nét vẽ đến câu chuyện Chụp tranh của bé để tạo video riêng. "
        "Chụp tranh ngay Chọn ảnh từ thư viện Tiếp tục sáng tạo Hươu Nâu và Cánh Đồng Hồ sơ Demo "
        "Video đã sẵn sàng Tiếp tục"
    ),
    "library": (
        "Thư viện bài học Những bài học công khai và được chia sẻ với gia đình. Chưa kết nối "
        "được dịch vụ xác thực. Hãy kiểm tra kết nối rồi thử lại. Khám phá bài học Lời mời bài "
        "học Lời mời nhóm phụ huynh"
    ),
    "profile": (
        "Không gian gia đình Hồ sơ và hoạt động của gia đình. Hồ sơ của bé 1 hồ sơ trong gia "
        "đình Thêm bé Mỗi buổi học gắn với một hồ sơ trẻ. Demo 4 tuổi Nhóm tuổi chưa khả dụng "
        "Cài đặt gia đình Chọn hồ sơ trẻ để xem bài đã dạy hoặc quản lý chia sẻ. Tài khoản Tài "
        "khoản và bảo mật Thông tin đăng nhập Ứng dụng Cài đặt Tùy chỉnh trải nghiệm Thông báo "
        "Tin mới dành cho phụ huynh Học tập chia sẻ Lượt tạo video Lịch sử hoạt động Bài giáo "
        "viên đã dạy Chia sẻ hồ sơ với giáo viên"
    ),
}

AFTER = {
    "home": (
        "Chọn hồ sơ của bé Chụp tranh Hươu Nâu và Cánh Đồng Của Demo Video đã sẵn sàng Bài học "
        "Tập vẽ"
    ),
    "library": (
        "Khám phá Chưa kết nối được dịch vụ xác thực. Hãy kiểm tra kết nối rồi thử lại. Thử lại "
        "Bài học Lời mời bài học Nhóm phụ huynh"
    ),
    "profile": (
        "Gia đình Demo 4 tuổi Thêm bé Chọn hồ sơ trẻ để xem bài đã dạy hoặc quản lý chia sẻ. "
        "Lượt tạo video Hoạt động Bài giáo viên dạy Chia sẻ với giáo viên Tài khoản Thông báo "
        "Cài đặt Đăng xuất"
    ),
}
#: The server's message on the library screen that day; the app text did not change.
LIBRARY_ERROR = "Chưa kết nối được dịch vụ xác thực. Hãy kiểm tra kết nối rồi thử lại."


class Screens(HTMLParser):
    """The text of each ``data-screen`` column, without its title and its tab bar."""

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[str] = []
        self.screen = ""
        self.text: dict[str, list[str]] = {}

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in ("img", "meta", "use", "path", "circle", "rect", "br"):
            return
        found = dict(attrs)
        self.screen = found.get("data-screen") or self.screen
        self.stack.append(found.get("class") or tag)

    def handle_endtag(self, tag: str) -> None:
        if tag not in ("img", "meta", "use", "path", "circle", "rect", "br") and self.stack:
            self.stack.pop()

    def handle_data(self, data: str) -> None:
        if self.screen and not {"name", "bar", "avatar", "big"} & set(self.stack):
            self.text.setdefault(self.screen, []).extend(data.split())


def words(text: list[str]) -> int:
    return sum(any(character.isalnum() for character in word) for word in text)


def main() -> None:
    reader = Screens()
    mockup = HERE.parent / "assets" / "generated" / "mockup.html"
    reader.feed(mockup.read_text(encoding="utf-8"))
    for name, today in TODAY.items():
        before, after = words(today.split()), words(reader.text[name])
        print(f"{name}: {before} -> {after} words ({(after - before) / before:+.0%})")
    for name, today in TODAY.items():
        before, now = words(today.split()), words(AFTER[name].split())
        print(f"{name} in the app: {before} -> {now} words, {now / before:.0%} of before")
    error = words(LIBRARY_ERROR.split())
    before = words(TODAY["library"].split()) - error
    now = words(AFTER["library"].split()) - error - words("Thử lại".split())
    print(f"library without the error banner: {before} -> {now} words, {now / before:.0%} of before")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
