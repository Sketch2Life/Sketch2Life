"""Compare the production rules with the frozen previous rules over a fixed corpus."""
import json
import sys
import unicodedata
from pathlib import Path
from types import SimpleNamespace

from frozen_story_input_safety import (
    _ABBREVIATIONS,
    _PHRASES,
    _PLAIN_WORDS,
)
from frozen_story_input_safety import (
    hard_rule_categories as old,
)

from sketch2life.domain.story_input_safety import hard_rule_categories as new

sys.path.append(str(Path(__file__).resolve().parents[3] / "deployment" / "modal" / "srs_v23"))
from story_writer import fallback  # noqa: E402


def template_sentences():
    texts = set()
    for family, subjects in fallback.APPROVED_SUBJECTS.items():
        section = fallback._approved_sections()[family]
        calls = fallback.APPROVED_CALLS.get(family, (
            "chiếc" if family in {"air", "rail", "water"} else "chú",
        ))
        for line in section.splitlines():
            if not line.startswith(tuple(f"| {beat} | " for beat in fallback._APPROVED_BEATS)):
                continue
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            for cell in (cells[1], cells[-1]):
                if cell == "–":
                    continue
                variants = [cell]
                for match in list(fallback._ALT.finditer(cell)):
                    variants = [
                        variant.replace(match[0], choice)
                        for variant in variants for choice in (match[1], match[2])
                    ]
                for variant in variants:
                    for _, sentence in fallback._marked_sentences(variant):
                        for subject in subjects:
                            for call in calls:
                                values = {
                                    "name": "Mít", "intro": f"{call.capitalize()} {subject} Mít",
                                    "call": call, "subject": subject,
                                    "Subject": subject.capitalize(),
                                }
                                texts.add(sentence.format(**values))
    return texts


def dotted_variants():
    words = (
        {word for phrases in _PHRASES.values() for phrase in phrases for word in phrase.split()}
        | set(_ABBREVIATIONS) | {word for words in _PLAIN_WORDS.values() for word in words}
    )
    candidates = set(words)
    for word in words:
        for index, char in enumerate(word):
            if unicodedata.normalize("NFD", char)[0] in "aeiou":
                for tone in ("\u0301", "\u0300", "\u0323"):
                    candidates.add(word[:index] + unicodedata.normalize("NFC", char + tone)
                                   + word[index + 1:])
    candidates.update(a + b for a in ("d", "đ") for b in ("m", "ḿ", "ṃ"))
    return {
        text for word in candidates if len(word) > 1
        for text in (".".join(word), "bạn " + ".".join(word) + " nhé")
    }


def fact_sentences():
    texts = set()
    features = (
        "tai cụp", "đuôi cong", "chân ngắn", "mũi đen", "lông vàng",
        "vây xanh", "bánh xe tròn", "màu vàng", "đôi cánh",
        "đuôi cong màu vàng", "đuôi cong rất tươi sáng và đẹp",
    )
    for subject in ("chó", "cá", "ô tô", "chim", "cây"):
        for feature in features:
            fact = f"{subject.capitalize()} có {feature}."
            plan = SimpleNamespace(
                subject=subject, name="Mít", observation=True,
                assigned=[({"key_terms": []},)] * 5,
                data={"visible_features": [feature]},
                facts_of=lambda number, value=fact: [value],
            )
            for number in range(1, 6):
                for move in ("stay", "cross"):
                    texts.add(fallback._approved_fact_line(plan, number, move))
    return texts


FALSE_BLOCKS = {
    "Cánh hoa Hồng có màu đỏ.", "Mái nhà có màu đỏ.", "Bạn Sung đứng đó.",
    "Hai bạn dành nhau quả bóng.", "Rùa bò từ từ về phía hồ nước.",
}


def corpus():
    fixture = json.loads(Path(__file__).with_name("story_safety_test_literals.json").read_text(
        encoding="utf-8"
    ))
    return {
        "templates": template_sentences(), "facts": fact_sentences(),
        "test_literals": set(fixture["texts"]),
        "false_blocks": FALSE_BLOCKS, "dotted": dotted_variants(),
    }


def test_new_rules_never_add_blocked_categories_for_corpus():
    failures = [
        (text, new(text), old(text))
        for text in sorted(set().union(*corpus().values()))
        if not set(new(text)) <= set(old(text))
    ]
    assert not failures, repr(failures)
