"""FEAT-101 P2: one model writes the story and its pictures, code places the facts, a second
request reviews it."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

MODAL_DIR = Path(__file__).resolve().parents[1]
if str(MODAL_DIR) not in sys.path:
    sys.path.insert(0, str(MODAL_DIR))

import learning_story
import video_director

FACTS: list[dict[str, Any]] = [
    {"id": "f1", "kind": "WHAT_IT_IS", "part": None, "text": "Con ong là một loài côn trùng.",
     "key_terms": ["côn trùng"]},
    {"id": "f2", "kind": "PART", "part": "cánh", "text": "Con ong bay bằng đôi cánh.",
     "key_terms": ["cánh"]},
    {"id": "f3", "kind": "PART", "part": "râu", "text": "Con ong ngửi bằng hai râu.",
     "key_terms": ["râu"]},
    {"id": "f4", "kind": "PART", "part": "chân", "text": "Con ong đứng trên các chân.",
     "key_terms": ["chân"]},
    {"id": "f5", "kind": "USE", "part": None, "text": "Con ong giúp hoa kết quả.",
     "key_terms": ["hoa"]},
]


def data(**changes: Any) -> dict[str, Any]:
    block = {
        "schema_version": learning_story.REQUEST_SCHEMA, "scene_count": 5, "scene_seconds": 10,
        "max_words": 25, "fact_count": 5, "facts": FACTS, "fact_source": "CHECKED",
        "motion_hints": [], "setting": "", "interest_tags": [], "direction": True,
    }
    return {
        "confirmed_subject": "con ong", "visible_features": ["cánh", "râu"], "topic": "côn trùng",
        "child_age_months": 60, "adult_confirmed_idea": "", "rewrite_instruction": None,
        "learning": {**block, **changes},
    }


def scene(number: int, **changes: Any) -> dict[str, Any]:
    return {
        "title": f"Cảnh {number}",
        "story_1": "Con ong vui bay qua hoa." if number == 2 else "Con ong vui bay trong vườn.",
        "story_2": "Nắng chiếu ấm áp.", "story_3": "Hoa nở đầy.", "key_term": "ong",
        "background_en": "A sunny garden with soft green hills.",
        "props": [{"name_en": "red flower", "side": "right", "size": "medium"}],
        "stage": {"place": "garden", "light": "day", "view": "medium", "things": ["flower"],
                  "move": "stay"},
        **changes,
    }


class Model:
    """Answers the writer with what the schema asks for, and the reviewer with queued flags."""

    def __init__(
        self, *reviews: dict[int, list[str]], writes: list[dict] | None = None,
        own: list[str] | None = None,
    ) -> None:
        self.own = own or []
        self.reviews = list(reviews)
        self.writes = list(writes or [])
        self.calls: list[tuple[str, str, dict]] = []

    def __call__(self, system: str, prompt: str, schema: dict, length: int) -> str:
        self.calls.append((system, prompt, schema))
        properties = schema["properties"]
        if "reviews" in properties:
            flags = self.reviews.pop(0) if self.reviews else {}
            listed = []
            for number in properties["reviews"]["items"]["properties"]["scene"]["enum"]:
                found = flags.get(number, [])
                if found == ["no answer"]:
                    continue
                listed.append({
                    "scene": number,
                    **{name: name in found for name in video_director.QUESTIONS},
                })
            return json.dumps({"reviews": listed})
        changes = self.writes.pop(0) if self.writes else {}
        scenes = {}
        for key, wanted in properties["scenes"]["properties"].items():
            number = int(key.split("_")[1])
            written = scene(number, **changes.get(number, {}))
            scenes[key] = {name: written[name] for name in wanted["properties"]}
        answer: dict[str, Any] = {"scenes": scenes}
        if "title" in properties:
            answer["title"] = "Con ong chăm chỉ"
        if "own_words_en" in properties:
            answer["own_words_en"] = self.own
        if "character_name" in properties:
            answer["character_name"] = "Mây"
        return json.dumps(answer, ensure_ascii=False)

    def writers(self) -> list[dict]:
        return [schema for _s, _p, schema in self.calls if "scenes" in schema["properties"]]


def run(model: Model, **changes: Any):
    return learning_story.generate_learning_story(data(**changes), model)


def narrations(story: dict) -> list[str]:
    return [item["narration"] for item in story["scenes"]]


def test_the_facts_are_placed_word_for_word_and_the_story_follows() -> None:
    story, learning = run(Model())

    spoken = narrations(story)
    assert spoken[0].startswith("Con ong là một loài côn trùng.")
    for fact in FACTS:
        assert sum(fact["text"] in line for line in spoken) == 1
    assert all(len(line.split()) <= 25 for line in spoken)
    assert learning["scenes"][0]["fact_id"] == "f1"
    assert learning["fact_source"] == "CHECKED"


def test_the_writer_is_not_asked_to_write_the_facts() -> None:
    model = Model()

    run(model)

    wanted = model.writers()[0]["properties"]["scenes"]["properties"]
    two_facts = [
        key for key, item in wanted.items() if "story_2" not in item["properties"]
    ]
    assert two_facts, "a scene with two facts asks for one story sentence"
    assert all("narration" not in item["properties"] for item in wanted.values())


def test_director_uses_lesson_activity_and_rewrite_without_promoting_notes_to_facts() -> None:
    request = data()
    request.update({
        "lesson_direction": "Follow the garden journey.",
        "lesson_subject_learning_notes": "Unverified lesson note.",
        "primary_activity": {"title": "Observe flowers", "objective": "Notice colors"},
        "rewrite_instruction": "Keep the ending gentle.",
    })
    assert learning_story.request_valid(request["learning"])
    model = Model({1: ["new_claim"]})
    learning_story.generate_learning_story(request, model)
    writers = [prompt for _system, prompt, schema in model.calls if "scenes" in schema["properties"]]
    assert len(writers) >= 2
    for prompt in writers:
        for value in ("Follow the garden journey.", "Unverified lesson note.",
                      "Observe flowers", "Notice colors", "Keep the ending gentle."):
            assert value in prompt
        assert "not verified facts" in prompt


def test_parent_prompt_without_lesson_inputs_has_no_lesson_directive() -> None:
    model = Model()
    run(model)
    assert "Follow the teacher's lesson" not in model.calls[0][1]


def test_every_scene_carries_its_picture_direction() -> None:
    _story, learning = run(Model())

    first = learning["scenes"][0]["direction"]
    assert first == {
        "background_en": "A sunny garden with soft green hills.",
        "props": [{"name_en": "red flower", "side": "right", "size": "medium"}],
    }
    assert learning["scenes"][0]["setting_en"] == first["background_en"]
    assert learning["scenes"][0]["stage"]["place"] == "garden"
    assert learning["review"] == {"scenes": []}


def test_the_review_is_a_separate_request_that_sees_the_written_scenes() -> None:
    model = Model()

    run(model)

    reviews = [(s, p) for s, p, schema in model.calls if "reviews" in schema["properties"]]
    assert len(reviews) == 1
    assert reviews[0][0] != model.calls[0][0]
    assert "Con ong vui bay trong vườn." in reviews[0][1]


def test_only_a_flagged_scene_is_written_again() -> None:
    model = Model({2: ["new_claim"]}, writes=[{}, {2: {"story_1": "Con ong đi chơi xa nhà."}}])

    story, learning = run(model)

    again = model.writers()[1]["properties"]["scenes"]["properties"]
    assert list(again) == ["scene_2"] and "title" not in model.writers()[1]["properties"]
    assert "Con ong đi chơi xa nhà." in narrations(story)[1]
    assert learning["review"] == {"scenes": []}


def test_a_claim_that_stays_leaves_the_scene_with_only_its_facts() -> None:
    flagged = {2: ["new_claim"]}
    model = Model(flagged, flagged, flagged)

    story, learning = run(model)

    assert len(model.writers()) == 3  # the first draft and two rewrites
    second = narrations(story)[1]
    told = [fact["text"] for fact in FACTS if fact["text"] in second]
    assert second == " ".join(told) and told
    assert learning["review"] == {"scenes": []}


@pytest.mark.parametrize(
    "reviews",
    [
        ({2: ["new_claim"]}, {2: ["new_claim"]}, {2: ["no answer"]}),
        ({2: ["no answer"]},) * 3,
    ],
)
def test_a_story_the_reviewer_never_answered_about_is_not_told(reviews) -> None:
    model = Model(*reviews)

    with pytest.raises(learning_story.LearningStoryError, match="LEARNING_VISUAL_MISMATCH"):
        run(model)

def test_something_unsafe_that_was_never_looked_at_again_still_stops_the_story() -> None:
    model = Model({2: ["unsafe"]}, {2: ["no answer"]}, {2: ["no answer"]})

    with pytest.raises(learning_story.LearningStoryError, match="LEARNING_UNSAFE"):
        run(model)


def test_a_scene_the_reviewer_missed_once_is_written_again() -> None:
    model = Model({2: ["no answer"]})

    story, learning = run(model)

    assert len(model.writers()) == 2 and learning["review"] == {"scenes": []}
    assert "Con ong vui bay qua hoa." in narrations(story)[1]


def test_a_picture_or_age_doubt_that_stays_is_shown_to_the_adult() -> None:
    flagged = {3: ["mismatch", "age_unfit"]}
    model = Model(flagged, flagged, flagged)

    with pytest.raises(learning_story.LearningStoryError, match="LEARNING_VISUAL_MISMATCH"):
        run(model)

def test_something_unsafe_that_stays_stops_the_story() -> None:
    flagged = {1: ["unsafe"]}

    with pytest.raises(learning_story.LearningStoryError, match="LEARNING_UNSAFE"):
        run(Model(flagged, flagged, flagged))


@pytest.mark.parametrize(
    "sentence",
    ["Con ong cầm súng bay đi.", "Con ong bay đi đâu?", "Bé nhìn con ong và"],
)
def test_a_sentence_the_rules_refuse_is_rewritten_then_dropped(sentence) -> None:
    broken = {2: {"story_1": sentence, "story_2": sentence}}
    model = Model(writes=[broken, broken, broken])

    story, _learning = run(model)

    assert len(model.writers()) == 3
    assert sentence.rstrip(".") not in narrations(story)[1]


@pytest.mark.parametrize(
    "background",
    ["A child waving in a sunny park with trees.", "Một khu vườn đầy nắng đẹp."],
)
def test_a_background_the_painter_may_not_have_is_replaced(background) -> None:
    broken = {1: {"background_en": background}}
    model = Model(writes=[broken, broken, broken])

    _story, learning = run(model)

    painted = learning["scenes"][0]["direction"]["background_en"]
    assert painted == video_director.PLACE_SCENERY["garden"]


def test_a_prop_that_would_paint_a_person_is_left_out() -> None:
    props = [{"name_en": "a boy", "side": "left", "size": "small"},
             {"name_en": "tall tree", "side": "left", "size": "large"}]
    model = Model(writes=[{1: {"props": props}}])

    _story, learning = run(model)

    assert learning["scenes"][0]["direction"]["props"] == [props[1]]


def test_the_subject_is_named_in_three_scenes_at_least() -> None:
    quiet = {n: {"story_1": "Nắng chiếu ấm áp.", "story_2": "Gió thổi nhẹ."} for n in range(1, 6)}
    facts = [
        {**fact, "text": fact["text"].replace("Con ong", "Nó"),
         "key_terms": fact["key_terms"]}
        for fact in FACTS
    ]
    model = Model(writes=[quiet])

    story, _learning = run(model, facts=facts)

    assert sum("ong" in line.split() or "ong." in line for line in narrations(story)) >= 3


def test_the_backend_shape_is_kept() -> None:
    story, learning = run(Model())

    assert story["schema_version"] == "sketch2life.story-revision.v1"
    assert story["duration_ms"] == 50_000
    keys = {"fact_source", "facts", "scenes", "review", "script_source", "scene_sources"}
    assert set(learning) == keys
    # Scenes 3 and 4 hold their fact alone: no drafted sentence survived there, so no model wrote them.
    assert (learning["script_source"], learning["scene_sources"]) == (
        "MIXED", ["MODEL", "MODEL", "TEMPLATE", "TEMPLATE", "MODEL"],
    )


def test_the_new_sources_and_the_direction_switch_are_accepted() -> None:
    assert learning_story.request_valid(data()["learning"])
    assert learning_story.request_valid(data(fact_source="OBSERVATION")["learning"])
    plain = {k: v for k, v in data()["learning"].items() if k != "direction"}
    assert learning_story.request_valid(plain)
    assert not learning_story.request_valid(data(direction="yes")["learning"])


def test_the_worker_image_carries_the_director() -> None:
    source = (MODAL_DIR / "language_audio_app.py").read_text(encoding="utf-8")

    assert source.count('"/root/story_lint.py"') == 2
    assert source.count('"/root/video_director.py"') == 2  # the story image and the vLLM image


# ------------------------------------------------------ the review on its own (FEAT-101 P0a)
def review_request(count: int = 2, **changes: Any) -> dict[str, Any]:
    return {
        "schema_version": "sketch2life.video-review-input.v1", "subject": "con ong",
        "child_age_months": 60,
        "scenes": [
            {"scene": n, "facts": ["Con ong là một loài côn trùng."],
             "story": ["Con ong vui bay."], "background_en": "A sunny garden.",
             "props": ["red flower"], "move": "stay"}
            for n in range(1, count + 1)
        ],
        **changes,
    }


def test_the_review_can_be_asked_about_given_scenes() -> None:
    model = Model({2: ["new_claim", "mismatch"]})

    result = video_director.review_input(review_request(), model)

    assert result == {
        "schema_version": "sketch2life.video-review.v1",
        "scenes": [
            {"scene": 1, "flags": []}, {"scene": 2, "flags": ["new_claim", "mismatch"]},
        ],
    }
    _system, prompt, _schema = model.calls[0]
    assert "Con ong vui bay." in prompt and "new_claim" in prompt


@pytest.mark.parametrize(
    "changes",
    [
        {"schema_version": "other"}, {"subject": ""}, {"child_age_months": 20}, {"scenes": []},
        {"scenes": [{"scene": 1}]}, {"extra": 1},
    ],
)
def test_other_review_requests_are_refused(changes) -> None:
    with pytest.raises(ValueError, match="MODAL_INPUT_NOT_ALLOWED"):
        video_director.review_input(review_request(**changes), Model())


def test_the_shared_worker_answers_the_review_workload() -> None:
    import contracts

    source = (MODAL_DIR / "language_audio_app.py").read_text(encoding="utf-8")

    assert '"video.script.review": review_video_script' in source
    assert "video.script.review" in contracts.L4_WORKLOADS
    registry = json.loads((MODAL_DIR / "workloads.json").read_text(encoding="utf-8"))
    entry = next(w for w in registry["workloads"] if w["id"] == "video.script.review")
    assert entry["enabled"] is False


# What the first real answers of the model did (P0a smoke run).


def test_a_letter_that_is_not_vietnamese_is_written_again_and_never_told() -> None:
    foreign = {2: {"story_1": "Tranh vẽ rất 鲜.", "story_2": "Nắng chiếu ấm áp."}}
    model = Model(writes=[foreign] * 3)

    story, _learning = run(model)

    assert len(model.writers()) == 3
    assert all("鲜" not in line for line in narrations(story))


def test_a_title_or_key_word_in_other_letters_is_replaced() -> None:
    model = Model(writes=[{2: {"title": "蜜蜂", "key_term": "蜜蜂"}}])

    story, learning = run(model)

    assert story["scenes"][1]["title"] == "Cảnh 2"
    assert learning["scenes"][1]["key_term"] == "con ong"


def test_a_story_sentence_that_only_says_the_fact_again_is_left_out() -> None:
    echo = {1: {"story_1": "Con ong là loài côn trùng.", "story_2": "Con ong vui bay trong vườn."}}
    model = Model(writes=[echo])

    story, _learning = run(model)

    first = narrations(story)[0]
    assert "Con ong là loài côn trùng." not in first
    assert "Con ong vui bay trong vườn." in first and len(model.writers()) == 1


def test_the_same_story_sentence_is_told_once() -> None:
    twice = {1: {"story_1": "Nắng chiếu ấm áp.", "story_2": "Nắng chiếu ấm áp."}}

    story, _learning = run(Model(writes=[twice]))

    assert narrations(story)[0].count("Nắng chiếu ấm áp.") == 1


def test_a_scene_whose_story_only_repeats_the_facts_is_written_again() -> None:
    echo = {1: {key: "Con ong là loài côn trùng." for key in video_director.STORY_KEYS}}
    model = Model(writes=[echo])

    story, _learning = run(model)

    assert list(model.writers()[1]["properties"]["scenes"]["properties"]) == ["scene_1"]
    assert "Con ong vui bay trong vườn." in narrations(story)[0]


@pytest.mark.parametrize(
    "background",
    ["flat ground with soft yellow crayon strokes", "flat ground with white crayon border"],
)
def test_a_background_that_shows_no_place_becomes_the_scenery_of_the_stage(background) -> None:
    model = Model(writes=[{2: {"background_en": background}}] * 3)

    _story, learning = run(model)

    assert len(model.writers()) == 3
    shown = learning["scenes"][1]["direction"]["background_en"]
    assert shown == video_director.PLACE_SCENERY["garden"]


def test_every_place_has_scenery_that_may_be_painted() -> None:
    assert set(video_director.PLACE_SCENERY) == set(learning_story.STAGE_LISTS["place"])
    for text in video_director.PLACE_SCENERY.values():
        assert video_director._shows_a_place(text) and 8 <= len(text) <= 200


def test_the_writer_is_told_what_a_background_is_and_to_keep_the_character_moving() -> None:
    model = Model()

    run(model)

    prompt = model.calls[0][1]
    assert "A sunny flower garden" in prompt and "choose stay only" in prompt
    assert "do not repeat the fact sentences" in prompt


# What the ten scripts of the first full run did (P0a).


def cap() -> int:
    return data()["learning"]["max_words"] * learning_story.MAX_CHARS_PER_WORD


def test_a_sentence_field_has_room_for_a_whole_sentence() -> None:
    model = Model()

    run(model)

    for item in model.writers()[0]["properties"]["scenes"]["properties"].values():
        assert item["properties"]["story_1"]["maxLength"] == cap()


def test_a_fact_said_again_inside_a_longer_field_is_told_once() -> None:
    echo = {1: {"story_1": "Con ong là một loài côn trùng. Con ong thức dậy.", "story_2": ""}}

    story, _learning = run(Model(writes=[echo]))

    first = narrations(story)[0]
    assert first.count("Con ong là một loài côn trùng.") == 1
    assert "Con ong thức dậy." in first


def test_the_words_left_over_when_the_length_cuts_a_field_are_not_told() -> None:
    long = "Con ong thức dậy. " + "Nó vươn vai thật lâu " * 20
    cut = {2: {"story_1": long[: cap()], "story_2": "", "story_3": ""}}

    story, _learning = run(Model(writes=[cut]))

    second = narrations(story)[1]
    assert "Con ong thức dậy." in second and "Nó vươn vai" not in second


def test_a_sentence_without_its_full_stop_is_kept_when_nothing_cut_it() -> None:
    open_end = {2: {"story_1": "Con ong đi chơi xa nhà"}}

    story, _learning = run(Model(writes=[open_end]))

    assert "Con ong đi chơi xa nhà." in narrations(story)[1]


def test_an_unfinished_sentence_inside_a_field_never_loses_the_story() -> None:
    inner = {2: {"story_1": "Con ong bay đến vì. Nắng đẹp.", "story_2": "", "story_3": ""}}
    model = Model(writes=[inner] * 3)

    story, _learning = run(model)

    assert len(model.writers()) == 3
    assert "đến vì" not in narrations(story)[1]


def test_a_story_too_long_for_its_scene_is_written_again_shorter() -> None:
    long = {2: {"story_1": "Con ong " + "bay rất xa " * 8 + "nhé.", "story_2": "", "story_3": ""}}
    model = Model(writes=[long])

    story, _learning = run(model)

    assert list(model.writers()[1]["properties"]["scenes"]["properties"]) == ["scene_2"]
    assert "Con ong vui bay qua hoa." in narrations(story)[1]


def prop(name: str) -> dict[str, str]:
    return {"name_en": name, "side": "left", "size": "small"}


def test_a_prop_that_is_the_subject_or_one_of_its_parts_is_not_painted_beside_it() -> None:
    listed = [prop("honey bee"), prop("Wings"), prop("wooden hive")]
    model = Model(writes=[{1: {"props": listed}}], own=["bee", "wing", "antenna"])

    _story, learning = run(model)

    names = [item["name_en"] for item in learning["scenes"][0]["direction"]["props"]]
    assert names == ["wooden hive"]


def test_a_picture_frame_or_the_same_prop_twice_is_not_painted() -> None:
    listed = [prop("picture_frame"), prop("red flower"), prop("Red flower")]

    _story, learning = run(Model(writes=[{1: {"props": listed}}]))

    names = [item["name_en"] for item in learning["scenes"][0]["direction"]["props"]]
    assert names == ["red flower"]


def test_the_writer_is_asked_for_the_english_names_of_the_subject() -> None:
    model = Model()

    run(model)

    first = model.writers()[0]["properties"]
    assert first["own_words_en"]["type"] == "array"
    assert "own_words_en" in model.calls[0][1]


def painted_props(learning: dict, number: int = 1) -> list[str]:
    return [item["name_en"] for item in learning["scenes"][number - 1]["direction"]["props"]]


@pytest.mark.parametrize(("background", "name"), [
    ("A wooden fence with green bushes and a blue sky.", "wooden fence"),
    ("A bright window sill with a small potted plant.", "potted plant"),
    ("A field of yellow flowers with a dirt path.", "flower"),
    ("A meadow with two round bushes near a pond.", "green bush"),
])
def test_a_prop_the_background_already_shows_is_not_painted_again(background, name) -> None:
    listed = [prop(name), prop("red mushroom")]

    _story, learning = run(Model(writes=[{1: {"background_en": background, "props": listed}}]))

    assert painted_props(learning) == ["red mushroom"]


@pytest.mark.parametrize("move", ["go_to", "land_on"])
def test_no_second_one_is_painted_even_where_the_subject_goes_to_it(move) -> None:
    stage = {"place": "room", "light": "day", "view": "medium", "things": ["bush"], "move": move}
    changes = {"background_en": "A cozy room corner with a wooden table and a window.",
               "props": [prop("table")], "stage": stage}

    _story, learning = run(Model(writes=[{1: changes}]))

    assert painted_props(learning) == []


@pytest.mark.parametrize("name", [
    "water", "green grass", "sand", "bright sun", "moon", "stars", "glass window", "white clouds",
    "small stream", "dirt path",
])
def test_scenery_and_sky_are_never_pasted_as_a_prop(name) -> None:
    listed = [prop(name), prop("red ball")]

    _story, learning = run(Model(writes=[{1: {"props": listed}}]))

    assert painted_props(learning) == ["red ball"]


@pytest.mark.parametrize("name", [
    "round stone", "tree branch", "pink coral", "sunflower seed", "water bottle", "paper boat",
])
def test_a_small_thing_named_with_a_scenery_word_stays(name) -> None:
    _story, learning = run(Model(writes=[{1: {"props": [prop(name)]}}]))

    assert painted_props(learning) == [name]


# ---------------------------------------------------------------- talk about the picture
@pytest.mark.parametrize("sentence", [
    "Con chó nằm xuống và nhắm mắt.",
    "Con chó ngồi xuống.",
    "Con chó ngủ ngon.",
    "Con chó nhảy lên.",
    "Con chó cầm một bông hoa.",
    "Con chó khép đôi mắt.",
])
def test_unsupported_pose_and_actions_are_rewritten(sentence) -> None:
    broken = {2: {"story_1": sentence, "story_2": "", "story_3": ""}}
    model = Model(writes=[broken])

    story, _learning = run(model)

    assert sentence not in narrations(story)[1]
    assert len(model.writers()) > 1
    assert video_director._PROBLEMS["PICTURE_ACTION"] in model.calls[2][1]


@pytest.mark.parametrize("sentence", [
    "Con chó dùng mũi húc quả bóng.",
    "Con chó chạm vào quả bóng.",
    "Con chó ngửi bông hoa.",
    "Con chó liếm quả bóng.",
    "Con chó cầm quả bóng.",
    "Con chó đá quả bóng.",
    "Con chó chơi với quả bóng.",
])
def test_prop_contact_is_rewritten_as_visible_action(sentence) -> None:
    model = Model(writes=[{2: {"story_1": sentence, "story_2": "", "story_3": ""}}])

    story, _learning = run(model)

    assert sentence not in narrations(story)[1]
    assert len(model.writers()) > 1
    assert video_director._PROBLEMS["PICTURE_ACTION"] in model.calls[2][1]


def test_supported_walking_does_not_trigger_pose_check() -> None:
    plan = video_director._Plan(
        {"confirmed_subject": "con chó", "visible_features": [],
         "learning": {"scene_count": 1, "max_words": 25, "fact_source": "OBSERVATION"}},
        [{"text": "Con chó có bốn chân.", "key_terms": []}],
    )
    scene = {"story_1": "Con chó đi trong vườn.", "background_en": "A calm garden with green grass."}
    assert "PICTURE_ACTION" not in video_director._code_problems(plan, 1, scene)


@pytest.mark.parametrize("sentence", [
    "Con ong bay về phía bức tranh.",
    "Nó đậu xuống khung tranh cũ.",
    "Con ong ngủ ngon trong tranh.",
    "Nó nằm yên trên mặt giấy phẳng.",
    "Nó chờ bạn nhỏ đến xem.",
    "Nó vẫy chào mọi người.",
])
def test_a_story_sentence_about_the_picture_or_its_viewer_is_not_told(sentence) -> None:
    written = {2: {"story_1": sentence, "story_2": "Con ong vui bay qua hoa.", "story_3": ""}}

    story, _learning = run(Model(writes=[written]))

    assert sentence not in narrations(story)[1]
    assert "Con ong vui bay qua hoa." in narrations(story)[1]


def test_a_scene_that_only_talks_about_the_picture_is_written_again_and_told_why() -> None:
    only = {2: {"story_1": "Con ong bay về phía bức tranh.", "story_2": "", "story_3": ""}}
    model = Model(writes=[only])

    story, _learning = run(model)

    assert list(model.writers()[1]["properties"]["scenes"]["properties"]) == ["scene_2"]
    again = [p for _s, p, schema in model.calls if "scenes" in schema["properties"]][1]
    assert video_director._PROBLEMS["META"] in again
    assert "Con ong vui bay qua hoa." in narrations(story)[1]


def test_when_it_keeps_talking_about_the_picture_the_scene_tells_its_facts() -> None:
    only = {2: {"story_1": "Con ong bay về phía bức tranh.", "story_2": "", "story_3": ""}}

    story, _learning = run(Model(writes=[only] * 3))

    assert "bức tranh" not in narrations(story)[1]
    assert "Con ong bay bằng đôi cánh." in narrations(story)[1]


@pytest.mark.parametrize("words", [
    "Do not mention the drawing, paper, frame or audience",
    "small, separate, countable objects",
    "omit it from the background description",
])
def test_the_writer_is_told_the_rules_the_readers_hold_it_to(words) -> None:
    model = Model()

    run(model)

    assert words in model.calls[0][1]


def test_the_writer_is_told_that_props_are_not_things_of_the_background() -> None:
    model = Model()

    run(model)

    assert "Do not repeat a background feature in props" in model.calls[0][1]


@pytest.mark.parametrize("field", ["lesson_direction", "lesson_subject_learning_notes", "primary_activity"])
def test_lesson_questions_are_context_for_statement_narration(field: str) -> None:
    request = data()
    request[field] = {"title": "What can you see?"} if field == "primary_activity" else "What can you see?"
    model = Model()

    story, _learning = learning_story.generate_learning_story(request, model)

    assert "What can you see?" in model.calls[0][1]
    assert "write only statements, never questions" in model.calls[0][1]
    assert all("?" not in line and line.endswith((".", "!")) for line in narrations(story))


@pytest.mark.parametrize("source", ["fact", "subject"])
def test_question_in_verbatim_input_is_rejected_before_writing(source: str) -> None:
    request = data()
    facts = [dict(fact) for fact in FACTS]
    if source == "fact":
        facts[0]["text"] = "A question?"
    else:
        request["confirmed_subject"] = "question?"
    model = Model()

    with pytest.raises(learning_story.LearningStoryError, match="LEARNING_NARRATION_NOT_A_STATEMENT"):
        video_director.generate(request, facts, model)
    assert not model.calls


def test_each_observation_passes_the_actual_script_statement_check() -> None:
    from sketch2life.application.services.story_knowledge import observation_facts

    facts = observation_facts("con ong", [f"part {n}" for n in range(8)], count=9)
    facts += observation_facts("con ong", [], count=5)
    for fact in facts:
        scene = {"title": "Canh", "narration": f"{fact['text']} Con ong vui bay.",
                 "key_term": "ong", "action_en": "fly", "setting_en": "garden"}
        assert learning_story.check_script(
            {"title": "Ong", "scenes": [scene] * 3}, [[fact]] * 3,
            subject="con ong", max_words=30,
        ) is None


def test_story_repetition_is_removed_across_scenes_and_against_later_facts() -> None:
    repeated = "Con ong bay vui trên cao."
    shorter = "Con ong bay trên cao."
    restates_later_fact = "Con ong đứng trên chân."
    changes = {
        1: {"story_1": repeated, "story_2": restates_later_fact},
        2: {"story_1": repeated, "story_2": ""},
        3: {"story_1": shorter, "story_2": ""},
    }
    story, _ = run(Model(writes=[changes]))
    spoken = narrations(story)
    assert sum(line.count(repeated) for line in spoken) == 1
    assert all(shorter not in line and restates_later_fact not in line for line in spoken)
    assert sum(line.count(FACTS[3]["text"]) for line in spoken) == 1


def test_a_written_count_does_not_repeat_the_name_fact() -> None:
    fact: dict[str, Any] = {"text": "Chó là con vật bốn chân.", "key_terms": ["bốn chân"]}
    plan = video_director._Plan(
        {"confirmed_subject": "Chó", "learning": {"scene_count": 5, "max_words": 25}},
        [fact, FACTS[-1]],
    )
    story = ["Chó có bốn chân.", "Chó bước nhẹ nhàng trong sân."]
    seen = [set(learning_story._fact_signature(fact["text"]).split())]
    spoken = video_director._narration(plan, 1, story, seen)

    assert spoken == "Chó là con vật bốn chân. Chó bước nhẹ nhàng trong sân."


def test_a_factless_scene_keeps_one_sentence_if_all_of_its_story_repeats() -> None:
    repeat = "Con ong vui bay trên cao."
    changes = {
        1: {"story_1": repeat},
        5: {"story_1": repeat, "story_2": "Con ong bay trên cao.", "story_3": ""},
    }
    story, _ = run(Model(writes=[changes]))
    assert narrations(story)[-1] in (repeat, "Con ong bay trên cao.")


@pytest.mark.parametrize("sentence", [
    "Con ong đi về phía cổng.",
    "Con ong đi qua hàng rào.",
    "Con ong bước xuyên qua hàng rào.",
])
def test_missing_gate_and_fence_crossing_are_rewritten_then_dropped(sentence) -> None:
    broken = {2: {"story_1": sentence + " Con ong bay qua hoa.", "story_2": "", "story_3": ""}}
    model = Model(writes=[broken] * 3)
    story, _ = run(model)
    assert len(model.writers()) == 3
    assert video_director._PROBLEMS["PICTURE_ACTION"] in model.calls[2][1]
    assert sentence not in narrations(story)[1]
    assert "Con ong bay qua hoa." in narrations(story)[1]


@pytest.mark.parametrize("sentence", [
    "Nó bước vào trong nhà.", "Nó đi vào căn phòng.", "Nó chạy vào cửa hàng."
])
def test_entering_a_building_is_rejected_but_entering_the_yard_is_renderable(sentence) -> None:
    assert video_director._picture_action(sentence, {})
    assert not video_director._picture_action("Nó bước vào sân.", {})
    assert not video_director._picture_action("Nó đi đến cửa nhà.", {})


def test_lesson_part_count_is_told_once_across_facts_and_story() -> None:
    drafts = [
        {**fact, "text": line, "key_terms": ["chân"]}
        for fact, line in zip(FACTS, ["Chó là con vật bốn chân.", "Chó có bốn chân đứng."])
    ]
    use = {**FACTS[-1], "text": "Chó giúp trông nhà.", "key_terms": ["nhà"]}
    plan = data(facts=[*drafts, use], fact_count=3, fact_source="LESSON")
    plan.update(confirmed_subject="chó", visible_features=["chân"])
    changes = {n: {"story_1": "Chó đi qua vườn."} for n in range(1, 6)}
    changes[2]["story_1"] = "Chó con đứng thẳng bốn chân. Chó đi qua vườn."
    model = Model(writes=[changes])

    story, learned = learning_story.generate_learning_story(plan, model)

    assert len(learned["facts"]) == 2
    assert sum(line.count("bốn chân") for line in narrations(story)) == 1


def _assert_woven_facts(story, learning):
    by_id = {fact["id"]: fact for fact in learning["facts"]}
    for line, scene in zip(narrations(story), learning["scenes"], strict=True):
        if scene["fact_id"] is None:
            continue
        fact = by_id[scene["fact_id"]]
        assert all(term.lower() in line.lower() for term in fact["key_terms"])
        assert fact["text"].lower().rstrip(".") not in [
            sentence.lower().strip().rstrip(".") for sentence in line.split(". ")
        ]


@pytest.mark.parametrize(("idea", "rewrite", "name"), [
    ("Chú ong tên là He\u0301o đi dạo vui.", "Bạn ấy tên héo.", "Héo"),
    ("Chú ong tên là Héo đi dạo vui.", "Bạn ấy tên Hải Đăng.", "Hải Đăng"),
])
def test_fallback_keeps_the_validated_adult_name(idea, rewrite, name, caplog):
    request = data(plot=True)
    request.update(adult_confirmed_idea=idea, rewrite_instruction=rewrite, drawing_sha256="0" * 64)
    story, _ = learning_story.generate_learning_story(request, lambda *_: "{broken")

    assert story["title"] == f"Chuyến đi của {name}"
    assert all(name in line for line in narrations(story))
    assert name not in caplog.text


@pytest.mark.parametrize("idea", [
    "Bạn ấy tên héo.", "Bạn ấy tên là A.", "Bạn ấy tên Ong.",
    "Bạn ấy tên Héo An Nhiên.", "Bạn ấy tên Héo Ananananananana.",
    "Bạn ấy tên Héo-Đào.", "Bạn ấy tên Héo Đào2.", "Bạn ấy tên Héo Бим.",
    "Bạn ấy tên Súng.", "Bạn ấy tên Là!", "Héo đi dạo vui.", "",
])
def test_fallback_uses_the_drawing_default_without_a_valid_adult_name(idea):
    request = data(plot=True)
    request.update(adult_confirmed_idea=idea, lesson_direction="Bạn ấy tên Béo.", drawing_sha256="0" * 64)

    story, _ = learning_story.generate_learning_story(request, lambda *_: "{broken")

    assert story["title"] == f"Chuyến đi của {video_director.NAMES[0]}"
    assert all(video_director.NAMES[0] in line for line in narrations(story))


DOG_FACTS = [
    {"kind": "WHAT_IT_IS", "part": None, "text": "Chó là con vật bốn chân.", "key_terms": ["con vật"]},
    {"kind": "PART", "part": "chân", "text": "Chó có bốn chân đứng.", "key_terms": ["chân"]},
    {"kind": "USE", "part": None, "text": "Chó giúp trông nhà.", "key_terms": ["trông nhà"]},
]


def dog_lesson():
    request = data(plot=True, fact_source="LESSON", facts=[])
    request.update(confirmed_subject="chó", visible_features=["chân", "tai", "mũi", "đuôi"],
                   lesson_direction="Kể về chú chó trong sân.",
                   lesson_subject_learning_notes=" ".join(fact["text"] for fact in DOG_FACTS))
    return request


def test_unparseable_lesson_drafts_and_story_keep_explicit_facts():
    request = dog_lesson()
    request["lesson_subject_learning_notes"] = "Chó là vật nuôi. " + request["lesson_subject_learning_notes"]

    story, block = learning_story.generate_learning_story(request, lambda *_: "{broken")

    assert [fact["kind"] for fact in block["facts"]] == ["PART", "WHAT_IT_IS", "USE"]
    _assert_woven_facts(story, block)


def test_malformed_plot_keeps_observation_metadata_and_weaves_the_parts_into_the_action():
    observations = [
        {**fact, "text": f"Bức vẽ cho thấy {fact['part']}.", "key_terms": [fact["part"]]}
        for fact in FACTS[1:3]
    ]
    story, block = run(lambda *_: "{broken", plot=True, facts=observations, fact_source="OBSERVATION")

    assert block["facts"] == observations
    _assert_woven_facts(story, block)
    assert all("Bức vẽ" not in line for line in narrations(story))


def test_lesson_fact_drafts_prioritize_notes_and_keep_one_fact_per_part() -> None:
    request = data(plot=True, fact_source="LESSON", facts=[])
    request["lesson_direction"] = "Quan sát cách con ong bay trở về."
    request["lesson_subject_learning_notes"] = "Ong bay bằng cánh và nhận biết mùi bằng râu."
    model = Model()
    prompts = []

    def generate(system, prompt, schema, length):
        prompts.append(prompt)
        if "facts" in schema["properties"]:
            parts = [dict(fact) for fact in FACTS[1:3]]
            duplicate = {**parts[0], "text": "Con ong dùng cánh để bay."}
            return json.dumps({"facts": [parts[0], duplicate, parts[1]]})
        if "doubtful" in schema["properties"]:
            return '{"doubtful":[]}'
        return model(system, prompt, schema, length)

    assert learning_story.request_valid(request["learning"])
    story, block = learning_story.generate_learning_story(request, generate)

    assert [fact["part"] for fact in block["facts"]] == ["cánh", "râu"]
    assert "dùng cánh để bay" not in " ".join(narrations(story))
    assert request["lesson_subject_learning_notes"] in prompts[0]
    assert request["lesson_subject_learning_notes"] in prompts[2]
    assert request["lesson_direction"] in prompts[4]


def test_long_fish_notes_keep_three_short_lesson_facts_with_a_visible_part():
    request = fish_lesson()
    request["lesson_subject_learning_notes"] = (
        "Cá là động vật sống dưới nước. "
        "Cá có hai vây để giữ thăng bằng khi bơi trong dòng nước. "
        "Cá thở bằng mang và lấy khí từ nước khi nước chảy qua mang. "
        "Cá chỉ có vây lưng dài khi được nhìn ở một góc cụ thể. "
        "Cá có hai đuôi, trừ trường hợp hình vẽ minh họa chỉ cho thấy một đuôi."
    )

    story, block = learning_story.generate_learning_story(request, lambda *_: "{broken")

    assert block["fact_source"] == "LESSON"
    assert [(fact["part"], fact["text"]) for fact in block["facts"]] == [
        ("vây", "Cá có hai vây."),
        (None, "Cá là động vật sống dưới nước."),
        (None, "Cá thở bằng mang."),
    ]
    assert all(len(fact["text"].split()) <= 10 for fact in block["facts"])
    _assert_woven_facts(story, block)
    assert "Cá có hai đuôi." not in [fact["text"] for fact in video_director._lesson_statements(request)]
    assert block["scenes"][-1]["stage"]["place"] == "water"
    assert "sandy bottom" in block["scenes"][-1]["direction"]["background_en"]


def test_compound_drawing_observations_become_separate_natural_part_facts():
    request = fish_lesson("chó", (
        "thân hình dài, màu nâu", "bốn chân đứng thẳng", "đầu có hai tai cụp và mũi đen",
    ))

    story, block = learning_story.generate_learning_story(request, lambda *_: "{broken")

    assert block["fact_source"] == "OBSERVATION"
    assert [(fact["part"], fact["text"]) for fact in block["facts"]] == [
        ("chân", "Chó có bốn chân đứng thẳng."),
        ("tai", "Chó có hai tai cụp."),
        ("mũi", "Chó có mũi đen."),
    ]
    _assert_woven_facts(story, block)


def test_gate_is_allowed_only_when_painted_and_background_fence_is_safe() -> None:
    scene_with_gate = scene(2, background_en="A sunny yard with a wooden gate and fence.")
    scene_without_gate = scene(2, background_en="A sunny yard with a wooden fence.")
    assert not video_director._picture_action("Con ong đi về phía cổng.", scene_with_gate)
    assert video_director._picture_action("Con ong đi về phía cổng.", scene_without_gate)
    assert not video_director._picture_action("Con ong đi trong sân bên hàng rào.", scene_without_gate)
    gate_prop = scene(2, props=[prop("wooden gate")])
    assert not video_director._picture_action("Con ong đi về phía cổng.", gate_prop)
    no_gate = scene(2, background_en="A sunny yard with a wooden fence but no gate.")
    assert video_director._picture_action("Con ong đi về phía cổng.", no_gate)


def test_fact_selection_prefers_a_distinct_part_and_retains_minimum() -> None:
    facts: list[dict[str, Any]] = [
        {"kind": "WHAT_IT_IS", "part": None, "text": "Chó là con vật bốn chân.", "key_terms": ["bốn chân"]},
        {"kind": "PART", "part": "chân", "text": "Chó có bốn chân đứng.", "key_terms": ["chân"]},
        {"kind": "PART", "part": "tai", "text": "Chó có hai tai cụp.", "key_terms": ["tai"]},
        {"kind": "USE", "part": None, "text": "Chó giúp trông nhà.", "key_terms": ["nhà"]},
    ]
    chosen = learning_story._choose_facts(facts, 3, [], fewest=3)
    assert chosen and chosen[1]["part"] == "tai"
    chosen = learning_story._choose_facts(facts[:2] + facts[3:], 3, [], fewest=3)
    assert chosen and len(chosen) == 3


def fish_lesson(subject="con cá", features=("vây", "đuôi")):
    request = data(plot=True, fact_source="LESSON", facts=[])
    request.update(
        confirmed_subject=subject, visible_features=list(features), topic="Tìm hiểu con cá",
        lesson_direction="Kể về cá dưới nước.",
        lesson_subject_learning_notes=(
            "Cá là động vật sống dưới nước. Cá có hai vây. Cá giúp giữ cân bằng môi trường."
        ),
        primary_activity={"title": "Vẽ con cá"},
    )
    return request


def test_mismatched_lesson_only_sends_and_tells_drawing_evidence():
    prompts = []

    def generate(system, prompt, schema, length):
        prompts.append(prompt)
        assert set(schema["properties"]) != {"facts"}
        return "{broken"

    request = fish_lesson("chó", ("bốn chân", "đuôi cong", "tai dài"))
    idea = "Chú chó tên là Héo đi dạo vui."
    request["adult_confirmed_idea"] = idea
    story, learning = learning_story.generate_learning_story(request, generate)

    assert prompts and all(not video_director._says(prompt, "cá") and "lesson_" not in prompt for prompt in prompts)
    assert any(idea in prompt for prompt in prompts)
    assert story["title"] == "Chuyến đi của Héo"
    assert learning["fact_source"] == "OBSERVATION"
    assert [fact["text"] for fact in learning["facts"]] == [
        "Chó có bốn chân.", "Chó có đuôi cong.", "Chó có tai dài.",
    ]
    _assert_woven_facts(story, learning)
    assert "cá" not in " ".join(narrations(story)).casefold()


def test_fish_lesson_keeps_all_selected_facts_in_renderable_water_scenes():
    request = fish_lesson()
    prompts = []

    def generate(system, prompt, schema, length):
        prompts.append(prompt)
        return "{broken"

    story, learning = learning_story.generate_learning_story(request, generate)

    assert any(request["lesson_subject_learning_notes"] in prompt for prompt in prompts)
    assert all(scene["stage"]["place"] in ("water", "pond") for scene in learning["scenes"])
    assert "bơi" in narrations(story)[0] and "nghỉ" in narrations(story)[-1]
    assert learning["fact_source"] == "LESSON"
    assert {fact["kind"] for fact in learning["facts"]} == {"WHAT_IT_IS", "PART", "USE"}
    _assert_woven_facts(story, learning)


def test_fallback_is_deterministic_but_follows_a_new_adult_goal():
    request = fish_lesson("chó", ("đuôi cong",))
    request.update(drawing_sha256="0" * 64, adult_confirmed_idea="Chó tên là Héo đi chơi dưới mưa.")
    offline = lambda *_: "{broken"

    rain = learning_story.generate_learning_story(request, offline)
    pond = learning_story.generate_learning_story({**request, "rewrite_instruction": "Đổi sang thăm ao."}, offline)

    assert rain == learning_story.generate_learning_story(request, offline)
    assert "mưa" in narrations(rain[0])[0] and "vũng" in narrations(rain[0])[1]
    assert "ao" in narrations(pond[0])[-1] and pond[1]["scenes"][-1]["stage"]["place"] == "pond"
    assert rain[0]["title"] == pond[0]["title"] == "Chuyến đi của Héo"


def test_a_two_fact_request_does_not_return_an_extra_lesson_fact():
    request = fish_lesson()
    request["learning"]["fact_count"] = 2
    _, learning = learning_story.generate_learning_story(request, lambda *_: "{broken")
    assert len(learning["facts"]) == 2


# The lesson notes from story-check-7, before age-appropriate shortening.
_REAL_FISH_NOTES = """Con cá là động vật sống dưới nước và thở bằng mang.
Thân cá thường có hình bầu dục giúp di chuyển dễ dàng trong nước.
Đuôi cá đóng vai trò chính trong việc đẩy cá tiến về phía trước.
Mắt cá nằm ở hai bên đầu để quan sát môi trường xung quanh.
Vây lưng và vây bụng giúp cá giữ thăng bằng khi bơi.
Da cá thường có vảy để bảo vệ cơ thể khỏi ma sát và vi khuẩn.
Con cá ăn các loại thức ăn phù hợp với môi trường sống của chúng.
Trẻ có thể nhận biết con cá qua các đặc điểm hình dạng cơ bản."""


def _fish_run_request(*, features=("oval body", "triangular tail", "black eye", "orange fins")):
    request = fish_lesson(features=features)
    request["lesson_subject_learning_notes"] = _REAL_FISH_NOTES
    request["learning"]["fact_count"] = 3
    return request


@pytest.mark.parametrize("model_text", [
    "Cá là động vật sống dưới nước.",
    "Chú cá là loài động vật sống ở dưới nước.",
    "Loài cá này là động vật sống dưới nước.",
])
def test_stored_fish_model_fact_and_lesson_definition_are_spoken_once(model_text):
    request = _fish_run_request()
    # story-check-7 kept f1 from the model and lesson-1 from deterministic extraction.
    fact = {"kind": "WHAT_IT_IS", "part": None, "text": model_text, "key_terms": ["cá", "nước"]}

    def replay_model(_system, _prompt, schema, _length):
        if "facts" in schema["properties"]:
            return json.dumps({"facts": [fact]})
        if "doubtful" in schema["properties"]:
            return '{"doubtful": []}'
        return "{broken"

    story, learning = learning_story.generate_learning_story(request, replay_model)

    definitions = [fact["text"] for fact in learning["facts"] if fact["kind"] == "WHAT_IT_IS"]
    assert definitions == [model_text]
    assert sum(line.count("động vật sống") for line in narrations(story)) == 1


def test_real_fish_notes_yield_two_short_visible_part_facts_without_model_help():
    request = _fish_run_request()

    story, learning = learning_story.generate_learning_story(request, lambda *_: "{broken")

    parts = {fact["part"]: fact["text"] for fact in learning["facts"] if fact["kind"] == "PART"}
    assert parts == {
        "thân": "Thân cá thường có hình bầu dục.",
        "đuôi": "Đuôi cá giúp cá tiến về phía trước.",
    }
    assert all(len(line.split()) <= 10 for line in parts.values())
    _assert_woven_facts(story, learning)
    assert {scene["part"] for scene in learning["scenes"] if scene["part"]} == set(parts)

    # Lesson descriptions alone do not make a part visible.
    request["visible_features"] = ["mắt đen", "bright orange fins", "scales"]
    _, learning = learning_story.generate_learning_story(request, lambda *_: "{broken")
    parts = [fact["part"] for fact in learning["facts"] if fact["kind"] == "PART"]
    assert parts == ["mắt", "vây"]
    request["visible_features"] = ["scales"]
    _, learning = learning_story.generate_learning_story(request, lambda *_: "{broken")
    assert [fact["part"] for fact in learning["facts"] if fact["kind"] == "PART"] == ["vảy"]


def test_specific_adult_idea_reaches_a_free_story_plan_without_a_fixed_plot():
    request = data(plot=True, fact_source="OBSERVATION", facts=[
        {"id": "tail", "kind": "PART", "part": "đuôi", "text": "Mèo có đuôi.", "key_terms": ["đuôi"]},
    ])
    idea = "Chú mèo tên là Cam đuổi theo bướm trong vườn nắng."
    request.update(confirmed_subject="mèo", visible_features=["đuôi", "mắt"],
                   adult_confirmed_idea=idea, drawing_sha256="0" * 64)
    prompts = []

    def capture(system, prompt, schema, length):
        prompts.append(prompt)
        return "{broken"

    story, _ = learning_story.generate_learning_story(request, capture)
    assert story["title"] == "Chuyến đi của Cam"
    assert len(narrations(story)) == 5
    assert idea in prompts[0]
    assert "đuổi" in prompts[0] and "bướm" in prompts[0]
    assert "quên mất lối về" not in prompts[0]
    assert "mở đầu" in prompts[0] and "kết thúc" in prompts[0]


@pytest.mark.parametrize(("subject", "idea", "terms"), [
    ("chó", "Chú chó tên là Héo đi chơi dưới mưa.", ("chơi", "mưa")),
    ("mèo", "Chú mèo tên là Héo chơi với quả bóng đỏ ngoài sân.", ("chơi", "quả bóng đỏ")),
])
def test_specific_idea_survives_unusable_model_drafts(subject, idea, terms):
    request = data(plot=True, fact_source="OBSERVATION", facts=[])
    request.update(confirmed_subject=subject, visible_features=["đuôi"],
                   adult_confirmed_idea=idea, drawing_sha256="0" * 64)

    story, learning = learning_story.generate_learning_story(request, lambda *_: "{broken")

    text = " ".join(narrations(story)).lower()
    assert story["title"] == "Chuyến đi của Héo"
    assert len(learning["scenes"]) == 5
    assert all(term in text for term in terms)


def test_animal_motion_rejects_odd_bobbing_wording():
    assert not video_director._usable_sentence("Mèo Cam nhấp nhô.", person=False)


@pytest.mark.parametrize("field", ["adult_confirmed_idea", "rewrite_instruction"])
def test_mismatch_drawn_subject_idea_drives_opening_and_fallback(field):
    request = fish_lesson("mèo", ("đuôi cong", "tai nhọn"))
    idea = "Chú mèo tên là Héo chơi với quả bóng đỏ ngoài sân."
    request[field] = idea
    request["drawing_sha256"] = "00000001" + "0" * 56
    prompts = []

    def reject(_system, prompt, _schema, _length):
        prompts.append(prompt)
        return "{broken"

    story, learning = learning_story.generate_learning_story(request, reject)
    lines = narrations(story)
    assert any(idea in prompt and "connect the five beats" in prompt for prompt in prompts)
    assert story["title"] == "Chuyến đi của Héo"
    assert "chơi" in lines[0] and "quả bóng đỏ" in lines[0]
    assert "bóng" in lines[-1] and "chơi" in lines[-1]
    assert all(any("ball" in p["name_en"] for p in row["direction"]["props"]) for row in learning["scenes"])
    assert not any(term in " ".join(lines) for term in ("thiếu món", "tìm thấy món", "quên mất lối"))
    assert len(set(lines)) == 5


def test_mismatch_lesson_only_idea_is_not_sent_or_used():
    request = fish_lesson("mèo", ("đuôi cong", "tai nhọn"))
    request["adult_confirmed_idea"] = "Chú cá tên là Héo chơi với quả bóng đỏ ngoài sân."
    prompts = []
    def reject(_system, prompt, _schema, _length):
        prompts.append(prompt)
        return "{broken"
    story, _ = learning_story.generate_learning_story(request, reject)
    assert all(request["adult_confirmed_idea"] not in prompt for prompt in prompts)
    assert "Héo" not in story["title"]


def test_idea_writer_error_retries_and_logs_only_rule_codes(caplog):
    request = fish_lesson("mèo", ("đuôi", "tai"))
    request["adult_confirmed_idea"] = "Chú mèo tên là Héo chơi với quả bóng đỏ ngoài sân."
    calls = []
    def model(system, prompt, schema, length):
        if "scenes" in schema["properties"]:
            calls.append(prompt)
        return "{broken"
    story, _ = learning_story.generate_learning_story(request, model)
    assert len(calls) == 2
    assert all(fix[0]["rule"] == "MISSING" for fix in json.loads(calls[1].rsplit("\n", 1)[-1])["fixes"].values())
    assert "story_plot_repair" in caplog.text
    assert "Héo" not in caplog.text and "bóng" not in caplog.text
    assert "quả bóng đỏ" in narrations(story)[0]


def test_generic_object_action_fallback_places_prop():
    request = fish_lesson("mèo", ("đuôi", "tai"))
    request["adult_confirmed_idea"] = "Chú mèo tên là Héo ngắm bông hoa vàng trong vườn."
    story, learning = learning_story.generate_learning_story(request, lambda *_: "{broken")
    lines = narrations(story)
    assert all("hoa" in line for line in lines)
    assert "ngắm" in lines[0] and "ngắm" in lines[-1]
    assert len(set(lines)) == 5
    props = [row["direction"]["props"] for row in learning["scenes"]]
    assert all(any("flower" in p["name_en"] for p in row) for row in props)
    assert len({row[0]["side"] for row in props}) > 1


@pytest.mark.parametrize(("idea", "expected"), [
    ("Ch\u00fa m\u00e8o t\u00ean l\u00e0 H\u00e9o ng\u1eafm b\u00f4ng hoa v\u00e0ng trong v\u01b0\u1eddn.", "yellow flower"),
    ("Ch\u00fa m\u00e8o t\u00ean l\u00e0 H\u00e9o ng\u1eafm b\u00f4ng hoa trong v\u01b0\u1eddn.", "flower"),
])
def test_fallback_flower_prop_keeps_only_a_colour_said_in_narration(idea, expected):
    request = fish_lesson("m\u00e8o", ("\u0111u\u00f4i", "tai"))
    request["adult_confirmed_idea"] = idea
    _, learning = learning_story.generate_learning_story(request, lambda *_: "{broken")
    props = [prop["name_en"] for row in learning["scenes"] for prop in row["direction"]["props"]
             if "flower" in prop["name_en"]]
    assert props and all(prop == expected for prop in props)


@pytest.mark.parametrize(("subject", "idea", "name"), [
    ("ô tô", "Chiếc xe tên là Bo chở quà đến nhà bà trong đêm mưa.", "Bo"),
    ("người", "Bạn nhỏ tên là Na trồng một cây hoa và tưới nước mỗi ngày.", "Na"),
])
def test_mismatch_keeps_implicit_drawn_subject_idea_and_name(subject, idea, name):
    request = fish_lesson(subject, ("mắt",))
    request["adult_confirmed_idea"] = idea
    prompts = []
    def reject(_system, prompt, _schema, _length):
        prompts.append(prompt)
        return "{broken"
    story, _ = learning_story.generate_learning_story(request, reject)
    assert any(idea in prompt for prompt in prompts)
    assert name in story["title"]
    assert name in " ".join(narrations(story))
    assert ("chở quà" if name == "Bo" else "trồng") in " ".join(narrations(story)).lower()


def test_person_fallback_uses_a_personal_form_of_address():
    request = fish_lesson("người", ("mắt",))
    request["adult_confirmed_idea"] = "Bạn nhỏ tên là Kem đi dạo vui."
    story, _ = learning_story.generate_learning_story(request, lambda *_: "{broken")
    text = " ".join(narrations(story)).lower()
    assert "người kem" not in text
    assert "bạn kem" in text or "bé kem" in text


@pytest.mark.parametrize("idea", ["", "Chiếc xe tên là Bo chở quà đến nhà bà trong đêm mưa."])
def test_vehicle_fallback_has_no_invented_name_or_feelings(idea):
    request = fish_lesson("ô tô", ("bánh xe",))
    request["adult_confirmed_idea"] = idea
    prompts = []
    def reject(_system, prompt, _schema, _length):
        prompts.append(prompt)
        return "{broken"
    story, _ = learning_story.generate_learning_story(request, reject)
    text = " ".join(narrations(story)).lower()
    assert not any(word in text for word in ("muốn", "vui", "nhẹ nhõm", "mừng", "đi chơi", "bước"))
    assert ("bo" in text) == bool(idea)
    assert not any(name.lower() in text for name in video_director.NAMES if name != "Bo")


@pytest.mark.parametrize(("subject", "verbs"), [
    ("chim", ("bay", "đậu")),
    ("cá", ("bơi", "lướt")),
    ("người", ("đi sang", "vẫy tay")),
    ("ô tô", ("lăn bánh", "dừng")),
    ("cây hoa", ("thân cây", "đứng vững")),
    ("chiếc cốc", ("ở yên", "bóng")),
])
def test_subject_specific_fallback_stories_show_the_drawings_own_actions(subject, verbs):
    request = fish_lesson(subject, ("mắt",))
    story, learning = learning_story.generate_learning_story(request, lambda *_: "{broken")
    text = " ".join(narrations(story)).lower()
    assert all(verb in text for verb in verbs)
    assert "quên mất lối" not in text
    if subject == "chim":
        assert any(row["stage"]["move"] == "land_on" and "branch" in row["stage"]["things"]
                   for row in learning["scenes"])
        assert any(prop["name_en"] == "perch_branch"
                   for row in learning["scenes"] for prop in row["direction"]["props"])
    if subject == "người":
        assert any(row["stage"]["move"] == "wave" for row in learning["scenes"])


def test_bird_fallback_keeps_adult_ball_name_place_weather_and_time():
    request = fish_lesson("chim", ("mỏ",))
    request["adult_confirmed_idea"] = (
        "Chim tên là Na chơi với quả bóng đỏ trong vườn vào buổi tối dưới mưa."
    )
    story, learning = learning_story.generate_learning_story(request, lambda *_: "{broken")
    assert "Na" in story["title"]
    assert "đỏ" in narrations(story)[0]
    assert "chơi bên quả bóng" in " ".join(narrations(story))
    assert all(row["stage"]["place"] == "garden" and row["stage"]["light"] == "night"
               for row in learning["scenes"])
    assert learning["scenes"][1]["setting_en"].startswith("Rain ")
    assert any("red ball" in [prop["name_en"] for prop in row["direction"]["props"]]
               for row in learning["scenes"])


@pytest.mark.parametrize(("subject", "features", "action"), [
    ("mèo", ("tai nhọn", "đuôi cong"), "ngắm bông hoa"),
    ("chim", ("mỏ vàng", "hai cánh"), "bay đi tìm cành cây để đậu"),
    ("cá", ("hai vây", "đuôi dài"), "bơi tới hòn đá"),
    ("bướm", ("hai cánh", "râu dài"), "bay tới bông hoa"),
    ("bé gái", ("mắt đen", "hai chân"), "đi tới bông hoa"),
    ("ô tô", ("bánh xe",), "chở quà tới nhà bà"),
    ("cây hoa", ("lá xanh", "cành dài"), "ở yên bên hàng rào"),
    ("chiếc cốc", (), "ở yên bên cái bàn"),
])
@pytest.mark.parametrize("adult_context", [False, True], ids=["drawing-only", "adult-context"])
def test_rejected_drafts_leave_a_complete_story_for_every_subject(subject, features, action, adult_context):
    request = fish_lesson(subject, features)
    if adult_context:
        request["adult_confirmed_idea"] = f"{subject.capitalize()} tên là Bi {action} trong vườn buổi sáng dưới mưa."

    story, learning = learning_story.generate_learning_story(request, lambda *_: "{broken")

    lines = narrations(story)
    assert len(lines) == len(learning["scenes"]) == 5
    assert all(video_director._usable_sentence(line, person=subject == "bé gái") for line in lines)
    assert all(len(line.split()) >= learning_story.MIN_NARRATION_WORDS for line in lines)
    assert len(set(lines)) == 5
    if subject == "cây hoa":  # a plant is observed, not named
        assert story["title"] == "Cây hoa trong vườn"
        assert "Bi" not in " ".join(lines).split()
    elif adult_context:
        assert story["title"] == "Chuyến đi của Bi"


_BIRD_IDEA = "Chú chim tên là Bi bay đi tìm cành cây để đậu trong vườn buổi sáng."
_BIRD_LINES = (
    "Buổi sáng, chim Bi bay tìm một cành cây để nghỉ.",
    "Gió đẩy cành thấp qua một bên, nên chim Bi đổi hướng.",
    "Vỗ đôi cánh xanh, Bi bay cao thêm một chút.",
    "Chân cam của chim Bi bám chắc vào cành khuất gió.",
    "Chim Bi đậu yên, chiếc mỏ cam hướng về phía nắng.",
)
_PERSON_LINES = (
    "Bé gái Mai muốn ra vườn ngắm bông hoa.",
    "Một chiếc lá rơi che mất lối, nên Mai dừng chân.",
    "Thấy lối bên còn trống, bé gái Mai đi sang đó.",
    "Qua khỏi chiếc lá, Mai tới bên bông hoa.",
    "Bên bông hoa, bé gái Mai vẫy tay chào.",
)
_VEHICLE_LINES = (
    "Xe tải Bo lăn bánh để đưa quà tới nhà bà.",
    "Một cành khô chắn đường, nên xe tải Bo dừng lại.",
    "Theo lối bên còn trống, xe tải Bo lăn bánh chậm.",
    "Qua hết lối nhỏ, xe tải Bo đã tới nhà bà.",
    "Quà đến đúng nơi khi xe tải Bo đỗ bên nhà.",
)


def _plot_rows(lines, moves, place="garden", background="A garden with a low wooden fence."):
    return {
        n: scene(n, story_1=line, story_2="", story_3="", background_en=background,
                 props=[], stage={"place": place, "move": move, "view": "medium", "light": "day", "things": []})
        for n, (line, move) in enumerate(zip(lines, moves, strict=True), 1)
    }


def _bird_request():
    request = fish_lesson("chim", ("cánh xanh", "chân cam", "mỏ cam"))
    request["adult_confirmed_idea"] = _BIRD_IDEA
    return request


@pytest.mark.parametrize(("subject", "idea", "features", "lines", "moves", "place", "background"), [
    ("chim", _BIRD_IDEA, ("cánh xanh", "chân cam", "mỏ cam"), _BIRD_LINES,
     ("cross", "cross", "rise", "land_on", "land_on"), "garden", "A garden with a low wooden fence."),
    ("bé gái", "Bé gái tên là Mai muốn ngắm một bông hoa.", (), _PERSON_LINES,
     ("enter", "stay", "cross", "go_to", "wave"), "garden", "A garden with flowers and a path."),
    ("xe tải", "Xe tải tên là Bo chở quà đến nhà bà.", (), _VEHICLE_LINES,
     ("enter", "stay", "cross", "go_to", "stay"), "road", "A quiet country road with a small house."),
])
def test_complete_model_plot_keeps_its_words_and_shared_setting(subject, idea, features, lines, moves, place, background):
    request = fish_lesson(subject, features)
    request["adult_confirmed_idea"] = idea
    model = Model(writes=[_plot_rows(lines, moves, place, background)])

    story, block = learning_story.generate_learning_story(request, model)

    assert narrations(story) == list(lines)
    assert len(model.writers()) == 1
    assert {row["setting_en"] for row in block["scenes"]} == {background}
    assert [row["stage"]["move"] for row in block["scenes"]] == list(moves)
    _assert_woven_facts(story, block)
    if subject == "chim":
        assert [item["part"] for item in block["facts"]] == ["cánh", "chân", "mỏ"]
        assert block["scenes"][3]["stage"]["things"] == ["branch"]
        assert block["scenes"][3]["direction"]["props"][0]["name_en"] == "tree branch"


def test_model_writes_a_complete_plot_when_there_is_no_adult_idea():
    request = fish_lesson("bướm", ())
    request["drawing_sha256"] = "0" * 64
    lines = (
        "Bướm Mít bay đi tìm một bông hoa để nghỉ.",
        "Gió thổi ngang lối, nên bướm Mít phải chờ.",
        "Thấy ven cỏ bớt gió, Mít bay xuống thấp.",
        "Theo lối ấy, bướm Mít tới được bên bông hoa.",
        "Bên hoa khuất gió, bướm Mít dừng lại nghỉ.",
    )
    model = Model(writes=[_plot_rows(lines, ("cross", "stay", "descend", "go_to", "stay"))])

    story, _ = learning_story.generate_learning_story(request, model)

    assert narrations(story) == list(lines)
    assert len(model.writers()) == 1


def test_bird_draft_keeps_a_leaf_lying_in_the_way_and_repairs_its_background():
    rows = _plot_rows(_BIRD_LINES, ("cross", "cross", "rise", "land_on", "land_on"))
    rows[2].update(story_1="Chiếc lá nằm vướng bên cành thấp, nên chim Bi bay vòng qua.",
                   background_en="A crayon drawing on paper.")
    model = Model(writes=[rows])

    story, learning = learning_story.generate_learning_story(_bird_request(), model)

    assert narrations(story)[1] == rows[2]["story_1"]
    assert len(model.writers()) == 1
    assert "paper" not in learning["scenes"][1]["setting_en"]
    assert any(prop["name_en"] == "fallen leaf" for prop in learning["scenes"][1]["direction"]["props"])


@pytest.mark.parametrize(("bad", "rule"), [
    ("Bé gái Mai ngồi xuống bên lối nhỏ.", "PICTURE_ACTION"),
    ("Mai tìm thấy con cá trên lối nhỏ.", "PICTURE_ENTITY"),
    ("Bé gái Trâm nhìn về phía hoa.", "NAME"),
    ("Bé gái Mai đếm hai mươi chiếc lá.", "AGE"),
    ("Mắt giúp Mai nghe tiếng lá rơi.", "FACT"),
    (_PERSON_LINES[0], "REPEAT"),
])
def test_retry_names_the_exact_sentence_and_preserves_the_rest_of_the_plot(bad, rule):
    request = fish_lesson("bé gái", ())
    request["adult_confirmed_idea"] = "Bé gái tên là Mai muốn ngắm một bông hoa."
    rows = _plot_rows(_PERSON_LINES, ("enter", "stay", "cross", "go_to", "wave"))
    rows[2]["story_2"] = bad
    replacement = "Mai nhìn sang lối nhỏ bên cạnh."
    model = Model(writes=[rows, {2: {"story_1": "Câu này phải được bỏ qua.", "story_2": replacement,
                                    "story_3": ""}}])

    story, _ = learning_story.generate_learning_story(request, model)

    writers = [prompt for _system, prompt, schema in model.calls if "scenes" in schema["properties"]]
    assert len(writers) == 2
    fixes = json.loads(writers[1].rsplit("\n", 1)[-1])["fixes"]
    assert list(fixes) == ["2"]
    assert [(fix["field"], fix["text"], fix["rule"]) for fix in fixes["2"]] == [("story_2", bad, rule)]
    assert narrations(story) == [*list(_PERSON_LINES[:1]), _PERSON_LINES[1] + " " + replacement, *_PERSON_LINES[2:]]


def test_repeated_picture_problem_still_keeps_the_valid_sentence_and_other_scenes():
    rows = _plot_rows(_BIRD_LINES, ("cross", "cross", "rise", "land_on", "land_on"))
    rows[2]["story_2"] = "Chim Bi ngủ."
    model = Model(writes=[rows, {2: rows[2]}])

    story, _ = learning_story.generate_learning_story(_bird_request(), model)

    assert len(model.writers()) == 2
    assert narrations(story) == list(_BIRD_LINES)


def test_repeated_connector_is_repaired_without_a_second_writer_call():
    rows = _plot_rows(_BIRD_LINES, ("cross", "cross", "rise", "land_on", "land_on"))
    rows[1]["story_1"] = rows[1]["story_1"].replace("để nghỉ", "để để nghỉ")
    model = Model(writes=[rows])

    story, _ = learning_story.generate_learning_story(_bird_request(), model)

    assert narrations(story) == list(_BIRD_LINES)
    assert len(model.writers()) == 1


def test_perch_words_correct_a_stay_move_without_rewriting_the_line():
    rows = _plot_rows(_BIRD_LINES, ("cross", "cross", "rise", "land_on", "stay"))
    model = Model(writes=[rows])

    story, block = learning_story.generate_learning_story(_bird_request(), model)

    assert narrations(story)[-1] == _BIRD_LINES[-1]
    assert block["scenes"][-1]["stage"]["move"] == "land_on"
    assert len(model.writers()) == 1


def test_visual_review_doubt_does_not_replace_a_good_draft():
    rows = _plot_rows(_BIRD_LINES, ("cross", "cross", "rise", "land_on", "land_on"))
    model = Model({2: ["mismatch"]}, writes=[rows])

    story, block = learning_story.generate_learning_story(_bird_request(), model)

    assert narrations(story) == list(_BIRD_LINES)
    assert block["review"]["scenes"] == [{"scene_index": 2, "flags": ["PICTURE"]}]
    assert len(model.writers()) == 1


@pytest.mark.parametrize("flag", ["new_claim", "age_unfit"])
def test_reviewed_fact_or_age_violation_gets_a_scene_retry(flag):
    rows = _plot_rows(_BIRD_LINES, ("cross", "cross", "rise", "land_on", "land_on"))
    revised = "Chim Bi nhẹ nhàng đổi hướng khi cành thấp rung."
    model = Model({2: [flag]}, writes=[rows, {2: {**rows[2], "story_1": revised}}])

    story, block = learning_story.generate_learning_story(_bird_request(), model)

    assert narrations(story) == [_BIRD_LINES[0], revised, *_BIRD_LINES[2:]]
    assert len(model.writers()) == 2
    assert block["review"]["scenes"] == []


def test_unsafe_draft_is_rejected_when_the_reviewer_flags_its_action():
    rows = _plot_rows(_BIRD_LINES, ("cross", "cross", "rise", "land_on", "land_on"))
    unsafe = "Chim Bi rủ bé lao ra giữa đường đầy xe."
    rows[2]["story_1"] = unsafe
    model = Model({2: ["unsafe"]}, writes=[rows])

    def generate(system, prompt, schema, length):
        if "reviews" in schema["properties"]:
            assert unsafe in prompt
        return model(system, prompt, schema, length)

    with pytest.raises(learning_story.LearningStoryError, match="LEARNING_UNSAFE"):
        learning_story.generate_learning_story(_bird_request(), generate)

    assert len(model.writers()) == 1


def test_malformed_review_leaves_the_model_story_for_adult_review():
    model = Model(writes=[_plot_rows(_BIRD_LINES, ("cross", "cross", "rise", "land_on", "land_on"))])

    def generate(system, prompt, schema, length):
        if "reviews" in schema["properties"]:
            return "{broken"
        return model(system, prompt, schema, length)

    story, block = learning_story.generate_learning_story(_bird_request(), generate)

    assert narrations(story) == list(_BIRD_LINES)
    assert block["review"]["scenes"] == [{"scene_index": n, "flags": ["PICTURE"]} for n in range(1, 6)]


def test_preview_prints_the_same_plot_prompt_as_the_real_entry_point(capsys):
    request = _bird_request()
    video_director.preview_plot_prompt(request)
    printed = capsys.readouterr().out

    model = Model(writes=[_plot_rows(_BIRD_LINES, ("cross", "cross", "rise", "land_on", "land_on"))])
    learning_story.generate_learning_story(request, model)

    system, prompt, _schema = model.calls[0]
    assert printed == system + "\n" + prompt + "\n"


def test_bird_perch_fallback_tells_the_garden_search_in_complete_sentences():
    request = fish_lesson("chim", ("mỏ cam", "chân cam", "cánh"))
    request["adult_confirmed_idea"] = (
        "Chú chim tên là Bi bay đi tìm cành cây để đậu trong vườn buổi sáng."
    )
    story, _ = learning_story.generate_learning_story(request, lambda *_: "{broken")
    lines = narrations(story)
    assert all(sentence[0].isupper() for line in lines for sentence in line.split(". ") if sentence)
    assert "vườn" in lines[0] and "cành cây" in lines[0]
    assert "gió" in lines[1] and "đậu" in lines[4]
    assert all("Bi" in line for line in lines)
    assert all("khoảng trống" not in line.lower() for line in lines)


class QualityModel(Model):
    def __init__(self, rows, *, suggestions=None, replacements=None, reviews=()):
        super().__init__(*reviews, writes=[rows])
        self.suggestions = {} if suggestions is None else suggestions
        self.replacements = {} if replacements is None else replacements

    def __call__(self, system, prompt, schema, length):
        properties = schema["properties"]
        if "quality" in properties:
            answer = self.suggestions
            if isinstance(answer, dict):
                answer = {"quality": {f"scene_{n}": answer.get(n, "pass") for n in range(1, 6)}}
        elif "replacements" in properties:
            answer = self.replacements
            if isinstance(answer, dict):
                answer = {"replacements": {f"scene_{n}": line for n, line in answer.items()}}
        else:
            return super().__call__(system, prompt, schema, length)
        self.calls.append((system, prompt, schema))
        if isinstance(answer, Exception):
            raise answer
        return json.dumps(answer, ensure_ascii=False)

    def prompts(self, field):
        return [prompt for _, prompt, schema in self.calls if field in schema["properties"]]


def test_quality_pass_keeps_the_car_story_without_a_rewrite():
    request = fish_lesson("xe tải", ())
    request["adult_confirmed_idea"] = "Xe tải tên là Bo chở quà đến nhà bà."
    model = QualityModel(_plot_rows(_VEHICLE_LINES, ("enter", "stay", "cross", "go_to", "stay"), "road"))

    story, _ = learning_story.generate_learning_story(request, model)

    assert narrations(story) == list(_VEHICLE_LINES)
    assert [next(iter(schema["properties"])) for _, _, schema in model.calls] == ["scenes", "reviews", "quality"]
    prompt, = model.prompts("quality")
    for criterion in ("moves the story forward", "cause", "character kind", "easy to understand", "visible part",
                      "a warm ending", "Use the exact name"):
        assert criterion in prompt
    assert [entry["narration"] for entry in json.loads(prompt.rsplit("\n", 1)[-1])["scenes"]] == list(_VEHICLE_LINES)


def test_one_quality_rewrite_repairs_planting_order_and_weaves_the_fact_without_changing_its_record(caplog):
    fact = {"id": "mouth", "kind": "PART", "part": "miệng", "text": "Người có miệng cười.", "key_terms": ["miệng"]}
    request = data(plot=True, fact_source="OBSERVATION", facts=[fact])
    request.update(confirmed_subject="người", visible_features=["miệng cười"],
                   adult_confirmed_idea="Bạn nhỏ tên là Na muốn trồng một cây hoa.")
    draft = (
        "Người Na muốn trồng một cây hoa.",
        "Người Na bước tới chỗ có nắng.",
        "Người Na dừng bên luống đất.",
        "Cây hoa đã nở bên người Na.",
        "Người Na tưới nước cho cây.",
    )
    rows = _plot_rows(draft, ("go_to", "enter", "stay", "stay", "stay"))
    rows[2]["story_2"] = "Bạn Na có miệng cười."
    repaired = {
        2: "Người Na nhìn nắng, chiếc miệng cong.",
        3: "Người Na trồng một cây hoa rồi tưới nước.",
        4: "Sau nhiều ngày, hoa nở trong nắng ấm.",
        5: "Người Na vui vì cây mình trồng đã nở hoa.",
        1: "Câu này không được dùng.",
    }
    model = QualityModel(rows, suggestions={
        3: "Cho Na trồng và tưới cây ở luống đất.", 4: "Để hoa nở sau nhiều ngày được tưới.",
        5: "Cho Na vui vì hoa mình trồng đã nở.",
    }, replacements=repaired)

    story, learning = learning_story.generate_learning_story(request, model)

    assert narrations(story) == [
        "Người bạn Na muốn trồng một cây hoa.", "Người bạn Na nhìn nắng, chiếc miệng cong.",
        "Người bạn Na trồng một cây hoa rồi tưới nước.", repaired[4],
        "Người bạn Na vui vì cây mình trồng đã nở hoa.",
    ]
    assert learning["facts"] == [fact]
    assert story["story"]["ending"] == narrations(story)[4] == story["scenes"][4]["action"]
    rewrite, = model.prompts("replacements")
    context = json.loads(rewrite.rsplit("\n", 1)[-1])
    assert set(context["suggestions"]) == {"2", "3", "4", "5"}
    assert len(context["scenes"]) == 5
    assert context["scenes"][1]["narration"].endswith(rows[2]["story_2"])
    assert "scene=2 codes=BODY_PART,REPLACED" in caplog.text
    assert "scene=1 codes=KEPT,PASS" in caplog.text
    assert "trồng" not in caplog.text and "Na" not in caplog.text
    assert len(model.prompts("quality")) == 1 and len(model.prompts("reviews")) == 2


@pytest.mark.parametrize("review", [TimeoutError("private story"), "malformed", {2: False}, {2: "fail"}])
def test_unusable_quality_review_keeps_the_accepted_story(review, caplog):
    model = QualityModel(_plot_rows(_BIRD_LINES, ("cross", "cross", "rise", "land_on", "land_on")),
                         suggestions=review)

    story, _ = learning_story.generate_learning_story(_bird_request(), model)

    assert narrations(story) == list(_BIRD_LINES)
    assert not model.prompts("replacements")
    assert "scene=5 codes=KEPT,REVIEW_UNAVAILABLE" in caplog.text
    assert "private story" not in caplog.text


@pytest.mark.parametrize(("replacement", "flags"), [
    (TimeoutError("private story"), {}),
    ("malformed", {}),
    ({5: "Chim Bi nghỉ trên cành dưới nắng."}, {}),  # drops the assigned beak fact
    ({5: "Chim Bi lấy mỏ cam liếm cánh."}, {}),
    ({5: "Chim Trâm đậu yên, chiếc mỏ cam hướng về nắng."}, {}),
    ({5: "Chim Bi đậu yên với mỏ cam cạnh hai mươi chiếc lá."}, {}),
    ({5: "Chim Bi đậu yên. Chim Bi có mỏ cam."}, {}),
    ({5: "Chim Bi dùng mỏ cam để giết con sâu."}, {}),
    ({5: "Chim Bi đậu trên cành, chiếc mỏ cam hướng về nắng ấm."}, {5: ["unsafe"]}),
    ({5: "Chim Bi đậu trên cành, chiếc mỏ cam hướng về nắng ấm."}, {5: ["new_claim"]}),
    ({5: "Chim Bi đậu trên cành, chiếc mỏ cam hướng về nắng ấm."}, {5: ["age_unfit"]}),
    ({5: "Chim Bi đậu trên cành, chiếc mỏ cam hướng về nắng ấm."}, {5: ["no answer"]}),
])
def test_failed_or_invalid_replacement_keeps_the_accepted_line(replacement, flags, caplog):
    model = QualityModel(
        _plot_rows(_BIRD_LINES, ("cross", "cross", "rise", "land_on", "land_on")),
        suggestions={5: "Kết bằng lúc Bi yên tâm nghỉ trên cành."}, replacements=replacement, reviews=({}, flags),
    )

    story, _ = learning_story.generate_learning_story(_bird_request(), model)

    assert narrations(story) == list(_BIRD_LINES)
    assert len(model.prompts("replacements")) == 1
    assert "scene=5 codes=KEPT,REPAIR_REQUESTED" in caplog.text
    assert "private story" not in caplog.text


def test_rewrite_keeps_a_valid_replacement_when_another_scene_fails_verification():
    warmer_ending = "Chim Bi đậu trên cành, chiếc mỏ cam hướng về nắng ấm."
    model = QualityModel(
        _plot_rows(_BIRD_LINES, ("cross", "cross", "rise", "land_on", "land_on")),
        suggestions={2: "Giải thích vì sao Bi đổi hướng.", 5: "Cho Bi nghỉ trên cành trong nắng ấm."},
        replacements={2: "Cành thấp rung nên chim Bi bay vòng qua.", 5: warmer_ending},
        reviews=({}, {2: ["new_claim"]}),
    )

    story, _ = learning_story.generate_learning_story(_bird_request(), model)

    assert narrations(story) == [*_BIRD_LINES[:4], warmer_ending]
    assert len(model.prompts("replacements")) == 1


def test_bird_cannot_lick_even_when_the_action_follows_an_instrument():
    rows = _plot_rows(_BIRD_LINES, ("cross", "cross", "rise", "land_on", "land_on"))
    rows[5]["story_2"] = "Bi dùng mỏ màu cam liếm cánh."
    model = QualityModel(rows)
    model.writes.append({5: rows[5]})

    story, _ = learning_story.generate_learning_story(_bird_request(), model)

    assert narrations(story) == list(_BIRD_LINES)
    assert "liếm" not in model.prompts("quality")[0]


def test_cat_can_look_at_the_ball_but_cannot_sniff_the_grass():
    request = fish_lesson("mèo", ())
    request["adult_confirmed_idea"] = "Mèo tên là Héo chơi với quả bóng đỏ."
    lines = (
        "Mèo Héo muốn chơi với quả bóng đỏ.",
        "Một cành cây khô chắn lối của mèo Héo.",
        "Mèo Héo đi vòng qua cành cây.",
        "Mèo Héo nhìn quả bóng đỏ.",
        "Mèo Héo dừng lại bên bóng, đuôi vẫy nhẹ.",
    )
    rows = _plot_rows(lines, ("go_to", "stay", "cross", "go_to", "wag"))
    rows[4]["story_2"] = "Mũi hồng ngửi mùi cỏ."
    model = QualityModel(rows)
    model.writes.append({4: rows[4]})

    story, _ = learning_story.generate_learning_story(request, model)

    assert narrations(story) == list(lines)
    assert "ngửi" not in model.prompts("quality")[0]


@pytest.mark.parametrize(("text", "name", "expected"), [
    ("B\u00f4ng hoa \u0111\u1ecf n\u1edf.", "flower", "red flower"),
    ("Qu\u1ea3 b\u00f3ng xanh d\u01b0\u01a1ng l\u0103n.", "ball", "blue ball"),
    ("B\u00f4ng hoa t\u00edm n\u1edf.", "white flower", "white flower"),
    ("B\u00f4ng hoa n\u1edf.", "flower", "flower"),
    ("A blue ball rests near a path.", "ball", "blue ball"),
])
def test_prop_colours_follow_explicit_narration(text, name, expected):
    from story_writer.staging import _carry_prop_colours

    colours = {}
    assert _carry_prop_colours([{ "name_en": name }], text, colours)[0]["name_en"] == expected


def test_rejected_background_keeps_first_accepted_place():
    from story_writer.staging import _story_place

    rows = {n: scene(n, stage={"place": "garden"}) for n in range(1, 6)}
    rows[1]["background_en"] = "A wide green meadow with a winding path."
    assert _story_place(rows, {3: ["BACKGROUND"], 4: ["BACKGROUND"], 5: ["BACKGROUND"]}) == "meadow"


def test_rejected_later_backgrounds_keep_dog_story_meadow(monkeypatch):
    from story_writer.plan import _make_plot_plan
    from story_writer.staging import _assemble

    request = fish_lesson("ch\u00f3", ("tai", "\u0111u\u00f4i"))
    request["adult_confirmed_idea"] = "Ch\u00fa ch\u00f3 \u0111i ch\u01a1i tr\u00ean b\u00e3i c\u1ecf."
    plan = _make_plot_plan(request, (), name_syllables=3)
    rows = {n: scene(n, stage={"place": "garden", "move": "stay"}) for n in range(1, 6)}
    rows[1]["background_en"] = "A wide green meadow with a winding path."
    for n in (3, 4, 5):
        rows[n]["background_en"] = "A child in a garden."
    lines = ["Ch\u00fa ch\u00f3 vui \u0111i tr\u00ean b\u00e3i c\u1ecf."] * 5
    monkeypatch.setattr(learning_story, "check_script", lambda *args, **kwargs: None)
    _, learning = _assemble(plan, "Ch\u00fa ch\u00f3 vui", rows,
                            {n: ["BACKGROUND"] for n in (3, 4, 5)}, set(), lines)
    assert all(row["direction"]["background_en"] == video_director.PLACE_SCENERY["meadow"]
               for row in learning["scenes"][2:])
