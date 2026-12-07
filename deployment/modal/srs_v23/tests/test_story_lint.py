"""Regression fixtures for the visual and length checks on directed plots."""
from __future__ import annotations

import sys
from pathlib import Path

MODAL_DIR = Path(__file__).resolve().parents[1]
if str(MODAL_DIR) not in sys.path:
    sys.path.insert(0, str(MODAL_DIR))

from story_lint import lint_story

GOLDEN = (
    ("garden", "A sunny garden beside a wooden fence.",
     "Mít xuất hiện ở khu vườn nhỏ. Mít muốn dạo chơi một vòng thật vui. Nắng sớm trải nhẹ khắp nơi."),
    ("road", "A quiet road with grass along the sides.",
     "Đến con đường nhỏ, chó Mít dừng lại. Chó có bốn chân trong hình. Mít bỗng quên mất lối về quen thuộc."),
    ("forest", "A bright forest with trees and a winding path.",
     "Qua rừng thưa, Mít nhận ra lối về. Chó có chiếc đuôi cong. Lối nhỏ quen thuộc đã ở ngay trước mặt."),
    ("meadow", "A broad meadow with a bright path.",
     "Ở bãi cỏ, Mít nhấp nhô thật vui. Nỗi lo ban nãy đã tan biến. Chuyến dạo chơi sắp kết thúc trong nắng."),
    ("farm", "A quiet yard with a low fence at dusk.",
     "Chiều xuống, Mít dừng lại bên sân nhà. Mít thấy yên tâm vì đã về tới nơi. Buổi dạo chơi kết thúc thật êm đềm."),
)


def _story(lines, name):
    return {"character_name": name, "subject": "chó", "scenes": [{"narration": line} for line in lines]}


def _golden_blocks():
    story = _story([line for _, _, line in GOLDEN], "Mít")
    learning = {
        "facts": [{"text": "Chó có bốn chân trong hình."}, {"text": "Chó có chiếc đuôi cong."}],
        "scenes": [
            {"scene_index": i, "stage": {"place": place}, "setting_en": background}
            for i, (place, background, _) in enumerate(GOLDEN, 1)
        ],
    }
    return story, learning


def test_lint_accepts_a_showable_five_scene_story():
    assert lint_story(*_golden_blocks()) == {}


def test_lint_accepts_only_the_validated_adult_name_outside_the_default_list():
    story, learning = _golden_blocks()
    story.pop("character_name")
    story["title"] = "Chuyến đi của Héo"
    for scene in story["scenes"]:
        scene["narration"] = scene["narration"].replace("Mít", "Héo")

    assert lint_story(story, learning, adult_name="Héo") == {}
    assert "NAME" in lint_story(story, learning, adult_name="Béo")[0]
    assert "NAME" in lint_story(story, learning)[0]


def test_lint_reports_missing_facts_and_ungrounded_narration():
    lines = (
        "Béo đi vào sân. Đuôi Béo cong lên. Béo nhìn mặt trời.",
        "Chó Béo đi vào bãi cỏ. Béo nhìn chiếc bóng bay.",
        "Chó Béo đi ra khỏi bãi cỏ. Bóng bay đã bay lên cao. Béo thở phào nhẹ nhõm.",
        "Chó Béo đi vào khu vực hồ. Mặt nước gợn sóng nhẹ. Béo trông rất hạnh phúc.",
        "Chó Béo đi vào lối đi nhỏ. Lối đi lát đá sạch sẽ. Béo bước nhanh hơn.",
    )
    story = _story(lines, "Béo")
    learning = {"facts": [], "scenes": [
        {"scene_index": i, "stage": {"place": place}, "setting_en": background}
        for i, (place, background) in enumerate((
            ("sky", "A sunny backyard."), ("meadow", "A field with a red balloon."),
            ("pond", "A path leading to a calm lake."), ("pond", "A calm lake with reeds."),
            ("garden", "A stone path with a wooden gate."),
        ), 1)
    ]}
    issues = lint_story(story, learning)
    assert {"NAME", "FACTS", "THIN"} <= issues[0]
    assert "THIN" in issues[2]
    assert {"PLACE", "THING", "MOTION"} <= issues[3]


def test_lint_flags_a_third_repeated_opening():
    story, learning = _golden_blocks()
    for scene in story["scenes"][:3]:
        scene["narration"] = "Mít bước thật chậm. " + scene["narration"]
    issues = lint_story(story, learning)
    assert all("OPENING" in issues[index] for index in (1, 2, 3))


def test_shared_setting_can_reuse_the_same_background():
    story, learning = _golden_blocks()
    for entry in learning["scenes"]:
        entry["stage"]["place"] = "garden"
        entry["setting_en"] = "A sunny garden with a low fence."
    assert all("BACKGROUNDS" not in issues for issues in lint_story(story, learning).values())


def test_lint_can_explicitly_check_for_background_variety():
    story, learning = _golden_blocks()
    learning["scenes"][0]["setting_en"] = learning["scenes"][1]["setting_en"]
    issues = lint_story(story, learning, allow_shared_place=False)
    assert all("BACKGROUNDS" in issues[index] for index in (0, 1, 2))
