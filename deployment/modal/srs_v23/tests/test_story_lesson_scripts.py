"""The fixed lesson scripts: every one assembles, and the adult's choice picks the writer."""

from __future__ import annotations

import json
from pathlib import Path

import learning_story
import pytest
from sketch2life.domain.learning_script import check_learning_script
from story_writer import lesson_scripts as scripts

PACKS = Path(__file__).resolve().parents[4] / "backend/src/sketch2life/resources/lesson_packs"


def _data(script: dict, **more: object) -> dict:
    return {
        "role": "TEACHER", "confirmed_subject": script["subject"], "child_age_months": 54,
        "visible_features": [], "topic": "bài học", "drawing_sha256": "0" * 64,
        "lesson_subject_learning_notes": script["notes"],
        "learning": {"plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
                     "fact_source": "LESSON", "fact_count": 4, "facts": []},
        **more,
    }


@pytest.mark.parametrize("script", scripts.SCRIPTS, ids=[s["subject"] for s in scripts.SCRIPTS])
def test_every_fixed_script_assembles_and_tells_the_four_sentences(script: dict) -> None:
    data = _data(script)

    assert scripts.find_script(data) is script
    story, block = scripts.fixed_story(data, script)

    assert [scene["narration"] for scene in story["scenes"]] == [s[0] for s in script["scenes"]]
    assert all(len(line.split()) <= 23 for line, *_ in script["scenes"])
    assert [fact["id"] for fact in block["facts"]] == [f"lesson-{n}" for n in (1, 2, 3, 4)]
    assert [scene["stage"]["move"] for scene in block["scenes"]][2:4] != ["stay", "stay"]


def test_the_scripts_are_the_scripts_of_the_fifteen_lesson_packs() -> None:
    packs = [json.loads(path.read_text(encoding="utf-8"))["content"]
             for path in PACKS.glob("vi.rv3.*.json")]

    assert {(p["drawing_subject"], p["subject_learning_notes"]) for p in packs} == {
        (s["subject"], s["notes"]) for s in scripts.SCRIPTS
    }


def test_another_drawing_in_the_lesson_has_no_fixed_script() -> None:
    cat = scripts.SCRIPTS[0]

    assert scripts.find_script(_data(cat, confirmed_subject="con thỏ")) is None


def _written(source: str = "MODEL"):
    """A free writer that records what it was asked to write from."""

    asked: list[dict] = []

    def write(data: dict) -> tuple[dict, dict]:
        asked.append(data)
        return {"title": "AI"}, {"script_source": source}

    write.asked = asked
    return write


def test_the_ready_choice_does_not_ask_the_writer() -> None:
    cat = scripts.SCRIPTS[0]
    data = _data(cat)
    data["learning"]["script"] = "READY"
    write = _written()

    story, _ = scripts.lesson_story(data, cat, write, lambda _: True)

    assert story["title"] == cat["title"]
    assert not write.asked


def test_the_ai_writes_from_the_lesson_plan_and_the_teachers_direction() -> None:
    cat = scripts.SCRIPTS[0]
    data = _data(cat, lesson_direction="Định hướng: Mèo giúp bà tìm kính.")
    write = _written()

    story, _ = scripts.lesson_story(data, cat, write, lambda _: True)

    assert story["title"] == "AI"
    assert write.asked == [data]


def test_the_ready_script_stands_in_when_no_model_wrote_the_story() -> None:
    cat = scripts.SCRIPTS[0]

    story, _ = scripts.lesson_story(_data(cat), cat, _written("TEMPLATE"), lambda _: True)

    assert story["title"] == cat["title"]


def test_the_ready_script_stands_in_when_the_writer_fails() -> None:
    cat = scripts.SCRIPTS[0]

    def write(_data: dict):
        raise learning_story.LearningStoryError("LEARNING_SCRIPT_INVALID")

    story, _ = scripts.lesson_story(_data(cat), cat, write, lambda _: True)

    assert story["title"] == cat["title"]
    with pytest.raises(learning_story.LearningStoryError):
        scripts.lesson_story(_data(cat), cat, write, lambda _: False)


def _teacher_scenes(cat: dict) -> str:
    lines = ["Mèo Mướp muốn tìm lại cuộn len đỏ.", "Cuộn len lăn vào gầm ghế tối.",
             "Mướp dỏng đôi tai nhọn lắng nghe.", "Mèo kêu meo meo gọi bạn nhỏ.",
             "Mướp nằm cuộn tròn ngủ ngon trong nhà."]
    props = ["yarn_ball", "chair", "chair", "yarn_ball", "none"]
    return json.dumps({"title": "Mướp tìm cuộn len", "name": "Mướp", "scenes": [
        {"narration": line, "place": "living_room", "prop": prop, "move": "stay"}
        for line, prop in zip(lines, props, strict=True)]}, ensure_ascii=False)


def test_the_teachers_script_is_told_scene_by_scene() -> None:
    cat = scripts.SCRIPTS[0]
    data = _data(cat, lesson_direction="Mèo Mướp muốn tìm lại cuộn len đỏ.")

    story, block = scripts.teacher_story(data, lambda *_: _teacher_scenes(cat))

    assert story["scenes"][4]["narration"] == "Mướp nằm cuộn tròn ngủ ngon trong nhà."
    assert block["script_source"] == "MODEL"
    assert [scene["direction"]["props"][0]["name_en"] for scene in block["scenes"][:4]] == [
        "yarn_ball", "yarn_ball", "chair", "yarn_ball"]
    check_learning_script(story, block, request=data["learning"], subject=cat["subject"])


def test_without_a_teachers_script_or_with_the_ready_choice_nothing_is_told() -> None:
    cat = scripts.SCRIPTS[0]
    ready = _data(cat, lesson_direction="Mèo tìm len.")
    ready["learning"]["script"] = "READY"

    assert scripts.teacher_story(_data(cat), lambda *_: pytest.fail("asked")) is None
    assert scripts.teacher_story(ready, lambda *_: pytest.fail("asked")) is None


def test_a_teachers_script_told_badly_three_times_is_refused() -> None:
    cat = scripts.SCRIPTS[0]
    data = _data(cat, lesson_direction="Mèo Mướp muốn tìm lại cuộn len đỏ.")
    bad = _teacher_scenes(cat).replace("tối.", "tối?")

    with pytest.raises(learning_story.LearningStoryError):
        scripts.teacher_story(data, lambda *_: bad)


def test_each_scene_keeps_its_own_sentence_of_the_teachers_script() -> None:
    cat = scripts.SCRIPTS[0]
    script = ("Mèo Mướp muốn tìm lại cuộn len đỏ. Cuộn len lăn vào gầm ghế tối. "
              "Mướp dỏng đôi tai nhọn lắng nghe. Mèo kêu meo meo gọi bạn nhỏ. "
              "Mướp nằm cuộn tròn ngủ ngon trong nhà.")
    data = _data(cat, lesson_direction=script)
    good = _teacher_scenes(cat)

    _, block = scripts.teacher_story(data, lambda *_: good)

    assert [prop["name_en"] for prop in block["scenes"][1]["direction"]["props"]] == ["yarn_ball", "chair"]
    dropped = good.replace("Mèo kêu meo meo gọi bạn nhỏ.", "Mèo dùng râu dài dò đường.")
    with pytest.raises(learning_story.LearningStoryError):
        scripts.teacher_story(data, lambda *_: dropped)


def test_short_scenes_are_asked_again_and_still_used_when_nothing_is_longer() -> None:
    cat = scripts.SCRIPTS[0]
    data = _data(cat, lesson_direction="Mèo Mướp muốn tìm lại cuộn len đỏ.")
    asked = []

    story, _ = scripts.teacher_story(data, lambda *args: asked.append(args[1]) or _teacher_scenes(cat))

    assert len(asked) == 3 and "ngắn quá" in asked[1]
    assert story["scenes"][0]["narration"] == "Mèo Mướp muốn tìm lại cuộn len đỏ."


def test_a_first_scene_naming_no_place_is_where_the_story_happens() -> None:
    cat = scripts.SCRIPTS[0]
    data = _data(cat, lesson_direction="Mèo Mướp muốn tìm lại cuộn len đỏ.")
    answer = json.loads(_teacher_scenes(cat))
    answer["scenes"][0]["place"] = "beach"

    _, block = scripts.teacher_story(data, lambda *_: json.dumps(answer, ensure_ascii=False))

    assert "living room" in block["scenes"][0]["direction"]["background_en"]


def test_the_request_may_ask_for_the_ready_script_and_nothing_else() -> None:
    block = {
        "schema_version": learning_story.REQUEST_SCHEMA, "scene_count": 5, "scene_seconds": 7,
        "max_words": 23, "fact_count": 4, "facts": [], "fact_source": "LESSON",
        "motion_hints": [], "setting": "", "interest_tags": [], "direction": True, "plot": True,
    }
    assert learning_story.request_valid(block)
    assert learning_story.request_valid({**block, "script": "READY"})
    assert not learning_story.request_valid({**block, "script": "OTHER"})


_CAT_SCRIPT = (
    "Mèo Mướp muốn tìm lại cuộn len đỏ của mình. "
    "Cuộn len lăn vào gầm ghế tối, Mướp không nhìn thấy. "
    "Mướp dỏng đôi tai nhọn lắng nghe, rồi dùng bộ râu dài dò đường dưới gầm ghế. "
    "Tìm được cuộn len, Mướp kêu meo meo gọi bạn nhỏ đến chơi. "
    "Cuối cùng Mướp nằm cuộn tròn ngủ ngon trong nhà, bên cạnh bạn nhỏ."
)
_CAT_TOLD = (
    "Mèo Mướp muốn tìm lại cuộn len đỏ của mình. Mướp đi khắp phòng khách, ngó bên này rồi ngó bên kia.",
    "Cuộn len lăn vào gầm ghế tối, Mướp không nhìn thấy. Mướp cúi đầu nhìn xuống, buồn ơi là buồn.",
    "Mướp dỏng đôi tai nhọn lắng nghe, rồi dùng bộ râu dài dò đường dưới gầm ghế. Sột soạt, sột soạt!",
    "Tìm được cuộn len, Mướp kêu meo meo gọi bạn nhỏ đến chơi. Mình cùng xem Mướp chơi nào!",
    "Cuối cùng Mướp nằm cuộn tròn ngủ ngon trong nhà, bên cạnh bạn nhỏ. Chú mèo thở đều, ấm ơi là ấm.",
)


def _told(*changes: tuple[int, str]) -> str:
    lines = list(_CAT_TOLD)
    for scene, line in changes:
        lines[scene] = line
    moves = ["enter", "stay", "go_to", "stay", "stay"]
    return json.dumps({"title": "Mướp tìm cuộn len", "name": "Mướp", "scenes": [
        {"narration": line, "place": "living_room", "prop": "none", "move": move}
        for line, move in zip(lines, moves, strict=True)]}, ensure_ascii=False)


def test_a_full_telling_of_the_teachers_script_is_taken_at_the_first_asking() -> None:
    cat = scripts.SCRIPTS[0]
    data = _data(cat, lesson_direction=_CAT_SCRIPT)
    asked = []

    story, block = scripts.teacher_story(data, lambda *args: asked.append(args) or _told())

    assert len(asked) == 1
    assert [scene["narration"] for scene in story["scenes"]] == list(_CAT_TOLD)
    assert all(15 <= len(line.split()) <= data["learning"]["max_words"] for line in _CAT_TOLD)
    assert [scene["stage"]["move"] for scene in block["scenes"]] == ["enter", "stay", "go_to", "stay", "stay"]
    assert [prop["name_en"] for prop in block["scenes"][2]["direction"]["props"]] == ["chair"]
    check_learning_script(story, block, request=data["learning"], subject=cat["subject"])


def test_the_teller_of_an_animal_story_is_told_to_ask_the_child_to_listen_or_watch() -> None:
    cat = scripts.SCRIPTS[0]
    asked = []

    scripts.teacher_story(_data(cat, lesson_direction=_CAT_SCRIPT), lambda *args: asked.append(args) or _told())

    system = asked[0][0]
    assert "Không chép câu kiến thức" in system and "Mình cùng nghe Mướp kêu meo meo nào" in system
    assert "Mình cùng xem Bơ quẫy đuôi nào" in system
    assert "Mình cùng nhai rau" not in system and "Mình cùng tưới cây" not in system
    assert "15 đến 23 từ" in system and "không câu hỏi" in system


def test_the_teller_of_a_vehicle_story_is_told_to_call_the_child() -> None:
    plane = next(s for s in scripts.SCRIPTS if s["subject"] == "máy bay")
    asked = []

    with pytest.raises(learning_story.LearningStoryError):
        scripts.teacher_story(
            _data(plane, lesson_direction=_CAT_SCRIPT), lambda *args: asked.append(args) or "{}")

    system = asked[0][0]
    assert "bắt đầu bằng Mình cùng" in system and "Mình cùng tưới cây" in system


@pytest.mark.parametrize(
    "script", [s for s in scripts.SCRIPTS if s["subject"].startswith("con ")
               and s["subject"] != "con thuyền"], ids=lambda s: s["subject"])
def test_a_ready_animal_script_asks_the_child_to_listen_or_watch_once(script: dict) -> None:
    told = " ".join(line for line, *_ in script["scenes"])
    invited = [line for line, *_ in script["scenes"] if "Mình cùng" in line]

    assert told.count("Mình cùng") == 1 and "tay mình" not in told.casefold()
    assert invited[0].split("Mình cùng ")[1].startswith(("nghe ", "xem "))
    assert " nào" in invited[0] and not scripts._other_call(invited[0])


def test_a_call_the_model_adds_to_an_animal_story_is_never_used() -> None:
    cat = scripts.SCRIPTS[0]
    data = _data(cat, lesson_direction=_CAT_SCRIPT)
    called = "Tìm được cuộn len, Mướp kêu meo meo gọi bạn nhỏ đến chơi. Mình cùng kêu meo meo nhé!"
    asked = []

    with pytest.raises(learning_story.LearningStoryError):
        scripts.teacher_story(data, lambda *args: asked.append(args[1]) or _told((3, called)))

    assert len(asked) == 3 and "chỉ rủ trẻ nghe hoặc xem" in asked[1]


@pytest.mark.parametrize("scene, line, complaint", [
    (2, "Mướp dỏng đôi tai nhọn lắng nghe, rồi dùng bộ râu dài dò đường. Mèo có tai nhọn và râu dài.",
     "thiếu: dưới ghế gầm"),
    (4, "Cuối cùng Mướp nằm cuộn tròn ngủ ngon trong nhà, bên cạnh bạn nhỏ. Mèo sống trong nhà để được chăm sóc.",
     "chép câu kiến thức"),
    (3, "Tìm được cuộn len, Mướp kêu meo meo gọi bạn nhỏ đến chơi. Mèo kêu meo meo để gọi người.",
     "chép câu kiến thức"),
])
def test_a_dropped_place_or_a_copied_lesson_sentence_is_asked_again(
    scene: int, line: str, complaint: str,
) -> None:
    cat = scripts.SCRIPTS[0]
    data = _data(cat, lesson_direction=_CAT_SCRIPT)
    asked = []

    def model(_system: str, user: str, *_: object) -> str:
        asked.append(user)
        return _told((scene, line)) if len(asked) == 1 else _told()

    story, _ = scripts.teacher_story(data, model)

    assert len(asked) == 2 and complaint in asked[1]
    assert story["scenes"][scene]["narration"] == _CAT_TOLD[scene]


def test_a_lesson_sentence_the_teacher_wrote_herself_is_part_of_the_story() -> None:
    assert scripts._telling_fault(
        [{"narration": "Mèo kêu meo meo. Mướp gọi bạn nhỏ đến chơi với cuộn len đỏ thật là vui."}],
        23, ["Mèo kêu meo meo."], "Đây là con mèo. Mèo kêu meo meo.") is None


def test_a_telling_without_the_call_is_asked_once_more_and_still_used(monkeypatch) -> None:
    monkeypatch.setattr(scripts, "_ANIMAL_KINDS", frozenset())  # a story that does call the child
    cat = scripts.SCRIPTS[0]
    data = _data(cat, lesson_direction=_CAT_SCRIPT)
    plain = "Tìm được cuộn len, Mướp kêu meo meo gọi bạn nhỏ đến chơi. Bạn nhỏ chạy tới ôm Mướp."
    asked = []

    story, _ = scripts.teacher_story(data, lambda *args: asked.append(args[1]) or _told((3, plain)))

    assert len(asked) == 3 and "lời rủ trẻ làm theo" in asked[1]
    assert story["scenes"][3]["narration"] == plain
