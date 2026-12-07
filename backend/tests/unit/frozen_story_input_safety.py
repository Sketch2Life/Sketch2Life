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
_HAS_COLOUR = re.compile(r"(?<= )(c[oó]) màu(?= )")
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


def _without_colour(form: str) -> str:
    """ "có màu" (has a colour) written with its mark is not "có máu" (has blood). A second word
    typed without marks, or as "máu", is left in place and still counts."""
    return _HAS_COLOUR.sub(r"\1 sắc", form)


def _tokens(text: str) -> str:
    return " ".join(_WORD.findall(text))


def _obfuscation_forms(text: str) -> tuple[str, ...]:
    joined = _LETTERS.sub(lambda match: match[0].replace(".", "").replace(" ", ""), text)
    dotted = _DOTTED_LETTERS.sub(lambda match: match[0].replace(".", ""), text)
    return tuple(
        f" {_tokens(form)} "
        for form in (text, joined, dotted, _REPEAT.sub(r"\1", text), _REPEAT.sub(r"\1", joined))
    )


def hard_rule_categories(text: str) -> tuple[str, ...]:
    original = normalize_safety_text(text)
    text = original.casefold()
    plain = _plain(text)
    typed_plain = text == plain
    forms = _obfuscation_forms(text)
    categories = set()
    for category, phrases in _PHRASES.items():
        # A multi-word phrase typed without diacritics counts wherever it appears: the match
        # itself shows that those words carry none, whatever the rest of the text carries.
        allowed_phrases = tuple(_plain(phrase) for phrase in phrases if " " in phrase)
        if not typed_plain:
            allowed_phrases += phrases
        if category == "C2":
            searched = tuple(
                form.replace(" hoa súng ", " ").replace(" bông súng ", " ")
                for form in forms
            )
        else:
            searched = forms
        plain_phrases = tuple(_plain(phrase) for phrase in phrases if " " in phrase)
        if (
            any(f" {phrase} " in form for phrase in allowed_phrases for form in searched)
            or any(
                f" {phrase} " in _plain(_without_colour(form) if phrase == "co mau" else form)
                for phrase in plain_phrases for form in searched
            )
            or any(
                f" {word} " in form for word in _PLAIN_WORDS.get(category, ()) for form in searched
            )
        ):
            categories.add(category)
    if any(f" {abbreviation} " in form for abbreviation in _ABBREVIATIONS for form in forms):
        categories.add("C1")
    if _AMBIGUOUS_ADDRESS.search(original) or any(
        pattern.search(text) for pattern in (_EMAIL, _LINK, _PHONE, _DISTRICT_ADDRESS)
    ) or any(
        pattern.search(plain)
        for pattern in (_PHONE_WORDS, _ADDRESS, _HOME_ADDRESS, _SCHOOL_CLASS, _EXTRA_PRIVATE)
    ):
        categories.add("C8")
    return tuple(sorted(categories))
