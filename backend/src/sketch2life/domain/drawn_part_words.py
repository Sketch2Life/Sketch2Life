"""Owner-approved words for labels drawn on story videos."""

from collections.abc import Collection

GENERAL_PART_WORDS = frozenset({
    "bánh xe", "bụng", "chân", "cành", "cánh", "cổ", "hoa", "lá", "lông",
    "lưng", "mai", "mang", "miệng", "mũi", "mắt", "mỏ", "râu", "rễ",
    "tai", "tay", "thân", "thân xe", "vây", "vây bụng", "vây lưng",
    "vây ngực", "vây đuôi", "vảy", "đuôi", "đầu",
})

RESTRICTED_PART_WORDS = {
    "sừng": frozenset({"bò", "trâu", "dê", "hươu"}),
    "vòi": frozenset({"voi"}),
    "bờm": frozenset({"ngựa", "sư tử"}),
    "càng": frozenset({"tôm"}),
    "mào": frozenset({"gà"}),
    "mái": frozenset({"nhà"}),
    "cửa": frozenset({"nhà"}),
    "cửa sổ": frozenset({"nhà"}),
    "cánh hoa": frozenset({"hoa"}),
    # Words the lessons teach that no part cutter returns.
    "bánh": frozenset({"xe đạp"}),
    "buồm": frozenset({"thuyền"}),
    "toa": frozenset({"tàu hỏa"}),
    "mũ": frozenset({"đầu bếp", "lính cứu hỏa", "công an"}),
    "ống nghe": frozenset({"bác sĩ"}),
    "đồng phục": frozenset({"công an"}),
    "sách": frozenset({"cô giáo", "giáo"}),
}

PART_WORDS = GENERAL_PART_WORDS | RESTRICTED_PART_WORDS.keys()
# Named by a lesson and never cut out of a drawing: the word is shown beside the subject.
LESSON_PART_WORDS = frozenset(
    {"bánh", "buồm", "toa", "mũ", "ống nghe", "đồng phục", "sách", "tai", "mũi"}
)
PLANT_BARK_LABEL = "vỏ cây"
_SUBJECT_CLASSIFIERS = frozenset({"con", "chú", "cô", "chiếc", "cái", "bông", "ngôi"})
_TEMPLATE_PARTS = {
    "chân": frozenset({
        "chó", "mèo", "thỏ", "bò", "trâu", "lợn", "heo", "dê", "cừu", "voi", "hươu",
        "ngựa", "gấu", "sư tử", "hổ", "rùa", "kiến", "sâu", "bé", "bé gái", "bé trai",
    }),
    "tay": frozenset({"bé", "bé gái", "bé trai"}),
    "cánh": frozenset({
        "chim", "vẹt", "thiên nga", "cú mèo", "máy bay", "ong", "bướm", "chuồn chuồn",
    }),
    "bánh xe": frozenset({"xe", "ô tô", "xe buýt", "xe tải", "tàu", "tàu hỏa"}),
}


def _subject_word(subject: str) -> str:
    subject = " ".join(subject.lower().split())
    classifier, _, core = subject.partition(" ")
    return core if classifier in _SUBJECT_CLASSIFIERS and core else subject


def template_part_words(subject: str) -> frozenset[str]:
    """Parts named in the approved template Part column for this subject."""
    word = _subject_word(subject)
    return frozenset(part for part, subjects in _TEMPLATE_PARTS.items() if word in subjects)


def part_words_for_subject(subject: str) -> frozenset[str]:
    """Return approved words whose subject restriction permits this subject."""
    subject = _subject_word(subject)
    return GENERAL_PART_WORDS | {
        word for word, subjects in RESTRICTED_PART_WORDS.items() if subject in subjects
    }


def part_vocabulary(eligible_parts: Collection[str]) -> Collection[str]:
    """Include bark only when the prepared plant made it eligible."""
    return PART_WORDS | {PLANT_BARK_LABEL} if PLANT_BARK_LABEL in eligible_parts else PART_WORDS
