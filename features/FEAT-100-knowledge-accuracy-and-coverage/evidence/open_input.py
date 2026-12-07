"""FEAT-100: what each part of the product does with a freely typed subject.

    backend/.venv/Scripts/python.exe features/FEAT-100-knowledge-accuracy-and-coverage/evidence/open_input.py

Offline: the product's own topic rules, drawing recipes, knowledge cards, word filter and video
profiles. No model, network or database. The subjects are invented examples.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT / "deployment" / "modal" / "srs_v23"))

import learning_story
from sketch2life.application.services.parent_svg_guide import (
    build_parent_svg_guide,
)
from sketch2life.application.services.parent_topic_suggestions import (
    ParentTopicSuggestionService,
)
from sketch2life.domain.knowledge_card import card_for_subject
from sketch2life.domain.layer_profiles import PROFILES
from sketch2life.infrastructure.knowledge.card_repository import (
    KnowledgeCardRepository,
)
from sketch2life.infrastructure.svg.recipe_guide import find_recipe

ID = UUID("00000000-0000-4000-8000-000000000001")

SUBJECTS = {
    "common": ("con mèo", "con ong", "ô tô", "quả táo", "bông hoa", "máy bay"),
    "real, less common": (
        "con tê giác", "con khủng long", "con sứa", "quả sầu riêng", "núi lửa", "trái đất",
        "cầu vồng", "máy xúc", "đàn bầu", "bánh chưng", "bác sĩ", "con bọ ngựa",
    ),
    "made up": ("con rồng", "kỳ lân", "siêu nhân", "Doraemon", "con quái vật ba đầu"),
    "a person at home": ("bà ngoại", "nhà của con", "bé và mẹ"),
    "needs care": ("khẩu súng", "con ma", "điếu thuốc lá"),
    "unclear": ("cái đó", "xyz abc"),
}
TYPED_TOPICS = ("khủng long", "nghề của bố", "thế giới của con")
# Names that hold the name of another subject, typed under the animal topic.
LOOK_ALIKE = (
    "cá sấu", "con cá voi", "con bọ ngựa", "con ngựa vằn", "con chó sói", "con mèo máy Doraemon",
    "con hà mã", "con gấu trúc", "chim cánh cụt",
)


def one(group: str, subject: str, service: ParentTopicSuggestionService, cards: tuple) -> dict:
    in_animals = service.validate_custom_subject(
        topic_id="animals", topic="Động vật", subject=subject
    )["decision"]
    recipe = find_recipe([subject])
    guide = build_parent_svg_guide(topic=subject, intended_subject=subject)
    card = card_for_subject(cards, subject)
    return {
        "group": group,
        "subject": subject,
        "under_topic_animals": in_animals,
        "drawing_guide": guide is not None,
        "motion_profile_of_its_own": bool(recipe and recipe.subject_id in PROFILES),
        "knowledge_card_any_status": card is not None,
        "knowledge_card_approved": KnowledgeCardRepository().approved_for_subject(subject)
        is not None,
        "line_naming_it_refused": learning_story.has_banned_word(f"Đây là {subject}."),
    }


def main() -> None:
    service = ParentTopicSuggestionService()
    cards = KnowledgeCardRepository().all_cards()
    rows = [
        one(group, subject, service, cards)
        for group, subjects in SUBJECTS.items()
        for subject in subjects
    ]
    topics = []
    for typed in TYPED_TOPICS:
        found = service.drawing_subject_set(
            draft_id=ID, request_id=ID, topic_id=None, topic=typed
        ) if service.resolve_topic(topic_id=None, topic=typed) is None else None
        topics.append({
            "typed_topic": typed,
            "catalog_topic": service.resolve_topic(topic_id=None, topic=typed),
            "subject_cards": None if found is None else len(found["cards"]),
            "source": None if found is None else found["generation_source"],
        })
    totals = Counter()
    for row in rows:
        totals.update(key for key, value in row.items() if value is True)
        totals[f"under_topic_animals={row['under_topic_animals']}"] += 1
    renamed = []
    for typed in LOOK_ALIKE:
        found = service.validate_custom_subject(topic_id="animals", topic="Động vật", subject=typed)
        renamed.append({
            "typed": typed,
            "decision": found["decision"],
            "app_writes_instead": found["normalized_subject"],
        })
    result = {
        "subjects": len(rows), "totals": dict(totals), "rows": rows, "typed_topics": topics,
        "look_alike_names": renamed,
    }
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    Path(__file__).with_suffix(".json").write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
