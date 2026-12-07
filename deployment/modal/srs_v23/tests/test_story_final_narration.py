"""Regression checks for grounded narration in the final story."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from story_writer.pipeline import generate_reviewed_story, safety_fallback
from story_writer.planned_length import (
    MAX_SILENCE_SHARE,
    over_band_scenes,
    planned_silence_share,
)
from test_story_review_adapter import Model, _data, _draft


def test_short_walker4_uses_checked_sentences_without_an_extra_call():
    draft = _draft()
    beats = [
        ("garden", "enter", [], ["Chú chó Mít đi vào trong vườn.", "Mít muốn tìm một bông hoa."]),
        ("garden", "stay", ["puddle"], ["Mít dừng trước vũng nước.", "Chú chó nhìn xuống lối đi."]),
        ("garden", "cross", ["puddle"], ["Mít bước qua vũng nước.", "Chú đi tiếp thật chậm."]),
        ("meadow", "go_to", ["flower"], ["Mít đi tới bãi cỏ xanh.", "Mít đến gần một bông hoa."]),
        ("meadow", "stay", ["flower"], ["Mít đứng bên bông hoa.", "Mít nhìn quanh."]),
    ]
    for scene, (place, action, props, narration) in zip(draft["scenes"], beats, strict=True):
        scene.update(place=place, action=action, props=props, narration=narration)
    data = _data(adult_confirmed_idea="Chó tên là Mít muốn tìm một bông hoa.")
    data["learning"].update(scene_seconds=7, max_words=23)
    model = Model(draft=draft)

    story, block = generate_reviewed_story(data, (), model)

    narrations = [scene["narration"] for scene in story["scenes"]]
    assert block["script_source"] == "MODEL"
    assert len(model.calls) == 5
    assert planned_silence_share(narrations, block["voice_tempo"]) <= MAX_SILENCE_SHARE
    assert not over_band_scenes(narrations, 7, block["voice_tempo"])
    for n, (text, (_, _, _, original)) in enumerate(zip(narrations, beats, strict=True), 1):
        assert all(line in text for line in original), n
        assert text in model.calls[-1][1]
        assert len(text.split()) <= 23 and text.count(".") <= 3


def test_opening_drops_undrawn_prop_even_if_lister_misses_it():
    draft = _draft()
    sentence = "Mít ngắm những khóm hoa hồng và vàng."
    draft["scenes"][0]["narration"][1] = sentence
    model = Model(draft=draft)
    story, block = generate_reviewed_story(_data(), (), model)
    assert block["script_source"] == "MODEL"
    assert sentence not in story["scenes"][0]["narration"]
    assert not block["scenes"][0]["direction"]["props"]
    assert sentence not in model.calls[-1][1]
    assert len(model.calls) == 5


def test_boat_template_does_not_claim_the_rainbow_has_already_appeared():
    data = _data(
        confirmed_subject="thuyền",
        adult_confirmed_idea="Thuyền tên là Mít muốn tìm cầu vồng.",
    )
    story, _ = safety_fallback(data, facts=())
    assert "cầu vồng" not in story["scenes"][0]["narration"].lower()
    assert story["scenes"][0]["narration"] == "Chiếc thuyền Mít lướt đi trên mặt hồ. Mít tiến tới phía trước."
