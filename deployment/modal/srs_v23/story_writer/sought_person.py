"""Narrow handling of an off-screen relative sought in the confirmed idea."""

import re

_PERSON = r"(?:bố\s+mẹ|ông\s+bà|(?:bà|ông)(?:\s+(?:nội|ngoại))?|mẹ|bố)"
# "ông mặt trời" or "bà tiên" is no relative.
_NOT_KIN = r"(?!\s+(?:mặt|trời|trăng|sao|sấm|tiên|bụt|già|phù)\b)"
_SEEK = r"(?:đi\s+tìm|tìm(?!\s+thấy)|muốn\s+gặp|mong\s+gặp|nhớ)"
_IDEA = re.compile(rf"\b{_SEEK}\s+({_PERSON})\b{_NOT_KIN}", re.IGNORECASE)


def sought_person(idea: str) -> str | None:
    match = _IDEA.search(idea)
    return match.group(1).lower() if match else None


def neutralise(sentence: str, person: str | None, subject: str) -> str:
    if not person:
        return sentence
    # Only an optional subject-matching species can accompany the relative.
    core = re.sub(r"^(?:con|chú|bé|bạn)\s+", "", subject.strip(), flags=re.IGNORECASE)
    suffix = rf"(?:\s+{re.escape(core)})?" if core else ""
    pattern = re.compile(rf"\b{_SEEK}\s+{re.escape(person)}\b{_NOT_KIN}{suffix}", re.IGNORECASE)
    return pattern.sub("", sentence)


def wish_sentence(call_name: str, person: str) -> str:
    return f"{call_name[:1].upper()}{call_name[1:]} muốn đi tìm {person}."
