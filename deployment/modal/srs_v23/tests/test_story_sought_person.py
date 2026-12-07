import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from story_writer.sought_person import neutralise, sought_person, wish_sentence


def test_confirmed_search_and_wish():
    assert sought_person("Vịt đi tìm mẹ.") == "mẹ"
    assert sought_person("Bé muốn gặp bà.") == "bà"
    assert wish_sentence("chú Vịt", "mẹ") == "Chú Vịt muốn đi tìm mẹ."


def test_only_sought_phrase_is_neutralised():
    assert neutralise("Vịt đi tìm mẹ vịt và chiếc xe.", "mẹ", "con vịt") == "Vịt  và chiếc xe."
    assert neutralise("Vịt tìm thấy mẹ.", "mẹ", "con vịt") == "Vịt tìm thấy mẹ."
    assert neutralise("Vịt bên mẹ.", "mẹ", "con vịt") == "Vịt bên mẹ."
    assert neutralise("Mẹ vịt đang chờ ở đó.", "mẹ", "con vịt") == "Mẹ vịt đang chờ ở đó."
    assert sought_person("Vịt tìm thấy mẹ.") is None
    assert sought_person("Vịt đi tìm chó.") is None


def test_grandparents_and_compounds_are_kept_whole():
    assert sought_person("Vịt đi tìm bố mẹ.") == "bố mẹ"
    assert sought_person("Bé muốn gặp bà ngoại.") == "bà ngoại"
    assert sought_person("Vịt đi tìm ông mặt trời.") is None
    assert sought_person("Bé đi tìm bà tiên.") is None


def test_safety_fallback_keeps_wish_in_both_outputs():
    from story_writer.pipeline import safety_fallback

    data = {
        "confirmed_subject": "vịt", "visible_features": [],
        "adult_confirmed_idea": "Vịt đi tìm mẹ.", "child_age_months": 60,
    }
    story, _ = safety_fallback(data)
    opening = story["scenes"][0]["narration"]
    assert "muốn đi tìm mẹ." in opening
    assert story["story"]["opening"] == opening
    assert story["scenes"][0]["action"] == opening
    assert len(opening.split()) <= 30
    assert opening.count(".") <= 3
    assert "tìm thấy mẹ" not in story["scenes"][4]["narration"]
