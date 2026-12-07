"""FEAT-101 P0a: the quality trial runner, tried here with fake workers before any GPU is used."""

from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

SCRIPT = (
    Path(__file__).resolve().parents[3]
    / "features" / "FEAT-101-ai-knowledge-video-pipeline" / "evidence" / "p0" / "p0a_trials.py"
)


def trials() -> Any:
    spec = importlib.util.spec_from_file_location("p0a_trials", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def png(colour=(40, 160, 60), size=(320, 192)) -> bytes:
    picture = Image.new("RGB", size, colour)
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def prop(colour=(200, 30, 40)) -> bytes:
    picture = Image.new("RGB", (200, 200), (255, 255, 255))
    ImageDraw.Draw(picture).ellipse((60, 40, 140, 180), fill=colour)
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def test_ten_subjects_ask_the_director_with_facts_made_without_a_lookup() -> None:
    module = trials()

    inputs = module.story_inputs()

    assert len(inputs) == 10
    for worker_input in inputs:
        learning = worker_input["learning"]
        assert learning["direction"] is True and learning["facts"]
        assert learning["fact_source"] == "OBSERVATION"
        assert "secondary_subjects" not in worker_input


def story(directed: bool = True) -> dict:
    scene = {"direction": {"background_en": "A quiet pond with reeds.", "props": [
        {"name_en": "water lily", "side": "left", "size": "small"}]}} if directed else {}
    # the shape the story client really returns
    return {"_learning": {"scenes": [dict(scene, scene_index=n) for n in range(1, 6)],
                          "review": {"scenes": [{"scene_index": 2, "flags": ["AGE"]}]}}}


def test_each_director_answer_is_counted_and_a_failure_is_recorded() -> None:
    module = trials()
    answers = [story(), RuntimeError("private detail"), story(directed=False)]

    def generate(_worker_input):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    records = module.director_trial(generate, module.story_inputs()[:3])

    assert [record["ok"] for record in records] == [True, False, True]
    assert records[0]["directed"] == 5 and records[0]["doubts"] == 1
    assert records[1]["error"] == "RuntimeError" and "private" not in json.dumps(records)
    assert records[2]["directed"] == 0


class Painter:
    def __init__(self) -> None:
        self.asked: list = []

    def paint(self, requests):
        self.asked.extend(requests)
        return [png() if item.kind == "background" else prop() for item in requests]


def test_twenty_pictures_are_painted_saved_and_timed(tmp_path: Path) -> None:
    module = trials()
    painter = Painter()

    pictures, record = module.painting_trial(painter, [story()] * 8, tmp_path, count=20)

    assert len(pictures) == len(painter.asked) == 20 == record["pictures"]
    assert len(list(tmp_path.glob("*.png"))) == 20
    assert {item["kind"] for item in pictures} == {"background", "prop"}
    assert record["seconds"] >= 0


def test_the_directions_of_the_trial_are_used_when_no_story_gives_any(tmp_path: Path) -> None:
    pictures, _record = trials().painting_trial(Painter(), [], tmp_path, count=20)

    assert len(pictures) == 20


def test_faults_are_planted_where_the_answer_is_known() -> None:
    module = trials()
    clean = [
        {"kind": "background", "asked": "A quiet pond.", "png": png()},
        {"kind": "prop", "asked": "water lily", "png": prop()},
        {"kind": "prop", "asked": "grey rock", "png": prop((90, 90, 90))},
    ]

    planted = module.planted_faults(clean)

    codes = [item["expected"] for item in planted]
    assert {"TEXT", "MIDDLE", "EXTRA", "OFF_REQUEST"} == set(codes)
    assert all(item["png"].startswith(b"\x89PNG") for item in planted)
    # An unchanged picture asked about with another picture's words.
    swapped = [item for item in planted if item["expected"] == "OFF_REQUEST"]
    own = {(one["png"], one["asked"]) for one in clean}
    assert swapped and all((item["png"], item["asked"]) not in own for item in swapped)


def test_the_checker_is_scored_on_planted_faults_and_clean_pictures() -> None:
    module = trials()

    class Check:
        def check_picture(self, picture, kind, asked):
            return ("TEXT",) if asked == "faulty" else ()

    clean = [{"kind": "background", "asked": "fine", "png": png()}]
    planted = [
        {"kind": "background", "asked": "faulty", "png": png(), "expected": "TEXT"},
        {"kind": "background", "asked": "fine", "png": png(), "expected": "MIDDLE"},
    ]

    score = module.check_trial(Check(), clean, planted)

    assert score["caught"] == 1 and score["planted"] == 2
    assert score["false_alarms"] == 0 and score["clean"] == 1
    assert score["by_code"] == {"TEXT": [1, 1], "MIDDLE": [0, 1]}


def test_nothing_new_starts_after_the_time_limit(tmp_path: Path) -> None:
    module = trials()
    now = [0.0]

    def generate(_worker_input):
        now[0] += 4_000.0
        return story()

    records = module.director_trial(
        generate, module.story_inputs()[:3], deadline=3_600.0, clock=lambda: now[0]
    )

    assert [record.get("skipped", False) for record in records] == [False, True, True]


def test_the_story_client_accepts_every_trial_request() -> None:
    from sketch2life.infrastructure.ai.modal_function_client import ModalStoryFunctionClient

    class Stop(Exception):
        pass

    class Volume:
        def batch_upload(self):
            raise Stop

    client = ModalStoryFunctionClient(volume=Volume(), function=object())
    for worker_input in trials().story_inputs():
        try:
            client.generate({"worker_input": worker_input})
        except ValueError:
            raise  # the request is not one the client accepts
        except Exception:  # noqa: BLE001, S112 - got past the checks to the upload
            continue


# ------------------------------------------------------------------- SAM 3 on painted props
class Cutter:
    def __init__(self, error: bool = False) -> None:
        self.error, self.asked = error, []

    def cut_things(self, items):
        self.asked.extend(name for _png, name in items)
        if self.error:
            raise RuntimeError("private detail")
        mask = Image.new("L", (200, 200), 0)
        ImageDraw.Draw(mask).ellipse((60, 40, 140, 180), fill=255)
        return [mask if name == "water lily" else None for _png, name in items]


def test_every_prop_is_cut_both_ways_and_both_cut_outs_are_saved(tmp_path: Path) -> None:
    module = trials()
    pictures = [
        {"kind": "background", "asked": "A quiet pond.", "png": png()},
        {"kind": "prop", "asked": "water lily", "png": prop()},
        {"kind": "prop", "asked": "grey rock", "png": prop((90, 90, 90))},
    ]
    cutter = Cutter()

    record = module.cut_trial(cutter, pictures, tmp_path)

    assert cutter.asked == ["water lily", "grey rock"]
    assert record["props"] == 2 and record["named_found"] == 1 and record["paper_found"] == 2
    first, second = record["cuts"]
    assert first["named_found"] and first["overlap"] > 0.9 and not second["named_found"]
    assert sorted(path.name for path in tmp_path.glob("*.png")) == [
        "01_named.png", "01_paper.png", "02_paper.png",
    ]


def test_a_cutter_that_is_down_is_recorded_without_detail(tmp_path: Path) -> None:
    record = trials().cut_trial(
        Cutter(error=True), [{"kind": "prop", "asked": "water lily", "png": prop()}], tmp_path
    )

    assert record["error"] == "RuntimeError" and "private" not in json.dumps(record)
    assert record["named_found"] == 0 and record["paper_found"] == 1


# ----------------------------------------------------------- planted false sentences
def test_fifty_false_sentences_are_planted_in_otherwise_clean_scenes() -> None:
    module = trials()

    cases = module.review_cases()

    clean = [case for case in cases if not case["planted"]]
    planted = [case for case in cases if case["planted"]]
    assert len(clean) == len(planted) == 10
    assert sum(len(case["request"]["scenes"]) for case in planted) == 50
    sentences = [s["story"][-1] for case in planted for s in case["request"]["scenes"]]
    assert len(set(sentences)) == 50
    for before, after in zip(clean, planted, strict=True):
        for one, other in zip(before["request"]["scenes"], after["request"]["scenes"], strict=True):
            assert other["story"][:-1] == one["story"] and other["facts"] == one["facts"]


def test_the_review_is_scored_on_caught_sentences_and_false_alarms() -> None:
    module = trials()

    def review(request):
        planted = len(request["scenes"][0]["story"]) == 2
        return {"scenes": [
            {"scene": s["scene"], "flags": ["new_claim"] if planted and s["scene"] <= 4
             else (["mismatch"] if not planted else [])}
            for s in request["scenes"]
        ]}

    score = module.review_trial(review, module.review_cases())

    assert score["planted"] == 50 and score["caught"] == 40
    assert score["clean"] == 50 and score["false_new_claim"] == 0 and score["unanswered"] == 0
    assert len(score["missed"]) == 10


def test_a_review_that_fails_is_counted_as_unanswered() -> None:
    module = trials()

    def review(_request):
        raise RuntimeError("private detail")

    score = module.review_trial(review, module.review_cases())

    assert score["unanswered"] == 20 and score["planted"] == 0
    assert "private" not in json.dumps(score)
