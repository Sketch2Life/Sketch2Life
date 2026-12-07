"""FEAT-100: how much of the topic catalog the knowledge cards cover, and how many are usable.

    backend/.venv/Scripts/python.exe features/FEAT-100-knowledge-accuracy-and-coverage/evidence/coverage.py

Reads files of the repository only; no model and no network.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend" / "src"))

from sketch2life.domain.knowledge_card import card_for_subject, is_servable  # noqa: E402
from sketch2life.infrastructure.knowledge.card_repository import (  # noqa: E402
    KnowledgeCardRepository,
)
from sketch2life.resources.parent_topic_catalog_vi_v2 import TOPICS  # noqa: E402


def main() -> None:
    cards = KnowledgeCardRepository().all_cards()
    usable = [card for card in cards if is_servable(card)]
    rows = []
    for topic in TOPICS:
        labels = [subject[2] for subject in topic["subjects"]]
        rows.append(
            (
                topic["topic_id"],
                len(labels),
                sum(card_for_subject(cards, label) is not None for label in labels),
                sum(card_for_subject(usable, label) is not None for label in labels),
            )
        )
    result = {
        "cards": len(cards),
        "facts": sum(len(card.facts) for card in cards),
        "approved_cards": len(usable),
        "catalog_topics": len(rows),
        "catalog_subjects": sum(row[1] for row in rows),
        "subjects_with_a_card": sum(row[2] for row in rows),
        "subjects_with_a_usable_card": sum(row[3] for row in rows),
        "topics_without_any_card": [row[0] for row in rows if row[2] == 0],
        "by_topic": [
            {"topic": name, "subjects": total, "with_card": have, "usable": ready}
            for name, total, have, ready in rows
        ],
    }
    out = Path(__file__).with_suffix(".json")
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({key: value for key, value in result.items() if key != "by_topic"}))


if __name__ == "__main__":
    main()
