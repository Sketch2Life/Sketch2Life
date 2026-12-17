"""G4 over a story as it is stored: the video composed from what the source reader hands over must
match what the gate expects from the same rows.

The words are those of the first real render (the dog story), which the gate refused because the
manifest builder digested the reader's story in another shape than the G2 receipt covers.
"""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image
from test_video_layers_engine import DOG, PAPER_BOX, Cutter, Reader, png
from test_video_painted_scenes import Check, Painter
from test_video_pipeline_orchestrator import _Assembler, _Narration, _pipeline, _source
from test_video_publication_gate import GEN, RUN, Rows, Session, digest

from sketch2life.application.ports.parent_story_inputs import drawing_check_evidence
from sketch2life.application.ports.story_video import VideoRenderResult
from sketch2life.application.services.input_safety_receipts import (
    append_drawing_receipts,
    append_text_receipts,
)
from sketch2life.application.services.story_output_receipts import (
    DISPLAYED_KIND,
    append_story_receipt,
    decide_displayed,
)
from sketch2life.application.services.video_manifest_builder import (
    CAPTION_TEXT_MISMATCH,
    NARRATION_TEXT_MISMATCH,
    build_video_evidence,
)
from sketch2life.application.story_staging import unpack_sections
from sketch2life.application.video_pipeline.timeline_planner import PlannerSubject
from sketch2life.domain import video_manifest as codes
from sketch2life.domain.safety_receipt import SafetyVerdict
from sketch2life.domain.video_manifest import ManifestKind
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    InMemorySafetyReceiptRepository,
)
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    LayersSceneRenderer,
)
from sketch2life.infrastructure.story_video.layers.core.painted import PictureStudio
from sketch2life.infrastructure.story_video.sql_source_reader import SqlVideoSourceReader
from sketch2life.infrastructure.story_video.video_safety import (
    VideoAssetReceipts,
    VideoPublicationGate,
    expected_inputs,
)

TITLE = "Chuyến đi của Na"
NARRATIONS = (
    "Chú chó Na đi dạo trong vườn. Na muốn tìm một bông hoa xinh. Na đi nhẹ nhàng trên cỏ.",
    "Na, chú chó, thấy một vũng nước lớn. Na có đôi tai cụp mềm mại. Na dừng lại nhìn vũng nước.",
    "Na, chú chó, đi vòng qua vũng nước. Na có đôi mắt tròn sáng. Na đi tiếp về phía trước.",
    "Na đi tới một bông hoa đỏ. Na có đuôi cong lên vui vẻ. Na đứng yên bên cạnh hoa.",
    "Na tìm thấy bông hoa xinh. Na vẫy đuôi thật vui vẻ. Na rất vui trong ngày hôm nay.",
)
SECTIONS = {
    "opening": NARRATIONS[0], "middle": " ".join(NARRATIONS[1:4]), "ending": NARRATIONS[4],
}
STAGES = (
    (None, "chó", None, "stay", "A sunny garden with a path and green grass.", []),
    ("tai", "tai", "observed-1", "stay", "A garden path with a small puddle in the middle.", []),
    ("mắt", "mắt", "observed-2", "cross", "A garden path with green grass on both sides.", []),
    ("đuôi", "đuôi", "observed-3", "go_to", "A sunny garden with a red flower near the path.", []),
    (None, "chó", None, "wag", "A sunny garden with a red flower and green grass.", []),
)
PLANNED = [
    {
        "scene_index": index, "part": part, "key_term": term, "fact_id": fact,
        "stage": {"move": move, "view": "medium", "light": "day", "place": "garden"},
        "action_en": f"The drawn subject moves gently: {move.replace('_', ' ')}.",
        "setting_en": setting, "direction": {"props": props, "background_en": setting},
    }
    for index, (part, term, fact, move, setting, props) in enumerate(STAGES, start=1)
]
FACTS = [
    {"id": "observed-1", "kind": "PART", "part": "tai", "text": "Chó có tai cụp.",
     "key_terms": ["tai"]},
    {"id": "observed-2", "kind": "PART", "part": "mắt", "text": "Chó có mắt tròn.",
     "key_terms": ["mắt"]},
    {"id": "observed-3", "kind": "PART", "part": "đuôi", "text": "Chó có đuôi cong lên.",
     "key_terms": ["đuôi"]},
]
TOLD = [
    {"scene_index": index, "title": f"Cảnh {index}", "narration": text}
    for index, text in enumerate(NARRATIONS, start=1)
]
CONTEXT = {
    "activity_title": "Vẽ con cá trên giấy lớn ngoài trời",
    "teacher_direction": "Bước 1: Vẽ một hình bầu dục lớn làm thân cá. — vị trí: trên trang vẽ",
    "objectives": ["Trẻ nhận biết con cá và vẽ con cá bằng các hình đơn giản."],
}
REVISION = {
    "status": "CONFIRMED", "story_sha256": "a" * 64, "title": TITLE,
    "story_content": {
        **SECTIONS, "staging_issue": "STAGING_NOT_USED",
        "learning": {"scenes": PLANNED, "facts": FACTS, "review": {"scenes": []},
                     "fact_source": "OBSERVATION"},
    },
    "context_revision": 1, "source_asset_sha256": "0" * 64,
}
DRAWING = png(DOG.image)
INPUT_ROW = {
    "derived_sha256": digest(DRAWING), "original_sha256": "0" * 64,
    "derived_asset_ref": "parent/run/normalized.png", "original_asset_ref": "parent/run/original",
    "context_snapshot": CONTEXT,
}
RECORD = SimpleNamespace(
    generation_id=GEN, run_id=RUN, story_revision_id="rev-1", script_hash="a" * 64,
)


def stored_rows(told: list[dict[str, Any]] = TOLD) -> Rows:
    return Rows(REVISION, told, INPUT_ROW)


def as_read(told: list[dict[str, Any]] = TOLD):
    """The ``VideoSource`` with the story and learning script exactly as the SQL reader makes it."""

    reader = SqlVideoSourceReader(None, None)  # type: ignore[arg-type]
    learning = reader._learning(Rows(told), REVISION, "rev-1")
    return replace(
        _source(),
        run_id=RUN, age_months=36, drawing_png=DRAWING, drawing_sha256="0" * 64,
        story={"title": TITLE, **unpack_sections(REVISION["story_content"])},
        learning=learning,
        subjects=(PlannerSubject("e1", "con chó", "main"),),
        subject_boxes={"e1": PAPER_BOX},
        context_texts=tuple(
            [CONTEXT["teacher_direction"], CONTEXT["activity_title"], *CONTEXT["objectives"]]
        ),
    )


def receipts() -> InMemorySafetyReceiptRepository:
    """What the backend recorded before the video: G0, G1 and the G2 of the worker's story."""

    store = InMemorySafetyReceiptRepository()
    shown, verdict, _reason = decide_displayed(
        {"title": TITLE, "story": SECTIONS, "scenes": TOLD}, {"scenes": PLANNED, "facts": FACTS}
    )
    assert verdict.value == "PASS"
    append_story_receipt(
        store, run_id=RUN, attempt="story", kind=DISPLAYED_KIND, digest=shown,
        verdict=SafetyVerdict.PASS, reason_code="PASS",
    )
    append_drawing_receipts(
        store, run_id=RUN, evidence=drawing_check_evidence(
            upload_sha256=digest(DRAWING), model_input_png=DRAWING,
            verdict="PASS", reason_code="PASS", checker_version="checker-v1",
        ),
    )
    append_text_receipts(
        store, run_id=RUN, attempt="context",
        texts=(CONTEXT["teacher_direction"], CONTEXT["activity_title"], *CONTEXT["objectives"]),
        verdict=SafetyVerdict.PASS, reason_code="PASS",
    )
    return store


def composed(store: InMemorySafetyReceiptRepository, source):
    """The real preparation and layers renderer, with a picture painter that fails."""

    painter = Painter(error=True)
    pipeline, _ = _pipeline(
        prep=LayersScenePreparation(
            reader=Reader(), cutter=Cutter(), studio=PictureStudio(painter, Check()),
            size=(320, 180),
        ),
        render=LayersSceneRenderer(
            encode=lambda _frames, **_options: b"clip", asset_safety=lambda _png: "PASS"
        ),
        narration=_Narration(0.05), assembler=_Assembler(),
    )
    result = pipeline.run(source, safety=VideoAssetReceipts(Session, RUN, lambda _s: store))
    assert painter.batches  # painting was asked for and failed: drawn sets were composed
    return result


def refusals(store, source, result) -> tuple[str, ...]:
    session = Session()
    gate = VideoPublicationGate(
        lambda: session,
        frame_check=lambda _png: "PASS",
        frames=lambda _mp4, numbers: [Image.new("RGB", (64, 36)) for _ in numbers],
        repository=lambda _s: store,
        expected=lambda _s, record: expected_inputs(stored_rows(), record),
    )
    rendered = VideoRenderResult(
        content=result.video, media_type="video/mp4",
        evidence=build_video_evidence(source, result, generation_id=GEN),
    )
    return gate.refusals(RECORD, rendered)


def test_the_stored_dog_story_with_fallback_pictures_passes_the_publication_gate() -> None:
    store, source = receipts(), as_read()
    result = composed(store, source)

    assert refusals(store, source, result) == ()

    sections = build_video_evidence(source, result, generation_id=GEN).manifest.sections
    assert sections[ManifestKind.BACKGROUND]
    assert [cue.text for cue in result.assembly.cues]
    spoken = " ".join(cue.text for cue in result.assembly.cues)
    assert " ".join(spoken.split()) == " ".join(NARRATIONS)


@pytest.mark.parametrize("scene", [0, 4])
def test_words_other_than_the_stored_ones_are_still_refused(scene: int) -> None:
    changed = [dict(row) for row in TOLD]
    changed[scene]["narration"] = changed[scene]["narration"].replace("Na", "Bo", 1)
    store, source = receipts(), as_read(changed)

    found = refusals(store, source, composed(store, source))

    assert set(found) == {
        NARRATION_TEXT_MISMATCH, CAPTION_TEXT_MISMATCH, codes.ASSET_OMITTED, codes.UNKNOWN_HASH
    }


@pytest.mark.parametrize("section", ["opening", "middle", "ending"])
def test_a_story_section_other_than_the_stored_one_is_still_refused(section: str) -> None:
    source = as_read()
    source = replace(source, story={**source.story, section: "Một câu khác."})
    store = receipts()

    found = refusals(store, source, composed(store, source))

    assert NARRATION_TEXT_MISMATCH in found and CAPTION_TEXT_MISMATCH in found


# Stage S5: the stored source pair is outside every digest.
@pytest.mark.parametrize("source_kind", ["MODEL", "TEMPLATE"])
def test_a_stored_source_pair_leaves_the_manifest_and_the_gate_unchanged(
    monkeypatch: pytest.MonkeyPatch, source_kind: str
) -> None:
    store = receipts()  # the G2 receipt was recorded over the story without the pair
    before = as_read()
    old = build_video_evidence(before, composed(store, before), generation_id=GEN).manifest
    monkeypatch.setitem(
        REVISION["story_content"],
        "learning",
        {**REVISION["story_content"]["learning"], "script_source": source_kind,
         "scene_sources": [source_kind] * 5},
    )

    source = as_read()
    result = composed(store, source)

    assert "script_source" not in source.learning and "scene_sources" not in source.learning
    assert refusals(store, source, result) == ()
    assert build_video_evidence(source, result, generation_id=GEN).manifest == old
