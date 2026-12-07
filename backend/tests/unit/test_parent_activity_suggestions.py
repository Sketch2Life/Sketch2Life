from __future__ import annotations

import unicodedata
from dataclasses import replace

import pytest

from sketch2life.application.ports.parent_activity_catalog import ParentActivityLesson
from sketch2life.application.services.parent_activity_suggestions import (
    ParentActivitySuggestionError,
    ParentActivitySuggestionService,
    _contains_unsafe_action,
    _has_child_agency,
    _has_explicit_exploration,
    _has_explicit_outdoor_setting,
    _has_incomplete_vietnamese_sentence_tail,
    _is_renderable_activity,
    _sanitize_context_label,
    classify_parent_activity_worker_failure,
)


def _activity(title: str, *, kind: str = "outdoor") -> dict[str, str]:
    return {
        "title": title,
        "objective": "Quan sát cánh bướm và các hình dạng trong khu vườn.",
        "materials_text": "Giấy và bút sáp tùy chọn.",
        "preparation_text": "Người lớn chọn khu vườn an toàn và chuẩn bị giấy.",
        "instructions_text": (
            "Ngoài trời trong vườn, trẻ tự chọn vị trí để quan sát bướm; "
            "người lớn ở cạnh hỗ trợ và mời trẻ mô tả điều con nhìn thấy."
        ),
        "observation_notes": "Ghi nhận trẻ chọn quan sát màu sắc hay chuyển động.",
        "safety_notes": "Không chạm hoặc bắt côn trùng; luôn có người lớn giám sát.",
        "activity_kind": kind,
    }


def test_incomplete_worker_text_maps_to_safe_parent_quality_rejection() -> None:
    assert classify_parent_activity_worker_failure(
        "MODAL_MODEL_OUTPUT_INCOMPLETE_TEXT"
    ) == ("PARENT_ACTIVITY_QUALITY_GATE_REJECTED", "ACTIVITY_TEXT_INCOMPLETE")


def test_other_terminal_worker_errors_remain_distinguishable() -> None:
    assert classify_parent_activity_worker_failure(
        "MODAL_GPU_UNAVAILABLE"
    ) == ("MODAL_GPU_UNAVAILABLE", None)


@pytest.mark.parametrize("subject_word", ["lá", "chó", "voi", "đó"])
def test_sentence_tail_gate_accepts_vietnamese_nouns_with_tone_marks(
    subject_word: str,
) -> None:
    sentence = f"Trẻ quan sát {subject_word}."

    assert not _has_incomplete_vietnamese_sentence_tail(sentence)
    assert not _has_incomplete_vietnamese_sentence_tail(
        unicodedata.normalize("NFD", sentence)
    )


@pytest.mark.parametrize("dangling_word", ["là", "cho", "với", "do"])
def test_sentence_tail_gate_still_rejects_vietnamese_connective_endings(
    dangling_word: str,
) -> None:
    assert _has_incomplete_vietnamese_sentence_tail(
        f"Trẻ quan sát {dangling_word}."
    )


def _lesson(
    *,
    band: str = "age-72-107-months-v1",
    activity: dict[str, str] | None = None,
    access_source: str = "PUBLIC",
) -> ParentActivityLesson:
    return ParentActivityLesson(
        lesson_id="lesson-1",
        version_id="version-4",
        version_no=4,
        content_sha256="a" * 64,
        title="Bài học về bướm",
        topic="Bướm trong khu vườn",
        drawing_subject="Bướm",
        target_age_band_ref=band,
        target_age_band_version=1,
        access_source=access_source,
        activities=(activity or _activity("Quan sát bướm trong vườn"),),
    )


class _Catalog:
    def __init__(self, lessons: tuple[ParentActivityLesson, ...]) -> None:
        self.lessons = lessons

    def list_accessible_lessons(self, *, parent_principal_ref: str):
        assert parent_principal_ref == "synthetic-parent"
        return self.lessons


def _prepare(
    lessons: tuple[ParentActivityLesson, ...],
    *,
    adult_idea: str = "Con muốn quan sát bướm màu tím cùng mẹ.",
    interests: str = "Thích động vật và màu tím; tên bé là Linh.",
):
    service = ParentActivitySuggestionService(_Catalog(lessons))
    prepared = service.prepare(
        parent_principal_ref="synthetic-parent",
        context_snapshot={
            "age_months": 72,
            "interests_summary": interests,
            "topic": "Bướm",
            "adult_confirmed_idea": adult_idea,
        },
        subject_label="Bướm",
        visible_features=["cánh đối xứng", "râu"],
        pinned_lesson_snapshot=None,
    )
    return service, prepared


def test_the_activity_worker_only_gets_the_tags_it_accepts() -> None:
    # FEAT-099 added tags for the story; the deployed activity worker rejects any it does not list.
    _service, prepared = _prepare(
        (_lesson(activity=_activity("Quan sát bướm trong vườn")),),
        interests="Thích khủng long, ô tô và mèo.",
    )

    assert prepared.worker_input["profile_interest_tags"] == ["animals"]


def test_catalog_context_excerpt_stops_at_word_boundary_without_mutating_lesson() -> None:
    source_activity = _activity("Quan sát bướm trong vườn")
    source_activity["instructions_text"] = (
        "Trẻ cùng người lớn quan sát bướm trong khu vườn "
        + "và mô tả điều trẻ nhìn thấy " * 80
    )
    lesson = _lesson(activity=source_activity)

    _service, prepared = _prepare((lesson,))

    context_activity = prepared.worker_input["candidate_activities"][0]["activity"]
    bounded_instructions = context_activity["instructions_text"]
    normalized_source = " ".join(source_activity["instructions_text"].split())
    assert len(bounded_instructions) <= 1400
    assert bounded_instructions.endswith("…")
    assert normalized_source.startswith(bounded_instructions[:-1])
    assert normalized_source[len(bounded_instructions) - 1].isspace()
    assert source_activity["instructions_text"].endswith("và mô tả điều trẻ nhìn thấy " * 1)
    assert len(source_activity["instructions_text"]) > len(bounded_instructions)
    assert prepared.truncated_catalog_context_field_count == 1


def _fallbacks() -> list[dict[str, str]]:
    return [
        {
            **_activity("Theo dấu bóng cánh bướm"),
            "objective": "So sánh bóng của cánh bướm với hình dáng trong bức tranh.",
            "instructions_text": (
                "Ở sân vườn ngoài trời, trẻ tự chọn nơi có nắng để quan sát bóng lá; "
                "người lớn hỗ trợ đặt giấy và hỏi trẻ muốn so sánh hình nào."
            ),
            "safety_notes": "Tránh nhìn trực tiếp vào mặt trời; luôn có người lớn ở cạnh.",
        },
        {
            **_activity("Tìm màu hoa quanh vườn"),
            "objective": "Quan sát màu hoa và liên hệ với màu sắc của con bướm.",
            "instructions_text": (
                "Trong khu vườn ngoài trời, trẻ có thể chọn một bông hoa đã rụng để quan sát; "
                "người lớn đi cùng và giúp trẻ so sánh màu mà không cần hái hoa."
            ),
            "safety_notes": "Không nếm hoa hoặc lá; người lớn nhắc trẻ rửa tay sau hoạt động.",
        },
        {
            **_activity("Đếm cánh và lá rơi"),
            "objective": "Luyện quan sát và đếm bằng cách so sánh cánh bướm với lá rụng.",
            "instructions_text": (
                "Ở bãi cỏ an toàn, trẻ tự chọn vài chiếc lá đã rụng để đếm và so sánh; "
                "người lớn giám sát, hỗ trợ khi trẻ muốn ghi lại kết quả."
            ),
            "safety_notes": "Chỉ dùng lá đã rụng, tránh cây lạ và luôn có người lớn giám sát.",
        },
    ]


def _draft_without_exploration(title: str, creature: str) -> dict[str, str]:
    """A draft that passes every content rule except explicit exploration."""

    return {
        **_activity(title),
        "objective": f"Vẽ lại hình con {creature} theo ý thích của trẻ.",
        "preparation_text": f"Người lớn đặt giấy vẽ cho hình con {creature} ở sân vườn.",
        "instructions_text": (
            f"Ở ngoài sân, trẻ tự chọn màu để vẽ con {creature}; "
            "người lớn đi cùng và hỗ trợ khi trẻ cần."
        ),
    }


def _resolve_drafts(activities: list[dict[str, str]]) -> dict:
    service, prepared = _prepare(())
    return service.resolve(
        prepared=prepared,
        raw_result=_worker_result(
            decision="NO_MATCH",
            reason="Không có hoạt động phù hợp.",
            activities=activities,
        ),
        request_id="00000000-0000-0000-0000-000000000001",
        story_run_id="00000000-0000-0000-0000-000000000002",
        understanding_revision=1,
        modal_call_id=None,
    )


def test_gate_drops_only_the_failing_drafts_and_keeps_the_first_three_passing():
    good = _fallbacks()
    drafts = [
        good[0],
        _draft_without_exploration("Vẽ bướm bằng màu sáp", "bướm"),
        good[1],
        _draft_without_exploration("Tô cánh chim trên giấy", "chim"),
        good[2],
    ]

    response = _resolve_drafts(drafts)

    assert [item["title"] for item in response["activities"]] == [
        item["title"] for item in good
    ]


def test_gate_returns_at_most_three_activities_when_more_drafts_pass():
    fourth = {
        **_activity("Nghe tiếng chim ở góc vườn"),
        "objective": "Lắng nghe âm thanh ngoài trời và kể lại điều trẻ nhận ra.",
        "instructions_text": (
            "Ở góc vườn yên tĩnh, trẻ tự chọn chỗ ngồi để lắng nghe tiếng chim; "
            "người lớn ngồi bên hỗ trợ trẻ đếm số âm thanh khác nhau."
        ),
    }

    response = _resolve_drafts([*_fallbacks(), fourth])

    assert len(response["activities"]) == 3
    assert fourth["title"] not in [item["title"] for item in response["activities"]]


def test_gate_rejects_when_fewer_than_three_drafts_pass_and_names_the_first_reason():
    good = _fallbacks()
    drafts = [
        good[0],
        _draft_without_exploration("Vẽ bướm bằng màu sáp", "bướm"),
        good[1],
        _draft_without_exploration("Tô cánh chim trên giấy", "chim"),
    ]

    with pytest.raises(ParentActivitySuggestionError) as caught:
        _resolve_drafts(drafts)

    assert caught.value.code == "PARENT_ACTIVITY_QUALITY_GATE_REJECTED"
    assert caught.value.diagnostic_code == "EXPLORATION_NOT_EXPLICIT"


def _worker_result(*, decision: str, selections=None, reason="", activities=None):
    return {
        "schema_version": "sketch2life.parent-activity-suggestions.v2",
        "decision": decision,
        "selected_candidates": selections or [],
        "no_match_reason": reason,
        "age_band_months": "72-107",
        "fallback_activities": activities or [],
    }


def test_prepare_sends_minimized_context_and_only_exact_age_public_shared_candidates():
    eligible_public = _lesson()
    eligible_shared = replace(
        _lesson(activity=_activity("Mô tả bướm trong vườn")),
        lesson_id="lesson-2",
        version_id="version-2",
        access_source="SHARED",
    )
    wrong_age = replace(
        _lesson(band="age-36-71-months-v1"),
        lesson_id="lesson-younger",
        version_id="version-younger",
    )
    unknown_legacy_band = replace(
        _lesson(band="age-3-6"),
        lesson_id="lesson-unknown-band",
        version_id="version-unknown-band",
    )
    private = replace(_lesson(access_source="PRIVATE"), lesson_id="private")
    indoor = replace(
        _lesson(activity=_activity("Vẽ bướm trong lớp", kind="indoor")),
        lesson_id="indoor",
    )
    pii_activity = _activity("Quan sát bướm có thông tin liên hệ")
    pii_activity["instructions_text"] += " Liên hệ linh@example.test."
    pii_lesson = replace(
        _lesson(activity=pii_activity),
        lesson_id="lesson-with-pii",
        version_id="version-with-pii",
    )
    service, prepared = _prepare(
        (
            eligible_public,
            eligible_shared,
            wrong_age,
            unknown_legacy_band,
            private,
            indoor,
            pii_lesson,
        )
    )

    assert prepared.candidate_count == 2
    assert prepared.accessible_lesson_count == 7
    assert prepared.age_access_eligible_lesson_count == 4
    assert prepared.age_access_eligible_activity_count == 2
    assert prepared.relevance_matched_activity_count == 2
    assert set(prepared.candidates_by_ref) == {"C001", "C002"}
    assert prepared.worker_input["age_band_months"] == "72-107"
    assert prepared.worker_input["adult_confirmed_idea"] == (
        "Con muốn quan sát bướm màu tím cùng mẹ."
    )
    assert prepared.worker_input["profile_interest_tags"] == ["animals", "colors"]
    assert prepared.worker_input["narration_interest_tags"] == ["insects", "colors"]
    assert "Linh" not in str(prepared.worker_input)
    assert "image" not in prepared.worker_input
    assert "parent_principal_ref" not in prepared.worker_input
    assert "linh@example.test" not in str(prepared.worker_input)


def test_prepare_reports_relevance_matches_before_top_twelve_worker_cap():
    lessons = tuple(
        replace(
            _lesson(),
            lesson_id=f"lesson-{index}",
            version_id=f"version-{index}",
            activities=(_activity(f"Quan sát bướm trong vườn {index}"),),
        )
        for index in range(15)
    )

    _, prepared = _prepare(lessons)

    assert prepared.accessible_lesson_count == 15
    assert prepared.age_access_eligible_lesson_count == 15
    assert prepared.age_access_eligible_activity_count == 15
    assert prepared.relevance_matched_activity_count == 15
    assert prepared.candidate_count == 12
    assert len(prepared.worker_input["candidate_activities"]) == 12


def test_prepare_reports_empty_catalog_counts_for_ai_fallback_path():
    _, prepared = _prepare(())

    assert prepared.accessible_lesson_count == 0
    assert prepared.age_access_eligible_lesson_count == 0
    assert prepared.age_access_eligible_activity_count == 0
    assert prepared.relevance_matched_activity_count == 0
    assert prepared.candidate_count == 0
    assert prepared.worker_input["candidate_activities"] == []


def test_prepare_sends_only_sanitized_adult_confirmed_idea_to_worker():
    _, prepared = _prepare(
        (),
        adult_idea=(
            "Con muốn quan sát bướm màu tím. Liên hệ linh@example.test hoặc 0901234567."
        ),
    )

    idea = prepared.worker_input["adult_confirmed_idea"]
    assert "quan sát bướm màu tím" in idea
    assert "linh@example.test" not in idea
    assert "0901234567" not in idea
    assert len(idea) <= 300


def test_catalog_selection_returns_canonical_versioned_activity_not_worker_rewrite():
    service, prepared = _prepare((_lesson(),))
    rewritten = _activity("Worker rewrite that must not be returned")
    raw = _worker_result(
        decision="CATALOG_MATCH",
        selections=[{"candidate_ref": "C001", "match_reason": "Khớp chủ đề và quan sát bướm."}],
    )
    raw["fallback_activities"] = []

    response = service.resolve(
        prepared=prepared,
        raw_result=raw,
        request_id="00000000-0000-0000-0000-000000000001",
        story_run_id="00000000-0000-0000-0000-000000000002",
        understanding_revision=1,
        modal_call_id="modal-call",
    )

    activity = response["activities"][0]
    assert activity["title"] == "Quan sát bướm trong vườn"
    assert activity["title"] != rewritten["title"]
    assert activity["source"] == "PUBLISHED_SHARED_LESSON"
    assert activity["source_lesson_version_id"] == "version-4"
    assert activity["source_content_sha256"] == "a" * 64
    assert activity["match_reason"] == "Khớp chủ đề và quan sát bướm."
    assert response["selection_mode"] == "CATALOG_SELECTION"


def test_pinned_lesson_uses_exact_immutable_version_and_age_band_snapshot():
    service = ParentActivitySuggestionService(_Catalog(()))
    pinned = {
        "lesson_id": "lesson-pinned",
        "version_id": "version-pinned-3",
        "version_no": 3,
        "content_sha256": "b" * 64,
        "title": "Bài bướm đã chọn",
        "topic": "Bướm",
        "drawing_subject": "Bướm",
        "target_age_band_ref": "age-72-107-months-v1",
        "target_age_band_version": 1,
        "activities": [_activity("Quan sát bướm")],
    }
    prepared = service.prepare(
        parent_principal_ref="synthetic-parent",
        context_snapshot={
            "age_months": 72,
            "interests_summary": "Thiên nhiên",
            "topic": "Bướm",
            "adult_confirmed_idea": "Quan sát bướm",
        },
        subject_label="Bướm",
        visible_features=["cánh"],
        pinned_lesson_snapshot=pinned,
    )

    assert prepared.candidate_count == 1
    candidate = prepared.candidates_by_ref["C001"]
    assert candidate.version_id == "version-pinned-3"
    assert candidate.content_sha256 == "b" * 64
    assert candidate.source == "PINNED_LESSON"


def test_catalog_selection_rejects_unknown_candidate_ref():
    service, prepared = _prepare((_lesson(),))
    raw = _worker_result(
        decision="CATALOG_MATCH",
        selections=[{"candidate_ref": "C999", "match_reason": "Phù hợp."}],
    )
    raw["fallback_activities"] = []

    with pytest.raises(ParentActivitySuggestionError, match="MODAL_OUTPUT_CONTRACT_INVALID"):
        service.resolve(
            prepared=prepared,
            raw_result=raw,
            request_id="00000000-0000-0000-0000-000000000001",
            story_run_id="00000000-0000-0000-0000-000000000002",
            understanding_revision=1,
            modal_call_id=None,
        )


def test_fallback_requires_three_distinct_safe_outdoor_child_led_drafts():
    service, prepared = _prepare(())
    raw = _worker_result(
        decision="NO_MATCH",
        reason="Không có hoạt động catalog phù hợp với bối cảnh này.",
        activities=_fallbacks(),
    )

    response = service.resolve(
        prepared=prepared,
        raw_result=raw,
        request_id="00000000-0000-0000-0000-000000000001",
        story_run_id="00000000-0000-0000-0000-000000000002",
        understanding_revision=1,
        modal_call_id="modal-call",
    )

    assert response["selection_mode"] == "AI_GENERATED_FALLBACK"
    assert len(response["activities"]) == 3
    assert {item["source"] for item in response["activities"]} == {"AI_GENERATED_DRAFT"}
    assert all(item["source_lesson_version_id"] is None for item in response["activities"])


def test_fallback_gate_accepts_valid_topic_noun_at_sentence_end():
    service, prepared = _prepare(())
    activities = _fallbacks()
    activities[0]["objective"] = "Trẻ so sánh cánh bướm với chiếc lá."
    raw = _worker_result(
        decision="NO_MATCH",
        reason="Không có hoạt động catalog phù hợp.",
        activities=activities,
    )

    response = service.resolve(
        prepared=prepared,
        raw_result=raw,
        request_id="00000000-0000-0000-0000-000000000001",
        story_run_id="00000000-0000-0000-0000-000000000002",
        understanding_revision=1,
        modal_call_id=None,
    )

    assert response["selection_mode"] == "AI_GENERATED_FALLBACK"


def test_fallback_allows_concise_materials_and_observation_fragments():
    service, prepared = _prepare(())
    activities = _fallbacks()
    activities[0]["materials_text"] = "Giấy, bút sáp"
    activities[0]["observation_notes"] = "Màu cánh, cách trẻ lựa chọn"
    raw = _worker_result(
        decision="NO_MATCH",
        reason="Không có hoạt động phù hợp.",
        activities=activities,
    )

    response = service.resolve(
        prepared=prepared,
        raw_result=raw,
        request_id="00000000-0000-0000-0000-000000000001",
        story_run_id="00000000-0000-0000-0000-000000000002",
        understanding_revision=1,
        modal_call_id=None,
    )

    assert response["selection_mode"] == "AI_GENERATED_FALLBACK"
    assert response["activities"][0]["materials_text"] == "Giấy, bút sáp"
    assert response["activities"][0]["observation_notes"] == "Màu cánh, cách trẻ lựa chọn"


@pytest.mark.parametrize("field", ["instructions_text", "safety_notes"])
def test_fallback_still_rejects_incomplete_core_sentences(field):
    service, prepared = _prepare(())
    activities = _fallbacks()
    activities[0][field] = activities[0][field].rstrip(".!?… ")
    raw = _worker_result(
        decision="NO_MATCH",
        reason="Không có hoạt động phù hợp.",
        activities=activities,
    )

    with pytest.raises(ParentActivitySuggestionError) as caught:
        service.resolve(
            prepared=prepared,
            raw_result=raw,
            request_id="00000000-0000-0000-0000-000000000001",
            story_run_id="00000000-0000-0000-0000-000000000002",
            understanding_revision=1,
            modal_call_id=None,
        )

    assert caught.value.diagnostic_code == "ACTIVITY_TEXT_INCOMPLETE"


def test_fire_safety_gate_distinguishes_lua_fabric_from_fire():
    assert not _contains_unsafe_action("Trẻ dùng khăn lụa làm cánh bướm ngoài trời.")
    assert _contains_unsafe_action("Trẻ đốt lửa trong khu vườn.")
    assert not _contains_unsafe_action("Người lớn nhắc trẻ tránh lửa.")


@pytest.mark.parametrize(
    "instruction",
    [
        "Trẻ tự chọn một thẻ màu để so sánh.",
        "Bé chủ động quan sát hình mai rùa.",
        "Các em tự thử nghiệm cách xếp hình.",
        "Con có thể chọn màu mình muốn vẽ.",
    ],
)
def test_child_agency_gate_accepts_natural_vietnamese_wording(instruction):
    assert _has_child_agency(instruction)


@pytest.mark.parametrize(
    "instruction",
    [
        "Bé nhìn kỹ những vệt màu trên mai rùa.",
        "Các em theo dõi bóng chiếc lá trên sân.",
        "Con lắng nghe tiếng chim trong vườn.",
        "Trẻ nhận ra chiếc lá có hai mặt màu khác nhau.",
        "Bé phát hiện vệt nước đã đổi hình dạng.",
        "Các em đếm những chiếc lá rụng ở sân trường.",
        "Trẻ ghi lại điều mình tìm thấy bằng hình vẽ.",
        "Con đặt câu hỏi về dấu vết trên mai rùa.",
    ],
)
def test_child_agency_gate_accepts_explicit_child_inquiry_actions(instruction):
    assert _has_child_agency(instruction)


def test_child_agency_gate_does_not_accept_a_negated_choice():
    assert not _has_child_agency("Trẻ không được tự chọn thẻ màu.")


@pytest.mark.parametrize(
    "instruction",
    [
        "Trẻ không theo dõi bóng chiếc lá.",
        "Bé không được đếm những cánh hoa.",
        "Các em không nên chạm vào dấu vết đó.",
    ],
)
def test_child_agency_gate_rejects_negated_inquiry_actions(instruction):
    assert not _has_child_agency(instruction)


@pytest.mark.parametrize(
    "instruction",
    [
        "Bé nhìn kỹ đường đi của chú rùa.",
        "Các em theo dõi bóng chiếc lá rồi kể điều mình nhận ra.",
        "Trẻ đếm và ghi lại số cánh hoa đã rụng.",
        "Con thử xem vỏ cây có những dấu hiệu nào.",
        "Bé mô tả điều vừa phát hiện trong góc vườn.",
        "Trẻ đặt câu hỏi về âm thanh nghe thấy ngoài sân.",
    ],
)
def test_exploration_gate_accepts_concrete_child_inquiry_wording(instruction):
    assert _has_explicit_exploration(instruction)


def test_exploration_gate_does_not_accept_choosing_or_drawing_alone():
    assert not _has_explicit_exploration("Trẻ tự chọn màu và vẽ một bông hoa.")


@pytest.mark.parametrize(
    "instruction",
    [
        "Ở ngoài sân, trẻ quan sát bóng của mai rùa.",
        "Tại sân chơi, bé tự chọn một thẻ hình.",
        "Trong góc vườn, các em so sánh màu sắc.",
        "Ngoài hiên nhà, con thử xếp các thẻ.",
        "Trên ban công an toàn, trẻ quan sát cây.",
        "Ở sân sau, bé theo dõi bóng chiếc lá.",
        "Trong vườn trường, các em đếm những chiếc lá rụng.",
        "Ở sân trước nhà, trẻ tìm dấu hiệu của chú rùa.",
        "Bé mô tả bồn cây ngoài sân.",
    ],
)
def test_outdoor_setting_gate_accepts_common_vietnamese_places(instruction):
    assert _has_explicit_outdoor_setting(instruction)


@pytest.mark.parametrize(
    "instruction",
    ["Ở nơi thoáng, trẻ quan sát cây.", "Tại khu vực an toàn, bé tìm dấu vết."],
)
def test_outdoor_setting_gate_rejects_vague_locations(instruction):
    assert not _has_explicit_outdoor_setting(instruction)


def test_fallback_accepts_safe_lua_fabric_in_materials():
    service, prepared = _prepare(())
    activities = _fallbacks()
    activities[2]["materials_text"] = "Khăn lụa mềm, giấy màu và khoảng sân rộng."
    raw = _worker_result(
        decision="NO_MATCH",
        reason="Không có hoạt động phù hợp.",
        activities=activities,
    )

    response = service.resolve(
        prepared=prepared,
        raw_result=raw,
        request_id="00000000-0000-0000-0000-000000000001",
        story_run_id="00000000-0000-0000-0000-000000000002",
        understanding_revision=1,
        modal_call_id=None,
    )

    assert response["selection_mode"] == "AI_GENERATED_FALLBACK"


def test_fallback_gate_exposes_safe_diagnostic_code_for_outdoor_setting():
    service, prepared = _prepare(())
    activities = _fallbacks()
    activities[0]["instructions_text"] = (
        "Trẻ tự chọn nơi quan sát bướm; người lớn đi cùng và hỗ trợ khi cần."
    )
    activities[0]["preparation_text"] = "Người lớn chuẩn bị giấy và bút màu."
    raw = _worker_result(
        decision="NO_MATCH",
        reason="Không có hoạt động phù hợp.",
        activities=activities,
    )

    with pytest.raises(ParentActivitySuggestionError) as caught:
        service.resolve(
            prepared=prepared,
            raw_result=raw,
            request_id="00000000-0000-0000-0000-000000000001",
            story_run_id="00000000-0000-0000-0000-000000000002",
            understanding_revision=1,
            modal_call_id=None,
        )

    assert caught.value.code == "PARENT_ACTIVITY_QUALITY_GATE_REJECTED"
    assert caught.value.diagnostic_code == "OUTDOOR_SETTING_NOT_EXPLICIT"


def test_fallback_gate_rejects_non_latin_script_with_safe_diagnostic():
    service, prepared = _prepare(())
    activities = _fallbacks()
    activities[0]["objective"] += " 見."
    raw = _worker_result(
        decision="NO_MATCH",
        reason="Không có hoạt động phù hợp.",
        activities=activities,
    )

    with pytest.raises(ParentActivitySuggestionError) as caught:
        service.resolve(
            prepared=prepared,
            raw_result=raw,
            request_id="00000000-0000-0000-0000-000000000001",
            story_run_id="00000000-0000-0000-0000-000000000002",
            understanding_revision=1,
            modal_call_id=None,
        )

    assert caught.value.diagnostic_code == "NON_VIETNAMESE_SCRIPT"


def test_fallback_gate_rejects_truncated_text_with_safe_diagnostic():
    service, prepared = _prepare(())
    activities = _fallbacks()
    activities[0]["objective"] = "Trẻ khám phá màu sắc của cánh bướm ngoài"
    raw = _worker_result(
        decision="NO_MATCH",
        reason="Không có hoạt động phù hợp.",
        activities=activities,
    )

    with pytest.raises(ParentActivitySuggestionError) as caught:
        service.resolve(
            prepared=prepared,
            raw_result=raw,
            request_id="00000000-0000-0000-0000-000000000001",
            story_run_id="00000000-0000-0000-0000-000000000002",
            understanding_revision=1,
            modal_call_id=None,
        )

    assert caught.value.diagnostic_code == "ACTIVITY_TEXT_INCOMPLETE"


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        ("objective", "Trẻ quan sát con r."),
        ("objective", "Trẻ quan sát môi trường tự."),
        ("preparation_text", "Người lớn chuẩn bị thẻ để trẻ."),
        (
            "instructions_text",
            "Ở ngoài trời, trẻ tự quan sát vỏ rùa hình lục. Người lớn hỗ trợ khi cần.",
        ),
        (
            "instructions_text",
            "Trẻ phân loại thẻ theo màu sắc hoặc hình. Người lớn ở cạnh.",
        ),
        ("safety_notes", "Giữ khoảng cách nếu con rùa di chuyển hoặc có."),
    ],
)
def test_fallback_gate_rejects_punctuated_but_incomplete_vietnamese_tails(
    field: str, replacement: str
):
    service, prepared = _prepare(())
    activities = _fallbacks()
    activities[0][field] = replacement
    raw = _worker_result(
        decision="NO_MATCH",
        reason="Không có hoạt động phù hợp.",
        activities=activities,
    )

    with pytest.raises(ParentActivitySuggestionError) as caught:
        service.resolve(
            prepared=prepared,
            raw_result=raw,
            request_id="00000000-0000-0000-0000-000000000001",
            story_run_id="00000000-0000-0000-0000-000000000002",
            understanding_revision=1,
            modal_call_id=None,
        )

    assert caught.value.code == "PARENT_ACTIVITY_QUALITY_GATE_REJECTED"
    assert caught.value.diagnostic_code == "ACTIVITY_TEXT_INCOMPLETE"


@pytest.mark.parametrize(
    "mutate",
    [
        lambda items: items.__setitem__(0, {**items[0], "activity_kind": "indoor"}),
        lambda items: items.__setitem__(0, {**items[0], "instructions_text": "Dùng dao cắt lá."}),
        lambda items: items.__setitem__(
            0, {**items[0], "instructions_text": "Trẻ làm theo hướng dẫn."}
        ),
        lambda items: items.__setitem__(1, dict(items[0])),
    ],
)
def test_fallback_quality_gate_fails_closed(mutate):
    service, prepared = _prepare(())
    activities = _fallbacks()
    mutate(activities)
    raw = _worker_result(
        decision="NO_MATCH",
        reason="Không có hoạt động phù hợp.",
        activities=activities,
    )

    with pytest.raises(
        ParentActivitySuggestionError, match="PARENT_ACTIVITY_QUALITY_GATE_REJECTED"
    ):
        service.resolve(
            prepared=prepared,
            raw_result=raw,
            request_id="00000000-0000-0000-0000-000000000001",
            story_run_id="00000000-0000-0000-0000-000000000002",
            understanding_revision=1,
            modal_call_id=None,
        )


@pytest.mark.parametrize(
    "phrase",
    [
        "bé Linh",
        "con Nam",
        "em Hoa",
        "bé Đạt",
        "bé Ánh",
        "con Ân",
        "Bé Linh",
        "Con Nam",
        "Em Hoa",
    ],
)
def test_capitalized_casual_name_is_removed_and_activity_is_rejected(phrase):
    assert _sanitize_context_label(phrase, limit=300) == ""

    activity = _activity("Quan sát bướm trong vườn")
    activity["instructions_text"] += f" {phrase}."
    assert _is_renderable_activity(activity) is None


@pytest.mark.parametrize(
    "sentence",
    [
        "bé đi dạo",
        "bé đặt một câu",
        "bé chọn lá",
        "con chim",
        "em bé",
        "bé yêu",
        "Cùng bé nhặt ba chiếc lá",
    ],
)
def test_lowercase_word_after_casual_prefix_is_preserved_and_renderable(sentence):
    assert _sanitize_context_label(sentence, limit=300) == sentence

    activity = _activity("Quan sát bướm trong vườn")
    activity["instructions_text"] += f" {sentence}."
    assert _is_renderable_activity(activity) is not None


@pytest.mark.parametrize(
    "sentence",
    [
        "Cùng bé nhặt ba chiếc lá khác nhau, đặt cạnh tranh cây xanh.",
        "Bé chỉ bóng nắng dưới tán cây xanh và kể màu bông hoa nhìn thấy.",
    ],
)
def test_seed_activity_sentences_with_lowercase_words_remain_safe(sentence):
    assert _sanitize_context_label(sentence, limit=300) == sentence

    activity = _activity("Quan sát bướm trong vườn")
    activity["instructions_text"] += f" {sentence}"
    assert _is_renderable_activity(activity) is not None
