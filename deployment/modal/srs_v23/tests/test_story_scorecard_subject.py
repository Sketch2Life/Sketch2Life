from story_writer.scorecard import score_story


def test_subject_and_stopped_rain_are_not_unlisted_but_other_flower_is():
    texts = ["Bông hoa rung nhẹ.", "Cánh hoa đung đưa.", "Mưa đã tạnh.",
             "Khóm hoa hiện ra.", "Bông hoa đứng yên."]
    story = {"narrations": texts, "learning": {"scenes": [
        {"direction": {"props": []}} for _ in texts
    ]}}
    faults = score_story(story, subject="bông hoa")["M1"]["unlisted_mentions"]
    assert [(fault["scene"], fault["object"]) for fault in faults] == [(4, "flower_bush")]
