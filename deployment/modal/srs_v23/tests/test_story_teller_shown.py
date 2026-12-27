"""A told story says only what the video can show, in one way of counting, with no idle sentence."""

from __future__ import annotations

import json

import learning_story
import pytest
from sketch2life.domain.learning_script import check_learning_script
from story_writer import lesson_scripts as scripts

NOTES = "Bướm có hai cái râu và bốn cánh. Bướm dùng vòi dài để hút mật hoa."
WISH = "Bướm Phấp đi tìm bông hoa thơm trong vườn."
FEATURES = ["cánh tím hồng", "hai râu"]
GOOD = (
    ("Sáng nay, bướm Phấp bay vào khu vườn. Phấp đói bụng, đi tìm mật ngọt để ăn.", "enter", "none"),
    ("Phấp bay qua những chiếc lá xanh. Lá không có mật, Phấp vỗ bốn cái cánh bay tiếp.", "cross",
     "puddle"),
    ("Con bướm Phấp có hai cái râu nhỏ xinh. Phấp thấy khóm hoa nhiều màu và bay tới.", "go_to",
     "flower_bush"),
    ("Phấp đậu lên bông hoa và hút mật ngọt. Mình cùng xem Phấp khép cánh tím hồng nào!", "stay", "flower"),
    ("Chiều đến, Phấp no bụng nhờ mật của bông hoa. Bướm Phấp vẫy cánh chào khu vườn.", "stay",
     "flower"),
)


def _data(**more: object) -> dict:
    return {
        "role": "TEACHER", "confirmed_subject": "con bướm", "child_age_months": 54,
        "visible_features": FEATURES, "topic": "bài học", "drawing_sha256": "0" * 64,
        "lesson_subject_learning_notes": NOTES, "lesson_direction": WISH,
        "learning": {"plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
                     "fact_source": "LESSON", "fact_count": 4, "facts": []},
        **more,
    }


def _answer(*changed: tuple[int, str]) -> str:
    lines = [line for line, _move, _prop in GOOD]
    for number, line in changed:
        lines[number - 1] = line
    return json.dumps({"title": "Bướm Phấp tìm hoa", "name": "Phấp", "scenes": [
        {"narration": line, "place": "garden", "prop": prop, "move": move}
        for line, (_line, move, prop) in zip(lines, GOOD, strict=True)]}, ensure_ascii=False)


def _fault(*changed: tuple[int, str], features: list[str] | None = None, direction: str = WISH):
    scenes = json.loads(_answer(*changed))["scenes"]
    return scripts._shown_fault(
        scenes, subject="con bướm", name="Phấp", direction=direction,
        features=FEATURES if features is None else features)


def test_the_corrected_butterfly_story_is_told_and_passes_the_backend_check() -> None:
    data = _data()
    asked: list[tuple] = []

    story, block = scripts.teacher_story(data, lambda *args: asked.append(args) or _answer())

    assert len(asked) == 1 and json.loads(asked[0][1])["visible_parts"] == FEATURES
    assert [scene["narration"] for scene in story["scenes"]] == [line for line, *_ in GOOD]
    check_learning_script(story, block, request=data["learning"], subject="con bướm")


def test_each_scene_shows_the_things_its_own_words_name() -> None:
    _, block = scripts.teacher_story(_data(), lambda *_: _answer())

    props = [[prop["name_en"] for prop in scene["direction"]["props"]] for scene in block["scenes"]]
    assert props[2] == ["flower_bush"] and props[3] == ["flower"] and props[4] == ["flower"]
    assert "puddle" not in props[1]  # the model's own choice: the words never named it
    assert props[0] == []  # the wish names nectar, and nothing is shown before it is found


def test_a_prop_nobody_has_named_is_not_put_in_a_scene() -> None:
    quiet = _answer((2, "Phấp vỗ bốn cái cánh thật đều. Bướm Phấp bay vòng quanh khu vườn rộng."))

    _, block = scripts.teacher_story(_data(), lambda *_: quiet)

    assert block["scenes"][1]["direction"]["props"] == []


@pytest.mark.parametrize(("line", "word"), [
    ("Con bướm Phấp có hai cái râu nhỏ xinh. Phấp bay tới bụi hoa hồng thật to.", "hoa hồng"),
    ("Phấp đậu trên bông hoa to. Bướm Phấp dùng vòi dài để hút mật hoa.", "vòi"),
])
def test_a_thing_the_picture_does_not_show_is_refused(line: str, word: str) -> None:
    assert word in (_fault((3, line)) or "")


def test_a_part_is_not_judged_when_the_drawing_was_not_read() -> None:
    line = "Phấp đậu trên bông hoa to. Bướm Phấp dùng vòi dài để hút mật hoa."

    assert _fault((3, line), features=[]) is None


def test_the_teachers_own_words_are_never_refused() -> None:
    line = "Bướm Phấp bay tới bụi hoa hồng."

    assert _fault((3, line), direction=f"{WISH} {line}") is None


def test_a_sentence_that_only_tells_a_mood_is_refused_and_a_sound_is_kept() -> None:
    idle = "Phấp bay lượn qua những chiếc lá xanh. Cảm giác thật là khoan khoái dễ chịu."

    assert "Cảm giác" in (_fault((2, idle)) or "")
    assert _fault((2, "Phấp vỗ bốn cái cánh thật đều. Phành phạch, phành phạch!")) is None


def test_a_part_is_counted_one_way_in_the_whole_story() -> None:
    pair = "Phấp tạm biệt khu vườn. Đôi cánh của Phấp vẫy chào và bay đi xa."

    fault = _fault((5, pair)) or ""

    assert "bốn cánh" in fault and "đôi cánh" in fault
    assert _fault((5, "Phấp tạm biệt khu vườn. Bướm Phấp vẫy cánh chào và bay đi xa.")) is None


def test_the_old_butterfly_story_is_asked_again_and_then_refused() -> None:
    old = _answer(
        (2, "Bướm Phấp bay đến gần bụi hoa hồng. Bướm có hai cái râu và bốn cánh."),
        (3, "Phấp dừng lại trên một đóa hoa xinh. Bướm dùng vòi dài để hút mật hoa."),
        (4, "Phấp bay lượn qua những chiếc lá xanh. Cảm giác thật là khoan khoái dễ chịu."),
        (5, "Phấp tạm biệt khu vườn rực rỡ sắc màu. Đôi cánh vẫy chào và bay đi xa."),
    )
    asked: list[str] = []

    with pytest.raises(learning_story.LearningStoryError):
        scripts.teacher_story(_data(), lambda *args: asked.append(args[1]) or old)

    assert len(asked) == 3 and all("Lần trước sai" in again for again in asked[1:])


def test_the_writer_is_told_the_rules_of_the_screen() -> None:
    for rule in ("visible_parts", "không viết câu chỉ tả cảm giác", "gọi đúng con số ấy",
                 "có đầu có cuối", "học hoặc làm theo"):
        assert rule in scripts._TELLER


PARTS_ONLY = (
    (1, "Sáng nay, bướm Phấp bay vào khu vườn. Phấp đi tìm một bông hoa thật thơm."),
    (4, "Phấp tìm thấy bông hoa và đậu lên đó. Cánh tím hồng khép vào rồi lại mở ra."),
    (5, "Chiều đến, bướm Phấp đậu lên một bông hoa thơm. Phấp vẫy bốn cái cánh chào khu vườn."),
)


def test_a_story_that_only_names_parts_is_asked_for_the_point_of_the_lesson() -> None:
    asked: list[str] = []

    with pytest.raises(learning_story.LearningStoryError):
        scripts.teacher_story(_data(), lambda *args: asked.append(args[1]) or _answer(*PARTS_ONLY))

    assert len(asked) == 3 and "điều chính của bài" in asked[1] and "hút mật hoa" in asked[1]


@pytest.mark.parametrize(("notes", "point"), [
    (NOTES, "Bướm dùng vòi dài để hút mật hoa."),
    ("Đây là con cá. Cá có vây và đuôi. Cá quẫy đuôi để bơi đi. Cá sống ở dưới nước.",
     "Cá quẫy đuôi để bơi đi."),
    ("Đây là con mèo. Mèo có tai nhọn và râu dài. Mèo kêu meo meo. Mèo sống trong nhà.",
     "Mèo kêu meo meo."),
    ("Đây là cái ô. Ô có cán dài. Ô che cho bé khỏi ướt. Ô để ở góc nhà.", "Ô che cho bé khỏi ướt."),
])
def test_the_point_of_a_lesson_is_its_why_or_its_use(notes: str, point: str) -> None:
    assert scripts._lesson_point(notes, "con vật", "Phấp")[0] == point


def test_a_lesson_of_part_names_alone_asks_for_no_point() -> None:
    assert scripts._lesson_point("Bướm có hai cái râu và bốn cánh.", "con bướm", "Phấp") is None
    scripts.teacher_story(
        _data(lesson_subject_learning_notes="Bướm có hai cái râu và bốn cánh."),
        lambda *_: _answer(*PARTS_ONLY))


def test_the_point_is_looked_for_in_what_the_character_does() -> None:
    scenes = json.loads(_answer(*PARTS_ONLY))["scenes"]
    told = json.loads(_answer())["scenes"]

    assert scripts._point_fault(scenes, notes=NOTES, subject="con bướm", name="Phấp") is not None
    assert scripts._point_fault(told, notes=NOTES, subject="con bướm", name="Phấp") is None


def test_stray_marks_around_the_answer_do_not_cost_another_ask() -> None:
    marked = json.loads(_answer())
    marked["title"] = ", "
    marked["scenes"][0]["narration"] = "," + marked["scenes"][0]["narration"].lower()[:1] + GOOD[0][0][1:]
    asked: list[tuple] = []

    story, _ = scripts.teacher_story(
        _data(), lambda *args: asked.append(args) or json.dumps(marked, ensure_ascii=False))

    assert len(asked) == 1 and story["title"] == "Con bướm"
    assert story["scenes"][0]["narration"] == GOOD[0][0]
