import video_director as director


def test_observation_is_narrated_without_inserting_the_template():
    facts = [{"id": "f1", "text": "The subject is green.", "key_terms": ["green"]}]
    base = {"confirmed_subject": "subject", "learning": {
        "scene_count": 1, "max_words": 25, "fact_source": "OBSERVATION",
    }}
    plan = director._Plan(base, facts)
    scene = {"story_1": "The green subject walks along the path."}
    result = director._narration(plan, 1, plan.story_of(1, scene), [])
    assert "green" in result
    assert facts[0]["text"] not in result
    assert "?" not in result


def test_checked_fact_is_still_inserted():
    facts = [{"id": "f1", "text": "The subject is green.", "key_terms": ["green"]}]
    plan = director._Plan({"confirmed_subject": "subject", "learning": {
        "scene_count": 1, "max_words": 25, "fact_source": "CHECKED",
    }}, facts)
    result = director._narration(plan, 1, ["It walks along the path."], [])
    assert result.startswith(facts[0]["text"])


def test_director_move_schema_is_restricted():
    stage = director._scene_schema(1, 20, 20)["properties"]["stage"]
    assert stage["properties"]["move"]["enum"] == list(director.ALLOWED_MOVES)
    assert director.ls._stage({"move": "wag"})["move"] == "wag"


def test_unknown_director_moves_fall_back_to_stay():
    assert director._allowed_move("sleep") == "stay"
    assert director._allowed_move(None) == "stay"
    assert all(director._allowed_move(move) == move for move in director.ALLOWED_MOVES)
