"""Regression cases from the vehicle story captures."""

import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
BACKEND = MODAL.parents[2] / "backend" / "src"
for folder in (MODAL, BACKEND):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from story_writer.checks import obstacle_findings, visual_findings
from story_writer.pipeline import generate_reviewed_story
from story_writer.plan import _make_plot_plan
from test_story_repair_ladder import Writer
from test_story_review_adapter import _data


@pytest.mark.parametrize(
    ("subject", "line", "part"),
    [
        ("máy bay", "Na đứng yên dưới chân cầu vồng.", None),
        ("tàu hỏa", "Nhiều toa tàu nối đuôi nhau di chuyển.", None),
        ("máy bay", "Na giơ chân dưới cầu vồng.", "chân"),
        ("tàu hỏa", "Đuôi tàu hỏa vẫy nhẹ.", "đuôi"),
    ],
)
def test_vehicle_idioms_do_not_name_undrawn_parts(subject, line, part):
    plan = _make_plot_plan(_data(confirmed_subject=subject, visible_features=[]), ())
    scene = {"props": [{"name_en": "rainbow"}]}
    findings = visual_findings(plan, 5, line, scene, (), sheet=("sky_clouds", set()))

    assert [word for code, word in findings if code == "UNKNOWN_PART"] == ([part] if part else [])


@pytest.mark.parametrize(
    ("subject", "line", "action", "resolved"),
    [
        ("xe buýt", "Bánh xe to lăn qua cành khô.", "cross", True),
        ("xe buýt", "Bánh xe to lăn qua cành khô.", "stay", False),
        ("xe buýt", "Bánh xe to không lăn qua cành khô.", "cross", False),
        ("xe buýt", "Bánh xe to lăn qua vũng nước.", "cross", False),
        ("xe buýt", "Bánh xe to lăn qua, cành khô vẫn chắn lối.", "cross", False),
        ("máy bay", "Bánh xe to lăn qua cành khô.", "cross", False),
        ("xe buýt", "Quả bóng lăn qua cành khô.", "cross", False),
    ],
)
def test_wheels_rolling_past_the_listed_obstacle_show_a_road_vehicle_passing(subject, line, action, resolved):
    plan = _make_plot_plan(
        _data(confirmed_subject=subject, visible_features=["bánh xe to"], adult_confirmed_idea=None), (),
    )
    assert obstacle_findings(
        plan, [[], [], [line]], [[], ["dry_branch"], ["dry_branch"]], ["stay", "stay", action],
    ) == ([] if resolved else [("OBSTACLE_NOT_RESOLVED", "dry_branch")])


def test_plane_keeps_the_grounded_ending_when_the_long_scenes_need_templates():
    data = _data(
        confirmed_subject="máy bay",
        visible_features=["cánh dài", "thân màu trắng", "đuôi màu xanh"],
        adult_confirmed_idea="Máy bay tên là Na bay qua đám mây.",
        child_age_months=48,
    )
    data["learning"].update(scene_seconds=7, max_words=23)
    lines = [
        ["Chiếc máy bay Na bay vào bầu trời.", "Thân màu trắng của Na lượn nhẹ nhàng.",
         "Na bay thật chậm trên cao."],
        ["Một đám mây trắng nằm trước mặt Na.", "Cánh dài của chiếc máy bay Na chạm nhẹ.",
         "Na đứng yên giữa đám mây."],
        ["Na bay chậm qua đám mây trắng.", "Đuôi màu xanh của Na lượn đều.",
         "Na bay qua đám mây một cách nhẹ nhàng."],
        ["Na bay tới gần cầu vồng rực rỡ.", "Cầu vồng đỏ cam vàng xanh hiện ra.",
         "Na bay thật chậm bên cạnh cầu vồng."],
        ["Na đứng yên dưới chân cầu vồng.", "Bầu trời trong xanh bao quanh Na.",
         "Chiếc máy bay Na bay thật đẹp."],
    ]
    model = Writer(lines)

    story, block = generate_reviewed_story(data, (), model)

    assert block["scene_sources"] == ["TEMPLATE"] * 4 + ["MODEL"]
    assert block["script_source"] == "MIXED"
    assert story["scenes"][-1]["narration"].startswith(lines[-1][0])
