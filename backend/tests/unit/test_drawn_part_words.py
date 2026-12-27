from sketch2life.domain.drawn_part_words import (
    GENERAL_PART_WORDS,
    PART_WORDS,
    RESTRICTED_PART_WORDS,
    part_words_for_subject,
)


def test_owner_approved_words_and_restrictions() -> None:
    assert {
        "bánh xe", "bụng", "chân", "cành", "cánh", "cổ", "hoa", "lá", "lông",
        "lưng", "mai", "mang", "miệng", "mũi", "mắt", "mỏ", "râu", "rễ",
        "tai", "tay", "thân", "thân xe", "vây", "vây bụng", "vây lưng",
        "vây ngực", "vây đuôi", "vảy", "đuôi", "đầu",
    } == GENERAL_PART_WORDS
    assert {
        "sừng": {"bò", "trâu", "dê", "hươu"},
        "vòi": {"voi"}, "bờm": {"ngựa", "sư tử"}, "càng": {"tôm"},
        "mào": {"gà"}, "mái": {"nhà"}, "cửa": {"nhà"},
        "cửa sổ": {"nhà"}, "cánh hoa": {"hoa"},
        # Lesson words no part cutter returns.
        "bánh": {"xe đạp"}, "buồm": {"thuyền"}, "toa": {"tàu hỏa"},
        "mũ": {"đầu bếp", "lính cứu hỏa", "công an"}, "ống nghe": {"bác sĩ"},
        "đồng phục": {"công an"}, "sách": {"cô giáo", "giáo"},
    } == RESTRICTED_PART_WORDS
    assert len(PART_WORDS) == 46
    for word, subjects in RESTRICTED_PART_WORDS.items():
        assert word not in part_words_for_subject("unlisted")
        for subject in subjects:
            assert word in part_words_for_subject(subject)
