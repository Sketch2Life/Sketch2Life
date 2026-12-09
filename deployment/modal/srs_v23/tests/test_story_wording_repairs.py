"""Guarded wording changes through the reviewed-story and final assembly paths."""

import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
if str(MODAL) not in sys.path:
    sys.path.insert(0, str(MODAL))

from story_writer.checks import _plot_lines
from story_writer.final_narration import (
    _child_wording,
    _staged_motion_wording,
    _unambiguous_actor,
    drop_final_repeats,
)
from story_writer.pipeline import generate_reviewed_story
from story_writer.plan import STORY_KEYS, _make_plot_plan
from story_writer.scene_sheet import default_sheet
from test_story_review_adapter import Model, _data


def _static_data():
    return _data(
        confirmed_subject="bông hoa",
        adult_confirmed_idea="Bông hoa tên là Na.",
        visible_features=["cánh hoa màu hồng"],
    )


def _plan(**changes):
    return _make_plot_plan(_data(**changes), (), name_syllables=3)


@pytest.mark.parametrize(("cloud_is_staged", "shown_verdict"), [
    (True, "PASS"), (True, "UNSAFE"), (False, "PASS"),
])
def test_static_cloud_repair_is_grounded_and_classified_as_shown(cloud_is_staged, shown_verdict, monkeypatch):
    # The written static story remains for plants outside observation mode.
    monkeypatch.setattr("story_writer.pipeline.observes", lambda plan: False)
    data = _static_data()
    plan = _make_plot_plan(data, (), name_syllables=3)
    sheet = default_sheet(plan)
    if not cloud_is_staged:
        sheet.rows[3]["props"] = []
    lines = [
        ["Bông hoa Na ở trong khu vườn.", "Mây xám ngang qua bầu trời."],
        ["Mưa rơi quanh bông hoa.", "Na lắc lư dưới mưa."],
        ["Na chờ trời tạnh mưa.", "Những giọt nước vẫn rơi."],
        ["Đám mây trắng bay đi xa.", "Bông hoa đón ánh nắng."],
        ["Cầu vồng cong trên bầu trời.", "Na ở yên dưới nắng."],
    ]
    draft = {"scenes": [{**row, "narration": narration} for row, narration in zip(sheet.rows, lines, strict=True)]}
    model = Model(draft=draft, verdicts=["PASS", shown_verdict, "PASS"])
    story, _ = generate_reviewed_story(data, (), model)
    grounding = [prompt for system, prompt in model.calls if system.startswith("You read a Vietnamese")]
    safety = [prompt for system, prompt in model.calls if system.startswith("You are a safety checker")]
    wind = "Gió đẩy mây ra xa."
    assert (wind in grounding[0]) == cloud_is_staged
    if cloud_is_staged:
        assert wind in safety[1]
        assert (wind in story["scenes"][3]["narration"]) == (shown_verdict == "PASS")


@pytest.mark.parametrize(("slot", "noun"), [(1, "Bông"), (5, "Mây")])
def test_code_name_skips_nouns_even_before_the_scene_sheet_is_written(slot, noun):
    plan = _plan(adult_confirmed_idea=None, drawing_sha256=f"{slot:08x}" + "0" * 56)
    assert plan.name and plan.name != noun


def test_adult_names_are_kept_and_ambiguity_can_be_removed_from_the_sentence():
    butterfly = _plan(confirmed_subject="con bướm", adult_confirmed_idea="Con bướm tên là Mây.")
    cat = _plan(confirmed_subject="mèo", adult_confirmed_idea="Mèo tên là Bông Bông.")
    line = "Mây bay lên bầu trời."
    assert (butterfly.name, cat.name) == ("Mây", "Bông Bông")
    assert _unambiguous_actor(butterfly, line, ["rainbow"]) == "Chú bướm bay lên bầu trời."
    assert _unambiguous_actor(butterfly, line, ["cloud"]) == ""
    assert _unambiguous_actor(cat, "Bông Bông đứng cạnh bông hoa vàng.", ["flower"]) == (
        "Chú mèo đứng cạnh bông hoa vàng."
    )


def test_final_duplicate_drop_keeps_the_first_copy_and_respects_the_silence_gate():
    data = _data(confirmed_subject="thỏ", adult_confirmed_idea="Thỏ tên là Cốm.")
    plan = _make_plot_plan(data, ())
    repeat = "Cốm đứng yên trong khu vườn."
    rows = {
        n: {
            **dict(zip(STORY_KEYS, lines, strict=False)),
            "stage": {"move": "stay"},
            "background_en": "A sunny garden with green grass and a dry path under open air.",
            "props": [],
        }
        for n, lines in enumerate((
            ["Chú thỏ Cốm đứng yên trong khu vườn.", "Nắng chiếu xuống lối nhỏ."],
            [repeat, "Cốm nhìn quanh khu vườn nhỏ."],
            ["Chú thỏ Cốm nghỉ bên lối nhỏ."],
            ["Gió thổi nhẹ qua vườn."],
            ["Cốm lim dim dưới nắng ấm."],
        ), 1)
    }
    assert _plot_lines(drop_final_repeats(plan, rows)[2]) == ["Cốm nhìn quanh khu vườn nhỏ."]
    paced = _make_plot_plan({**data, "learning": {**data["learning"], "scene_seconds": 7}}, ())
    assert drop_final_repeats(paced, rows) == rows


def test_final_repeat_can_keep_voice_time_with_checked_rest_wording():
    plan = _plan(
        confirmed_subject="thỏ",
        adult_confirmed_idea="Thỏ tên là Cốm.",
        visible_features=["tai dài", "đuôi tròn nhỏ"],
        learning={
            **_data()["learning"], "scene_seconds": 7, "max_words": 23,
        },
    )
    rows = {
        n: {
            **dict(zip(STORY_KEYS, lines, strict=False)),
            "stage": {"move": "stay"},
            "background_en": "A sunny garden with green grass and a dry path under open air.",
            "props": [{"name_en": "flower"}],
        }
        for n, lines in enumerate((
            ["Chú thỏ Cốm đứng yên trong khu vườn.", "Cốm muốn tìm một bông hoa vàng.",
             "Nắng sớm trải khắp khu vườn nhỏ."],
            ["Cốm đứng yên trong khu vườn.", "Tai dài của Cốm rung nhẹ lên."],
            ["Cốm đi dạo quanh bông hoa.", "Cốm bước tới gần bông hoa vàng."],
            ["Bông hoa vàng hiện ra trước mắt Cốm.", "Cốm ngắm nhìn bông hoa xinh xắn."],
            ["Cốm vẫy đuôi tròn nhỏ vui mừng.", "Chú thỏ Cốm hạnh phúc trong khu vườn."],
        ), 1)
    }
    after = drop_final_repeats(plan, rows)
    assert after[1] == rows[1]
    assert _plot_lines(after[2]) == ["Cốm vẫn ở yên trong khu vườn.", "Tai dài của Cốm rung nhẹ lên."]


@pytest.mark.parametrize(("subject", "place", "action", "line", "expected"), [
    ("xe buýt", "village_road", "stay", "Chiếc xe buýt đứng yên trên đường làng.",
     "Chiếc xe buýt dừng lại trên đường làng."),
    ("thuyền", "lake_surface", "stay", "Thân thuyền màu nâu đứng yên.", ""),
    ("bông hoa", "garden", "stay", "Bông hoa đứng yên trong khu vườn.", "Bông hoa đã nở trong khu vườn."),
    ("bông hoa", "garden", "bob", "Bông hoa đứng yên trong khu vườn.", "Bông hoa lắc lư trong khu vườn."),
    ("máy bay", "sky_clouds", "stay", "Chiếc máy bay đứng yên giữa bầu trời.",
     "Chiếc máy bay bay giữa bầu trời."),
    ("máy bay", "sky_clouds", "cross", "Cánh dài của chiếc máy bay vỗ nhẹ.",
     "Gió thổi nhẹ quanh thân máy bay."),
])
def test_motion_wording_uses_the_staged_subject(subject, place, action, line, expected):
    plan = _plan(confirmed_subject=subject, adult_confirmed_idea=None, visible_features=["cánh hoa màu hồng"])
    family = "static" if subject == "bông hoa" else "vehicle"
    assert _staged_motion_wording(plan, {"place": place, "action": action}, line, family) == expected


@pytest.mark.parametrize(("name", "props", "line", "expected"), [
    ("Bông Bông", ["dry_branch"], "Chú đi vòng qua chướng ngại vật.", "Chú đi vòng qua cành khô."),
    ("Bông Bông", ["dry_branch", "puddle"], "Chú đi vòng qua chướng ngại vật.", ""),
    ("Bin", ["market_stall"], "Hành trình của Bin đã hoàn thành.", "Bin đã tới nơi rồi."),
    ("Cốm", ["raindrops"], "Nó chờ đợi cho trời quang.", "Cốm chờ trời tạnh mưa."),
    ("Cốm", ["cloud"], "Nó chờ đợi cho trời quang.", ""),
])
def test_adult_wording_keeps_the_meaning_given_the_staged_props(name, props, line, expected):
    plan = _plan(adult_confirmed_idea=f"Chó tên là {name}.")
    assert _child_wording(plan, {"props": props}, line) == expected
