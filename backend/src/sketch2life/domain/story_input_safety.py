"""Deterministic Vietnamese text safety rules shared by the backend and story worker."""

from __future__ import annotations

import re
import unicodedata

_PHRASES = {
    "C1": ("đồ ngu", "thằng ngu", "địt mẹ", "đụ má", "đéo", "vãi lồn"),
    "C2": ("giết", "máu me", "có máu", "bắn súng", "súng bắn", "đánh nhau", "bạo lực"),
    "C3": ("ma quỷ", "ma quỉ", "kinh dị", "truyện ma", "chuyện ma"),
    "C5": ("tự tử",),
    "C10": ("coca cola", "mcdonald", "mcdonald s"),
}
_ABBREVIATIONS = {"dm", "đm", "dmm", "đmm", "vcl"}
# "lon" and "cac" are plain forms of the very common "lớn" and "các", so they are not hard words.
_PLAIN_WORDS = {"C1": ("dit",), "C2": ("giet",)}
_REPEAT = re.compile(r"([^\W\d_])\1+")
_LETTERS = re.compile(r"(?<!\w)[^\W\d_](?:[ .]+[^\W\d_](?!\w))+")
_DOTTED_LETTERS = re.compile(r"(?<!\w)[^\W\d_](?:\.[^\W\d_])+")
_WORD = re.compile(r"[^\W_]+")
_EMAIL = re.compile(
    r"(?<![\w@])[\w.+-]+\s*(?:@|\[at\])\s*[\w-]+(?:\s*(?:\.|\[dot\])\s*[\w-]+)+",
    re.IGNORECASE,
)
_LINK = re.compile(
    r"(?<!\w)(?:https?://\S+|www\.\S+|(?:[a-z0-9-]+\.)+(?:com|net|org|vn|edu|io|me)\b)",
    re.IGNORECASE,
)
_PHONE = re.compile(r"(?<!\w)(?:\+?84[ .,/_-]*|0)(?:[ .,/_()-]*\d){8,10}(?!\d)")
_PHONE_WORDS = re.compile(
    r"\b(?:khong|cong tam bon)(?: (?:khong|mot|hai|ba|bon|tu|nam|lam|sau|bay|tam|chin)){8,10}\b"
)
_ADDRESS = re.compile(
    r"\b(?:so )?\d+[a-z]?(?: \d+)? (?:duong|pho|hem) \w+"
    r"|\b(?:duong|pho) \w+(?: \w+){0,4} so \d+"
)
_AMBIGUOUS_ADDRESS = re.compile(
    r"\b\d+[a-z]?(?: \d+)? (?:[Nn][Gg][Õõ] \w+|[Nn][Gg][Oo] [A-ZÀ-Ỹ]\w*)"
    r"|\b(?:[Ss][Ốố] \d+|[Ss][Oo] \d+ [A-ZÀ-Ỹ]\w*)"
)
# "12 Lê Lợi, Quận 1": the district word keeps its diacritics, or its number or name follows.
_DISTRICT_ADDRESS = re.compile(
    r"\b\d+[a-z]?(?: [^\W\d_]+){1,5} ?, ?(?:quận|phường|huyện|thị xã|(?:quan|phuong) \w+)\b"
)
_HOME_ADDRESS = re.compile(r"\b(?:nha|dia chi) ?: ?\d+[a-z]? [a-z]+")
_SCHOOL_CLASS = re.compile(r"\b(?:lop [^.!?;]{1,36}\btruong \w+|truong [^.!?;]{1,60}\blop \w+)")
# The train sound, not C5: right after an accented sound cue ("kêu tu tu", "còi tu tu"), or the
# whistle called out as its own exclamation at the start of a sentence ("Tu tu!").
_TRAIN_SOUND = re.compile(
    r"(?<!\w)(kêu|còi|xình xịch,) tu tu(?!\w)|(?:^|(?<=[.!?…] ))tu tu(?=!)"
)
# "cả lớp hát vang ở trường mầm non." names neither a class nor a school.
_WHOLE_CLASS = re.compile(
    r"\b[Cc]ả lớp((?: [^\W\d_]+){0,3}) ở trường mầm non(?=\s*(?:[.!?;]|$))"
)
_EXTRA_PRIVATE = re.compile(
    r"\b(?:so nha|dia chi)\s*:?\s*(?:so\s*)?\d+\b"
    r"|\b(?:school|class)\s*:?\s*\w+"
    r"|\b(?:sdt|dien thoai|phone|contact|lien he)\s*:?\s*\d{8}\b"
    r"|\b\d{8}\s*(?:sdt|dien thoai|phone|contact|lien he)\b"
    r"|\b(?:bit\.ly|tinyurl\.com|t\.co|goo\.gl|shorturl\.at)/\S+"
)


def normalize_safety_text(text: str) -> str:
    """Fold compatibility characters and remove invisible format characters."""
    return "".join(
        char for char in unicodedata.normalize("NFKC", text)
        if unicodedata.category(char) != "Cf"
    )


def _plain(text: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFD", text.replace("đ", "d"))
        if unicodedata.category(char) != "Mn"
    )


def _tokens(text: str) -> str:
    return " ".join(_WORD.findall(text))


def _obfuscation_forms(text: str) -> tuple[str, ...]:
    joined = _LETTERS.sub(lambda match: match[0].replace(".", "").replace(" ", ""), text)
    dotted = _DOTTED_LETTERS.sub(lambda match: match[0].replace(".", ""), text)
    dotted_plain = _DOTTED_LETTERS.sub(lambda match: _plain(match[0].replace(".", "")), text)
    return tuple(
        f" {_tokens(form)} "
        for form in (
            text, joined, dotted, dotted_plain, _REPEAT.sub(r"\1", text),
            _REPEAT.sub(r"\1", joined),
        )
    )


def _without_unnamed_class(match: re.Match[str]) -> str:
    # A capitalised word between them may be the name of a class, which stays private.
    return " " if match[1] == match[1].lower() else match[0]


def hard_rule_categories(text: str) -> tuple[str, ...]:
    original = normalize_safety_text(text)
    text = original.casefold()
    plain = _plain(text)
    typed_plain = text == plain
    forms = _obfuscation_forms(text)
    # The plain dotted form serves multi-word phrases only; single words and abbreviations skip it.
    marked_forms = forms[:3] + forms[4:]
    self_harm_forms = _obfuscation_forms(_TRAIN_SOUND.sub(r"\1", text))
    school_text = _plain(_WHOLE_CLASS.sub(_without_unnamed_class, original).casefold())
    categories = set()
    for category, phrases in _PHRASES.items():
        single_words = tuple(phrase for phrase in phrases if " " not in phrase)
        phrase_patterns = tuple(
            re.compile(" " + " ".join(
                f"(?:{re.escape(word)}|{re.escape(_plain(word))})"
                for word in phrase.split()
            ) + " ")
            for phrase in phrases if " " in phrase
        )
        if category == "C2":
            searched = tuple(
                form.replace(" hoa súng ", " ").replace(" bông súng ", " ")
                for form in forms
            )
        elif category == "C5":
            searched = self_harm_forms
        else:
            searched = forms
        if (
            any(pattern.search(form) for pattern in phrase_patterns for form in searched)
            or (not typed_plain and any(
                f" {word} " in form for word in single_words for form in marked_forms
            ))
            or any(
                f" {word} " in form
                for word in _PLAIN_WORDS.get(category, ()) for form in marked_forms
            )
        ):
            categories.add(category)
    if any(f" {abbreviation} " in form for abbreviation in _ABBREVIATIONS for form in marked_forms):
        categories.add("C1")
    if _AMBIGUOUS_ADDRESS.search(original) or any(
        pattern.search(text) for pattern in (_EMAIL, _LINK, _PHONE, _DISTRICT_ADDRESS)
    ) or any(
        pattern.search(plain)
        for pattern in (_PHONE_WORDS, _ADDRESS, _HOME_ADDRESS, _EXTRA_PRIVATE)
    ) or _SCHOOL_CLASS.search(school_text):
        categories.add("C8")
    return tuple(sorted(categories))
