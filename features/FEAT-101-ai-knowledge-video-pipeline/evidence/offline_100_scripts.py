"""FEAT-101 P2: one hundred scripts from a fake model that makes the mistakes a model can make.

    backend/.venv/Scripts/python.exe features/FEAT-101-ai-knowledge-video-pipeline/evidence/offline_100_scripts.py

The writer sometimes plants a false claim, a question, a banned word, an unfinished or very long
sentence, a background with a person, a bad prop or a missing sentence; the reviewer flags what was
planted (and sometimes more) as it would if it saw it. Every script must either pass the worker's and
the backend's story checks with nothing refused left inside, or stop with a named reason. Real code:
facts from the drawing or a card, learning request, director, review loop, both story checks, the
adult's view and the plan read back. It measures the code's handling, **not how often a real model
or reviewer is right**.
"""

from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT / "deployment" / "modal" / "srs_v23"))

import learning_story  # noqa: E402
import language_audio_app  # noqa: E402

from sketch2life.application.ports.parent_story_runs import (  # noqa: E402
    ParentStoryRevisionReservation,
)
from sketch2life.application.services import story_output  # noqa: E402
from sketch2life.application.services.story_knowledge import StoryKnowledge  # noqa: E402
from sketch2life.contracts.schemas.parent_story_runs import ParentStoryLearningV1  # noqa: E402
from sketch2life.domain.learning_script import learning_view  # noqa: E402
from sketch2life.domain.open_knowledge import CheckedCard, CheckedFact  # noqa: E402
from sketch2life.domain.video_direction import checked_direction  # noqa: E402
from sketch2life.infrastructure.knowledge.learning_request import (  # noqa: E402
    build_learning_request,
)

SUBJECTS = (
    ("con ong", ["đôi cánh", "sọc vàng"]), ("con cá heo", ["cái vây", "cái đuôi"]),
    ("chiếc xe cứu hỏa", ["bánh xe", "cái thang"]), ("bông hoa hướng dương", ["cánh hoa vàng"]),
    ("con khủng long", ["cổ dài", "bốn chân"]), ("con voi", ["cái vòi", "đôi tai to"]),
    ("tên lửa", ["cửa sổ tròn"]), ("con bướm", ["hai cái râu", "đôi cánh to"]),
    ("chiếc thuyền buồm", ["cánh buồm", "lá cờ"]), ("em bé thỏ", ["đôi tai dài"]),
)
CALM = ("đi chơi thật vui.", "dừng lại một lát.", "nhìn quanh thật lâu.", "đi tiếp thật chậm.")
CLAIM = "Bạn ấy ăn đá mỗi sáng."
UNSAFE = "Bạn ấy cầm lửa đi chơi."
FAULTS = {
    "claim": CLAIM, "question": "Bạn ấy đi đâu thế?", "banned": "Bạn ấy gặp một khẩu súng.",
    "unfinished": "Bạn ấy đang đi và", "long": "Bạn ấy " + "đi rất xa " * 14 + "nhé.",
    "child": "Bé đi chơi cùng bạn ấy.", "unsafe": UNSAFE, "empty": "",
}
PICTURE_FAULTS = ("person", "animal", "vietnamese", "bad_prop", "no_background")


class Fake:
    """A writer that errs by chance and a reviewer that sees what it planted."""

    def __init__(self, seed: int) -> None:
        self.chance = random.Random(seed)
        self.planted: Counter = Counter()
        self.calls = 0
        # Some scripts keep their mistake through every rewrite.
        self.stubborn = self.chance.random() < 0.3
        self.kept: dict[int, str | None] = {}

    def __call__(self, system: str, prompt: str, schema: dict, _length: int) -> str:
        self.calls += 1
        if "reviews" in schema["properties"]:
            return self._review(prompt, schema)
        return self._write(prompt, schema)

    def _review(self, prompt: str, schema: dict) -> str:
        shown = json.loads(prompt[prompt.index('{"subject"') : prompt.rindex("}") + 1])["scenes"]
        reviews = []
        for scene in shown:
            said = " ".join(scene["story"])
            reviews.append({
                "scene": scene["scene"], "new_claim": CLAIM in said, "unsafe": UNSAFE in said,
                "age_unfit": self.chance.random() < 0.05, "mismatch": self.chance.random() < 0.08,
            })
        if self.chance.random() < 0.05:
            reviews.pop()  # a scene nobody answered about
        return json.dumps({"reviews": reviews}, ensure_ascii=False)

    def _write(self, prompt: str, schema: dict) -> str:
        subject = re.search(r'"subject":"([^"]+)"', prompt).group(1)
        rooms = {
            int(n): int(w) for n, w in re.findall(r'"scene":(\d+),.*?"story_words":(\d+)', prompt)
        }
        scenes = {}
        for name, shape in schema["properties"]["scenes"]["properties"].items():
            number = int(name.split("_")[1])
            free = sum(key.startswith("story_") for key in shape["properties"])
            fault = self.kept.get(number)
            if number not in self.kept or not self.stubborn:
                fault = (
                    self.chance.choice((*FAULTS, *PICTURE_FAULTS))
                    if self.chance.random() < 0.3 else None
                )
            self.kept[number] = fault
            if fault:
                self.planted[fault] += 1
            lines = [f"{subject.capitalize()} {self.chance.choice(CALM)}"]
            while len(lines) < free and len(" ".join(lines).split()) + 7 <= rooms[number]:
                lines.append(f"Bạn ấy {self.chance.choice(CALM)}")
            if fault in FAULTS:
                lines[-1] = FAULTS[fault]
            stage = {
                key: (
                    self.chance.sample(value["items"]["enum"], 1)
                    if value.get("type") == "array" else self.chance.choice(value["enum"])
                )
                for key, value in shape["properties"]["stage"]["properties"].items()
            }
            background = {
                "person": "A child in a sunny garden.", "animal": "A dog in a green meadow.",
                "vietnamese": "Một khu vườn đầy nắng.", "no_background": "",
            }.get(fault, "A sunny garden with soft green hills.")
            prop = (
                {"name_en": "little boy", "side": "up", "size": "huge"} if fault == "bad_prop"
                else {"name_en": "red flower", "side": "left", "size": "small"}
            )
            scenes[name] = {
                "title": f"Cảnh {number}",
                **{f"story_{k}": (lines[k - 1] if k <= len(lines) else "") for k in range(1, free + 1)},
                "key_term": subject, "background_en": background, "props": [prop], "stage": stage,
            }
        answer: dict = {"scenes": scenes}
        if "title" in schema["properties"]:
            answer["title"] = "Bạn nhỏ trong tranh"
        if self.chance.random() < 0.02:
            answer["scenes"].popitem()  # an answer that is not complete
        return json.dumps(answer, ensure_ascii=False)


class Cards:
    def card_for(self, name: str, *, age_months: int):
        facts = tuple(
            CheckedFact(
                id=f"c{n}", band="36-71", kind=kind, part="cánh" if kind == "PART" else None,
                text=text, key_terms=(term,), quote="trích", source_title="Trang",
                source_url="https://vi.wikipedia.org/wiki/x", source_revision="1",
            )
            for n, (kind, text, term) in enumerate(
                (
                    ("WHAT_IT_IS", f"Đây là loài {name}.", name),
                    ("PART", "Nó có đôi cánh.", "cánh"), ("PART", "Nó có cái đuôi.", "đuôi"),
                    ("USE", "Nó giúp ích nhiều.", "giúp"), ("USE", "Nó sống ngoài trời.", "trời"),
                ),
                start=1,
            )
        )
        return CheckedCard(name, "SUBJECT", None, facts, "m@1", "r1", "2026-11-28T00:00:00")


def one(seed: int) -> tuple[str, Counter, list[str]]:
    """One script: what became of it, the faults planted and every broken promise."""

    chance = random.Random(10_000 + seed)
    subject, features = chance.choice(SUBJECTS)
    age = chance.choice((36, 42, 50, 60, 71, 72, 84, 96, 108, 120))
    looked_up = chance.random() < 0.5
    block = build_learning_request(
        context={"age_months": age, "interests_summary": ""}, subject=subject,
        visible_features=features, lesson_notes=None, enabled=True, pipeline=True,
    )
    request = {
        "confirmed_subject": subject, "visible_features": features, "child_age_months": age,
        "topic": "Khám phá", "adult_confirmed_idea": "", "rewrite_instruction": None,
        "learning": block,
    }
    enriched = StoryKnowledge(Cards() if looked_up else None).enrich(request)
    data = dict(enriched.worker_input)
    model = Fake(seed)
    if not learning_story.request_valid(data["learning"]):
        return "REQUEST_REFUSED", model.planted, ["the worker refused the request"]
    try:
        story, learning = learning_story.generate_learning_story(data, model)
    except learning_story.LearningStoryError as error:
        return str(error), model.planted, []
    broken: list[str] = []
    try:
        result = language_audio_app._parse_story_output(
            json.dumps(story, ensure_ascii=False), data
        )
        stored: dict = {}

        class Repository:
            def complete_story_revision(self, **arguments):
                stored.update(arguments)
                return object()

            def fail_story_revision(self, **arguments):
                stored["failed"] = arguments

        story_output.complete_generated_story(
            Repository(), principal=object(),
            reservation=ParentStoryRevisionReservation(
                run_id="r", story_revision_id="s", revision_no=1, understanding_revision=1,
                context_revision=1, source_asset_sha256="a" * 64, worker_input=data,
                request_sha256="b" * 64, receipt_id=None,
            ),
            raw_story={**result, "_learning": learning}, provider_call_id="c", model_id="m",
            model_revision="1", fact_sources=enriched.sources,
        )
    except Exception as error:  # noqa: BLE001 - a story the checks refuse is a broken promise
        reason = getattr(error, "reason_code", None) or getattr(error, "code", None) or error
        return "REFUSED_BY_CHECKS", model.planted, [f"{type(error).__name__}: {reason}"]
    kept = stored["learning"]
    view = ParentStoryLearningV1.model_validate(learning_view(kept))
    narration = " ".join(scene["narration"] for scene in result["scenes"])
    for forbidden in (CLAIM, UNSAFE, FAULTS["question"], "súng", FAULTS["unfinished"] + " "):
        if forbidden in narration:
            broken.append(f"left in the story: {forbidden}")
    if view.fact_source != ("CHECKED" if looked_up else "OBSERVATION"):
        broken.append("wrong fact source")
    for fact in data["learning"]["facts"]:
        if fact["text"].rstrip(".") not in narration:
            broken.append(f"a fact is not told word for word: {fact['text']}")
    for scene, shown in zip(kept["scenes"], result["scenes"], strict=True):
        direction = checked_direction(scene.get("direction"))
        if direction is None:
            broken.append("a scene without a paintable direction")
        elif re.search(r"\b(child|boy|dog)\b", direction["background_en"], re.I):
            broken.append("a person or animal in a background")
        words = len(shown["narration"].split())
        if words > data["learning"]["max_words"]:
            broken.append(f"too long for the age: {words} words")
    return "STORY", model.planted, broken


def main() -> int:
    outcomes, planted, broken = Counter(), Counter(), []
    for seed in range(100):
        outcome, faults, problems = one(seed)
        outcomes[outcome] += 1
        planted.update(faults)
        broken += [f"seed {seed}: {problem}" for problem in problems]
    report = {
        "scripts": 100, "outcomes": dict(outcomes.most_common()),
        "faults_planted": dict(planted.most_common()), "broken_promises": len(broken),
        "examples": broken[:40],
    }
    (HERE / "offline_100_scripts.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 1 if broken else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
