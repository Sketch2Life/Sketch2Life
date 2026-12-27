"""Parity against the actual fitted pipeline, with synthetic narration audio."""

# ruff: noqa: E501

import importlib.util
import json
import math
import sys
from pathlib import Path

import pytest
from test_video_layers_pipeline import (
    VideoPipeline,
    _Assembler,
    _draft,
    _Fits,
    _Generator,
    _Narration,
    _Prep,
    _Stretch,
    _Validator,
    _voice_gaps,
    learning_source,
)

from sketch2life.application.video_pipeline.planned_length import (
    ESTIMATE_MARGIN_SECONDS,
    planned_scene_seconds,
    planned_total_seconds,
)

ROOT = Path(__file__).resolve().parents[3]
WORKER = ROOT / "deployment/modal/srs_v23"
sys.path.insert(0, str(WORKER))
spec = importlib.util.spec_from_file_location("worker_planned_length", WORKER / "story_writer/planned_length.py")
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)
from story_writer import fallback, planned_length  # noqa: E402
from story_writer.pipeline import safety_fallback  # noqa: E402

REPLAYS = [
    ["Chó là con vật bốn chân. Chó đi vào sân. Chó có thân hình dài màu nâu. Chó bước đi nhẹ nhàng.", "Chó có bốn chân đứng. Chó đứng trước cổng. Chó có hai tai cụp. Chó nhìn ra ngoài. Chó có mũi đen.", "Chó đi quanh nhà. Chó có đuôi cong lên. Chó đi qua hàng rào. Chó có bốn chân. Chó đi về phía cổng.", "Chó giúp trông nhà. Con chó đứng ngay ngắn trước cửa. Đuôi nó cong lên phía sau.", "Chó đi ra ngoài. Chó có thân hình dài. Chó đi qua sân. Chó có bốn chân. Chó đi về phía cổng."],
    ["Chó là con vật bốn chân. Chó con bước vào sân. Nó đi ngang qua hàng rào.", "Chó có bốn chân đứng. Chó con đứng thẳng bốn chân. Nó đi đến gốc cây to.", "Chó con đi ngang qua bãi cỏ. Nó dừng lại gần gốc cây. Đuôi nó cong lên phía sau.", "Chó giúp trông nhà. Chó con đi đến cửa nhà. Nó đứng yên trước cửa.", "Chó con đi ngang qua sân. Nó bước vào trong nhà. Ngày mới bắt đầu vui vẻ."],
    ["Chó Mây xuất hiện ở khu vườn. Mây háo hức muốn đi dạo một vòng. Mây mong buổi đi chơi thật vui.", "Chó Mây dừng lại ở con đường. Mây chưa thấy lối về. Mây hơi lo vì mọi thứ trông khác lạ.", "Chó Mây tiến qua rừng thưa. Mây nhận ra lối về. Mây biết mình đã tìm đúng hướng.", "Mây nhấp nhô ở bãi cỏ. Mây vui vì đã tìm ra lối. Mây thấy nhẹ nhõm và hết lo.", "Mây ở yên bên sân nhà. Mây thấy yên tâm khi đã về tới nơi. Mây thích buổi đi chơi hôm nay."],
]


def cases(monkeypatch):
    sections = dict(fallback._approved_sections())
    template = sections["walker4"]
    short = fallback._ALT.sub(lambda match: match[1], template)
    long = fallback._ALT.sub(lambda match: match[2], template)
    assert short != long
    monkeypatch.setattr(fallback, "_approved_sections", lambda: sections)
    # The 16 walker4 rows compare estimate and pipeline on the all-short and all-long text, so
    # pacing and the band limit (which some all-long rows exceed) are switched off here.
    monkeypatch.setattr(fallback, "_pace_rows", lambda *_: None)
    monkeypatch.setattr(planned_length, "over_band_scenes", lambda *_: [])
    subject = json.loads((WORKER / "tests/fixtures/round6-real-understanding.json").read_text(encoding="utf-8"))["main_subject"]
    facts = [{"id": "fact-1", "kind": "PART", "part": "tai", "text": "Chó có tai cụp.", "key_terms": ["tai"]},
             {"id": "fact-2", "kind": "PART", "part": "mũi", "text": "Chó có mũi đen.", "key_terms": ["mũi"]}]
    result = []
    def build(label, subj, features, name, selected):
        request = {"plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
                   "fact_count": len(selected), "facts": selected, "fact_source": "OBSERVATION"}
        story, _ = safety_fallback({"confirmed_subject": subj, "visible_features": features,
                                    "adult_confirmed_idea": f"Nhân vật tên là {name}.",
                                    "child_age_months": 60, "learning": request}, facts=selected)
        result.append((label, [scene["narration"] for scene in story["scenes"]]))
    for part in (False, True):
        for name in ("Na", "Bông Bông"):
            for fact in (False, True):
                for variant, template in (("short", short), ("long", long)):
                    sections["walker4"] = template
                    build(f"walker4/{part}/{name}/{fact}/{variant}", subject["label"],
                          subject["visible_features"] + (["chân ngắn"] if part else []), name, facts if fact else [])
    sections["walker4"] = long
    for family, subj, feature in [("walker2", "bé gái", "tay"), ("flyer", "chim", "cánh"),
                                  ("swimmer", "cá", "vây"), ("vehicle", "ô tô", "bánh xe"),
                                  ("static", "bông hoa", "cánh hoa")]:
        for name in ("Na", "Bông Bông"):
            for has_fact in (False, True):
                fact = [{"id": "f1", "kind": "PART", "part": feature,
                         "text": f"{subj.capitalize()} có {feature} đẹp.", "key_terms": [feature]}] if has_fact else []
                build(f"{family}/{name}/{has_fact}", subj, [feature], name, fact)
    result.extend((f"replay/{i}", lines) for i, lines in enumerate(REPLAYS, 1))
    return result


def test_total_estimate_matches_worker_and_fitted_scenes_match_pipeline(monkeypatch):
    rows = []
    for label, lines in cases(monkeypatch):
        source = learning_source()
        for scene, line in zip(source.learning["scenes"], lines, strict=True):
            scene["narration"] = line
        result = VideoPipeline(timeline_generator=_Generator(_draft()), preparation=_Prep(), renderer=_Fits(),
                               narration=_Narration(seconds_per_letter=21.6 / 340), assembler=_Assembler(),
                               validator=_Validator()).run(source)
        estimate = planned_total_seconds(lines)
        assert sum(worker.planned_scene_seconds(lines)) == pytest.approx(estimate, abs=ESTIMATE_MARGIN_SECONDS)
        assert worker.ESTIMATE_MARGIN_SECONDS == ESTIMATE_MARGIN_SECONDS
        # The pipeline reports whole milliseconds; a frame is 1/24 second.
        assert [scene.target_frames / 24 for scene in result.plan.scenes] == pytest.approx(
            planned_scene_seconds(lines), abs=1 / 24
        )
        real = result.plan.total_ms / 1000
        rows.append((label, estimate, real))
    for label, estimate, real in rows:
        print(f"{label}|{estimate:.6f}|{real:.3f}")
    worst = max(0, *(real - estimate for _, estimate, real in rows))
    assert math.ceil(worst * 10 - 1e-9) / 10 == ESTIMATE_MARGIN_SECONDS


def test_the_silence_estimate_equals_the_measured_silence_of_the_voice_chunks(monkeypatch):
    for label, lines in cases(monkeypatch):
        total_ms, gaps = _voice_gaps(lines)
        # Tolerance: 0.05 of a percentage point.
        assert planned_length.planned_silence_share(lines) == pytest.approx(sum(gaps) / total_ms, abs=0.0005), label


# Paced walker4 fallback at age 60, its voice at tempo 0.91 (synthetic): (leg part, name, two facts) -> measured total seconds, silence
# percent, longest gap in ms and gaps over 900 ms.
PACED = {
    (False, "Na", False): (30.000, 28.1, 690, 0),
    (False, "Na", True): (30.000, 26.5, 690, 0),
    (False, "Bông Bông", False): (33.375, 24.1, 771, 0),
    (False, "Bông Bông", True): (34.875, 23.5, 771, 0),
    (True, "Na", False): (30.000, 28.3, 690, 0),
    (True, "Na", True): (30.000, 26.7, 690, 0),
    (True, "Bông Bông", False): (33.250, 24.0, 771, 0),
    (True, "Bông Bông", True): (34.708, 23.4, 771, 0),
}


@pytest.mark.parametrize("case", list(PACED))
def test_the_paced_walker4_fallback_meets_the_owner_thresholds_in_the_real_pipeline(case):
    part, name, with_facts = case
    subject = json.loads((WORKER / "tests/fixtures/round6-real-understanding.json").read_text(encoding="utf-8"))["main_subject"]
    facts = [{"id": "fact-1", "kind": "PART", "part": "tai", "text": "Chó có tai cụp.", "key_terms": ["tai"]},
             {"id": "fact-2", "kind": "PART", "part": "mũi", "text": "Chó có mũi đen.", "key_terms": ["mũi"]}]
    facts = facts if with_facts else []
    story, _ = safety_fallback({"confirmed_subject": subject["label"],
                                "visible_features": subject["visible_features"] + (["chân ngắn"] if part else []),
                                "adult_confirmed_idea": f"Nhân vật tên là {name}.", "child_age_months": 60,
                                "learning": {"plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
                                             "fact_count": len(facts), "facts": facts,
                                             "fact_source": "OBSERVATION"}}, facts=facts)
    total_ms, gaps = _voice_gaps([scene["narration"] for scene in story["scenes"]], 0.91)
    assert 30_000 <= total_ms <= (35 - ESTIMATE_MARGIN_SECONDS) * 1000
    assert sum(gaps) / total_ms <= 0.35 and max(gaps) <= 1_200 and sum(gap > 900 for gap in gaps) <= 3
    seconds, silence, longest, long_gaps = PACED[case]
    assert total_ms / 1000 == pytest.approx(seconds, abs=0.001)
    assert 100 * sum(gaps) / total_ms == pytest.approx(silence, abs=0.05)
    assert (max(gaps), sum(gap > 900 for gap in gaps)) == (longest, long_gaps)


def test_estimates_at_the_slower_tempo_match_the_worker_total_and_fitted_scenes(monkeypatch):
    worst = 0.0
    for label, lines in cases(monkeypatch):
        source = learning_source()
        source.learning["voice_tempo"] = 0.91
        for scene, line in zip(source.learning["scenes"], lines, strict=True):
            scene["narration"] = line
        result = VideoPipeline(timeline_generator=_Generator(_draft()), preparation=_Prep(), renderer=_Fits(),
                               narration=_Narration(seconds_per_letter=21.6 / 340), assembler=_Assembler(),
                               validator=_Validator(), voice_tempo=_Stretch()).run(source)
        planned = planned_scene_seconds(lines, voice_tempo=0.91)
        assert sum(worker.planned_scene_seconds(lines, 0.91)) == pytest.approx(
            sum(planned), abs=ESTIMATE_MARGIN_SECONDS
        ), label
        assert [scene.target_frames / 24 for scene in result.plan.scenes] == pytest.approx(
            planned, abs=1 / 24 + 1e-9
        ), label
        worst = max(worst, result.plan.total_ms / 1000 - sum(planned))
        total_ms, gaps = _voice_gaps(lines, 0.91)
        # The stretched edges no longer fall on the 10 ms windows of the trimming: about 10 ms a
        # clause, under 0.8 of a percentage point of the video.
        assert planned_length.planned_silence_share(lines, 0.91) == pytest.approx(
            sum(gaps) / total_ms, abs=0.008
        ), label
    assert worst <= ESTIMATE_MARGIN_SECONDS + 1e-9
