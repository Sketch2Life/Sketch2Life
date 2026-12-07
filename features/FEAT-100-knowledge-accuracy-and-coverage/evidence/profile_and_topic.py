"""FEAT-100: what of a child's profile reaches the video's story, and what an off-topic entry gets.

    backend/.venv/Scripts/python.exe features/FEAT-100-knowledge-accuracy-and-coverage/evidence/profile_and_topic.py

Offline: the product's request builder, writer prompts and topic rules, with a model that only keeps
what it is asked. The profiles are invented.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT / "deployment" / "modal" / "srs_v23"))

import learning_story  # noqa: E402

from sketch2life.application.services.parent_topic_suggestions import (  # noqa: E402
    ParentTopicSuggestionService,
)
from sketch2life.infrastructure.knowledge.learning_request import (  # noqa: E402
    build_learning_request,
)

NAME = "Bé Thử Nghiệm"
NOTE = "Bé thích xe ô tô và biển, không thích côn trùng. Hay sợ tiếng to, đang tập đếm."
PROFILES = (48, 84, 114)
SUBJECTS = (
    ("animals", "Động vật", "con mèo"),
    ("animals", "Động vật", "ô tô"),
    ("animals", "Động vật", "con tê giác"),
    ("ocean", "Đại dương", "con cá heo"),
    ("food", "Món ăn", "quả cà tím"),
    ("home", "Đồ vật trong nhà", "cái ca uống nước"),
)


def asked(age: int) -> dict:
    context = {"age_months": age, "interests_summary": NOTE, "display_name": NAME}
    block = build_learning_request(
        context=context, subject="con ong", visible_features=["cánh"], lesson_notes=None,
        enabled=True,
    )
    prompts: list[str] = []

    class Stop(Exception):
        pass

    def model(system: str, prompt: str, schema: dict, max_tokens: int) -> str:
        prompts.append(prompt)
        if "facts" in schema["properties"]:
            names = ["WHAT_IT_IS", *["PART"] * (block["fact_count"]), "USE"]
            return json.dumps({"facts": [
                {"kind": kind, "part": f"bộ phận {n}" if kind == "PART" else None,
                 "text": f"Câu số {n} vì ong nên vậy.", "key_terms": ["ong"]}
                for n, kind in enumerate(names)
            ]}, ensure_ascii=False)
        if "doubtful" in schema["properties"]:
            return json.dumps({"doubtful": []})
        raise Stop

    data = {
        "learning": block, "confirmed_subject": "con ong", "visible_features": ["cánh"],
        "child_age_months": age, "topic": "Đại dương", "adult_confirmed_idea": "",
    }
    try:
        learning_story.generate_learning_story(data, model)
    except Stop:
        pass
    facts, script = prompts[0], prompts[-1]
    everything = "".join(prompts) + json.dumps(block, ensure_ascii=False)
    return {
        "age_months": age,
        "scenes": block["scene_count"],
        "words_per_scene": block["max_words"],
        "facts_asked": block["fact_count"],
        "fact_source": block["fact_source"],
        "interest_tags": block["interest_tags"],
        "tags_in_fact_prompt": "interest_tags" in facts,
        "tags_in_script_prompt": "interest_tags" in script,
        "chosen_topic_in_fact_prompt": "Đại dương" in facts,
        "name_sent": NAME in everything,
        "note_text_sent": "tiếng to" in everything or "tập đếm" in everything,
        "age_rule": next(line for line in script.splitlines() if line.startswith("[tuổi")),
    }


def main() -> None:
    service = ParentTopicSuggestionService()
    result = {
        "profiles": [asked(age) for age in PROFILES],
        "typed_subjects": [
            {"topic": topic_id, "typed": subject, "decision": service.validate_custom_subject(
                topic_id=topic_id, topic=title, subject=subject)["decision"]}
            for topic_id, title, subject in SUBJECTS
        ],
    }
    out = Path(__file__).with_suffix(".json")
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    out.write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
