"""Which allow-listed interests an adult's Vietnamese note names (FEAT-099).

Accents carry meaning ("trăng" moon, "trắng" white, "mây" cloud, "máy" machine), so a note typed
with accents is matched accent for accent. A note typed without any accent is matched without them,
and short words that could then be several things count for nothing. What a child dislikes or fears
is not an interest. Pure code: no files, HTTP or model.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Final

INTEREST_ALIASES: Final[dict[str, tuple[str, ...]]] = {
    "nature": ("thiên nhiên", "vườn", "ngoài trời", "tự nhiên", "rừng", "công viên"),
    "animals": (
        "động vật",
        "con vật",
        "thú cưng",
        "mèo",
        "chó",
        "chim",
        "cá",
        "thỏ",
        "voi",
        "hổ",
        "gấu",
        "gà",
        "vịt",
        "khỉ",
        "hươu",
        "ngựa",
    ),
    "insects": (
        "côn trùng",
        "bướm",
        "ong",
        "con kiến",
        "đàn kiến",
        "tổ kiến",
        "chuồn chuồn",
        "sâu bướm",
        "con sâu",
    ),
    "plants": ("cây", "hoa", "lá cây", "lá non", "hạt", "mầm", "trồng cây"),
    "colors": ("màu", "màu sắc", "xanh", "đỏ", "vàng", "tím", "cam", "trắng", "đen"),
    "water": ("nước", "biển", "sông", "mưa", "suối", "bơi", "hồ bơi", "đại dương"),
    "movement": ("vận động", "chạy", "nhảy", "đi bộ", "leo trèo"),
    "art": ("vẽ", "tô màu", "bút vẽ", "đất nặn", "thủ công", "cắt dán"),
    "music": ("nhạc", "âm nhạc", "hát", "âm thanh", "đánh đàn", "đàn piano", "múa"),
    "building": ("xếp", "xếp hình", "lắp ráp", "xây dựng", "công trình", "lego"),
    "sky_and_weather": (
        "bầu trời",
        "mây",
        "mặt trời",
        "trăng",
        "mặt trăng",
        "ngôi sao",
        "các vì sao",
        "ngắm sao",
        "gió",
        "thời tiết",
        "cầu vồng",
    ),
    # Added by FEAT-099 for the story. The activity worker does not accept these yet.
    "vehicles": (
        "xe",
        "ô tô",
        "xe hơi",
        "xe tải",
        "xe buýt",
        "xe lửa",
        "tàu hỏa",
        "tàu hoả",
        "máy bay",
        "tàu thủy",
        "máy xúc",
        "xe cẩu",
        "cần cẩu",
        "xe đạp",
        "xe máy",
        "phương tiện",
    ),
    "space": ("vũ trụ", "phi hành gia", "tên lửa", "hành tinh", "phi thuyền"),
    "dinosaurs": ("khủng long",),
    "sports": ("thể thao", "đá bóng", "bóng đá", "bóng rổ", "bơi lội", "cầu lông", "võ"),
    "stories": (
        "công chúa",
        "hoàng tử",
        "lâu đài",
        "cổ tích",
        "kể chuyện",
        "đọc truyện",
        "siêu nhân",
        "phép thuật",
    ),
    "cooking": ("nấu ăn", "nấu nướng", "làm bánh", "đồ hàng"),
    "machines": ("máy móc", "robot", "rô bốt", "người máy", "động cơ"),
}

# The tags the activity-suggestion worker allows (deployment/modal/srs_v23/language_audio_app.py).
ACTIVITY_INTEREST_TAGS: Final = frozenset(
    {
        "nature",
        "animals",
        "insects",
        "plants",
        "colors",
        "water",
        "movement",
        "art",
        "music",
        "building",
        "sky_and_weather",
    }
)
MAX_TAGS: Final = 12

_DISLIKES: Final = (
    "không thích",
    "ko thích",
    "chẳng thích",
    "chả thích",
    "chưa thích",
    "không muốn",
    "ghét",
    "sợ",
    "ngại",
)
# Without accents each of these is also another everyday word ("chó"/"cho", "vẽ"/"về", "sợ"/"số").
_UNCLEAR_UNACCENTED: Final = frozenset(
    {
        "bong",
        "ca",
        "cam",
        "cay",
        "cho",
        "den",
        "do",
        "ga",
        "gau",
        "gio",
        "hat",
        "ho",
        "hoa",
        "khi",
        "mam",
        "may",
        "mua",
        "ngua",
        "ong",
        "san",
        "so",
        "song",
        "tho",
        "tim",
        "trang",
        "ve",
        "voi",
        "vit",
        "vo",
        "xe",
    }
)
_CLAUSE_END: Final = re.compile(r"[.,;:!?()\n]+|\bnhưng\b|\bnhung\b")


def fold(value: str) -> str:
    """Lower case without any accent, ``đ`` as ``d``."""

    decomposed = unicodedata.normalize("NFD", value.casefold())
    return "".join(char for char in decomposed if unicodedata.category(char) != "Mn").replace(
        "đ", "d"
    )


def _words(value: str) -> str:
    return f" {' '.join(re.findall(r'[^\W_]+', value))} "


def tags_in(text: str) -> list[str]:
    """The tags the note names as something liked, in the order of the allow list."""

    note = unicodedata.normalize("NFC", text.casefold())
    unaccented = fold(note) == note

    def spelled(phrases: tuple[str, ...]) -> list[str]:
        if not unaccented:
            return [f" {phrase} " for phrase in phrases]
        return [
            f" {fold(phrase)} " for phrase in phrases if fold(phrase) not in _UNCLEAR_UNACCENTED
        ]

    dislikes = spelled(_DISLIKES)
    liked: list[str] = []
    for clause in _CLAUSE_END.split(note):
        spoken = _words(clause)
        cut = min((spoken.find(marker) for marker in dislikes if marker in spoken), default=-1)
        liked.append(spoken if cut < 0 else f"{spoken[:cut]} ")
    return [
        tag
        for tag, aliases in INTEREST_ALIASES.items()
        if any(alias in clause for alias in spelled(aliases) for clause in liked)
    ][:MAX_TAGS]


__all__ = ["ACTIVITY_INTEREST_TAGS", "INTEREST_ALIASES", "MAX_TAGS", "fold", "tags_in"]
