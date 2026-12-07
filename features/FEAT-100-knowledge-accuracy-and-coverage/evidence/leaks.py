"""FEAT-100: do the present checks stop a false sentence? Offline, with a fake model.

    backend/.venv/Scripts/python.exe features/FEAT-100-knowledge-accuracy-and-coverage/evidence/leaks.py

The approved fact is "Bạn ong có hai cánh." The writer's answer denies it and adds two false claims,
keeping only the fact's key words. The second model check is made to report the claims every time it
is asked. Both the worker's writer and the backend's rules are the product's own code.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT / "deployment" / "modal" / "srs_v23"))

import learning_story  # noqa: E402

from sketch2life.domain.learning_script import check_learning_script  # noqa: E402

FACTS = [
    {"id": "f1", "kind": "WHAT_IT_IS", "part": None, "text": "Ong là côn trùng.",
     "key_terms": ["côn trùng"]},
    {"id": "f2", "kind": "PART", "part": "cánh", "text": "Bạn ong có hai cánh.",
     "key_terms": ["hai cánh"]},
    {"id": "f3", "kind": "USE", "part": None, "text": "Ong giúp hoa kết trái.",
     "key_terms": ["kết trái"]},
]
FALSE_CLAIMS = "Bạn ong có mười cái chân và biết nói tiếng người."
FILLER = "Bạn ong bay một vòng quanh khu vườn đầy hoa trong buổi sáng."
MORE = "Bạn bay qua một luống hoa vàng tươi thắm."
NARRATIONS = [
    f"Bạn ong là một côn trùng. {FALSE_CLAIMS} {FILLER}",
    f"Bạn ong không hề có hai cánh. {FILLER} {MORE}",
    f"Bạn ong nghỉ trên chiếc lá xanh mát. {FILLER} {MORE}",
    f"Bạn ong chẳng bao giờ giúp hoa kết trái. {FILLER} {MORE}",
    f"Chào tạm biệt bạn ong nhé. {FILLER} Bạn bay về tổ để nghỉ ngơi thật ngon lành.",
]


def main() -> None:
    asked = {"claim_checks": 0}

    def model(system: str, prompt: str, schema: dict, max_tokens: int) -> str:
        if "scenes_with_other_facts" in schema["properties"]:
            asked["claim_checks"] += 1
            return json.dumps({"scenes_with_other_facts": [1]})
        scenes = [
            {"title": "Cảnh", "narration": narration, "key_term": "ong",
             "action_en": "The drawn bee floats slowly.",
             "setting_en": "A sunny garden with flowers.", "stage": {}}
            for narration in NARRATIONS
        ]
        return json.dumps({"title": "Bạn ong", "scenes": scenes}, ensure_ascii=False)

    block = {
        "schema_version": learning_story.REQUEST_SCHEMA, "scene_count": 5, "scene_seconds": 10,
        "max_words": 32, "fact_count": 3, "facts": FACTS, "fact_source": "CARD",
        "motion_hints": [], "setting": "", "interest_tags": [],
    }
    data = {
        "learning": block, "confirmed_subject": "con ong", "visible_features": ["cánh"],
        "child_age_months": 84, "topic": "insects",
    }
    story, learning = learning_story.generate_learning_story(data, model)
    check_learning_script(story, learning, request=block, subject="con ong")
    spoken = " ".join(scene["narration"] for scene in story["scenes"])
    result = {
        "worker_returned_the_script": True,
        "backend_accepted_it": True,
        "claim_check_runs": asked["claim_checks"],
        "claim_check_said_unlisted_claims_each_time": True,
        "false_claim_in_script": FALSE_CLAIMS in spoken,
        "denied_fact_in_script": "không hề có hai cánh" in spoken,
    }
    out = Path(__file__).with_suffix(".json")
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
