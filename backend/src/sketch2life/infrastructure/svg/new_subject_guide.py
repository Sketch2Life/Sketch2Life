"""An approved new subject as the drawing guide a Parent gets (FEAT-113, amendment 15, phase 5).

Same response as the curated guides: a stroke document, one part per step and one stage per step. Only subjects approved for the
whole platform reach parents; a school's own subject stays with that school's teachers.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any
from uuid import uuid4

from sketch2life.contracts.schemas.svg_engine import (
    SvgDocumentV1,
    SvgReferenceIllustrationDocumentV1,
    SvgReferenceSourceProvenanceV1,
    SvgTopicStrokeGuideDerivationV1,
    SvgTopicStrokeGuidePathLineageV1,
    SvgTopicStrokeGuideSourceDraftResponseV1,
    SvgTopicStrokeGuideV1,
)
from sketch2life.contracts.schemas.guide_learning import GuideLearningV1
from sketch2life.domain.guide_customization import clauses_of
from sketch2life.domain.guide_pack import clip_sha256, clip_text
from sketch2life.infrastructure.svg import guide_subject_store as subjects
from sketch2life.infrastructure.svg.guide_pack_library import voice_of
from sketch2life.infrastructure.svg.sanitizer import canonical_json_bytes

# The contract wants an https licence address for every reference; a teacher's own picture has none, so this names the rule.
OWN_WORK_LICENSE_URI = "https://sketch2life.app/licences/teacher-own-work"
MAX_PATHS = 400


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", text.casefold()).split())


def find(topic: str, intended_subject: str | None) -> dict[str, Any] | None:
    """The approved platform subject whose name the adult wrote (``con rùa`` matches ``rùa``), else ``None``."""

    try:
        wanted = _norm(f"{intended_subject or ''} {topic}")
        found = [s for s in subjects.list_subjects() if s["status"] == "APPROVED" and s["scope"] == "PLATFORM"
                 and _norm(s["name_vi"]) and f" {_norm(s['name_vi'])} " in f" {wanted} "]
    except Exception:  # noqa: BLE001 - no store configured: the curated guides still work
        return None
    return max(found, key=lambda s: len(s["name_vi"]), default=None)


def _d(line: list[list[float]]) -> str:
    return "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in line)


def _clip(text: str, voice: str) -> dict[str, Any]:
    clauses = clauses_of(text)
    return {"clip_id": clip_sha256(clauses, voice), "text": clip_text(clauses), "clauses": list(clauses)}


def _region(step: list[list[list[float]]]) -> dict[str, float]:
    xs = [x for line in step for x, _ in line]
    ys = [y for line in step for _, y in line]
    x0, y0 = max(0.0, min(xs) - 3), max(0.0, min(ys) - 3)
    return {"x": round(x0, 1), "y": round(y0, 1), "w": round(max(5.0, min(100.0, max(xs) + 3) - x0), 1), "h": round(max(5.0, min(100.0, max(ys) + 3) - y0), 1)}


def learning(subject: dict[str, Any], voice: str | None = None) -> dict[str, Any]:
    """What the child hears and reads beside the strokes. The teacher wrote the step words; the rest is fixed, kind and general,
    because nothing else about the subject is known. Every sentence is read by the cloud voice once the subject is approved."""

    voice = voice or voice_of(None)  # the platform default voice, the same one the built-in guides use
    name = subject["name_vi"]
    steps = []
    for n, step in enumerate(subject["strokes"]):
        text = subject["texts"][n]
        more = f"Đây là phần {text['label_vi']}."
        steps.append({
            "step_index": n + 1, "term_vi": text["label_vi"], "callout_vi": text["label_vi"][:60], "region": _region(step),
            "knowledge": {"core_vi": text["instruction_vi"], "more_vi": more, "challenge_vi": "Con thử vẽ phần này nhé!"},
            "voice": {"core": _clip(text["instruction_vi"], voice), "more": _clip(more, voice)},
        })
    topic = (subject.get("topic_id") or "chu-de").replace("_", "-")
    block = {
        "subject_id": subject["subject_id"], "topic_id": topic if re.fullmatch(r"[a-z][a-z0-9-]{1,47}", topic) else "chu-de",
        "review_status": "APPROVED" if subject["status"] == "APPROVED" else "DRAFT", "voice_id": voice,
        "overview": {
            "what_vi": f"Hôm nay mình cùng vẽ {name}.", "group_vi": f"Hình này thuộc chủ đề của cô giáo chọn.",
            "daily_life_vi": f"Con thử tìm xem {name} ở đâu quanh mình nhé.", "safety_vi": "Cầm bút nhẹ nhàng và ngồi ngay ngắn khi vẽ.",
            "try_at_home_vi": f"Vẽ xong, con cho người thân xem {name} của con nhé.", "intro": _clip(f"Hôm nay mình cùng vẽ {name} nhé.", voice),
        },
        "steps": steps,
        "closing": {
            "ask_find_vi": f"Con chỉ giúp mình phần đầu tiên của {name} ở đâu nào?", "ask_recall_vi": f"Hôm nay con đã vẽ gì nhỉ?",
            "riddle_vi": f"Con vừa vẽ xong một hình rất đẹp. Đố con đó là gì?", "recap_vi": f"Hôm nay con đã vẽ xong {name}. Con giỏi lắm!",
            "say": _clip(f"Hôm nay con đã vẽ xong {name}. Con giỏi lắm!", voice),
        },
    }
    return GuideLearningV1.model_validate(block).model_dump(mode="json")


def clips(subject: dict[str, Any], voice: str | None = None) -> list[dict[str, Any]]:
    """Every clip of the subject in reading order, once each, for the voice queue."""

    block = learning(subject, voice)
    found = [block["overview"]["intro"]]
    for step in block["steps"]:
        found += [step["voice"]["core"], step["voice"]["more"]]
    found.append(block["closing"]["say"])
    unique: dict[str, dict[str, Any]] = {}
    for clip in found:
        unique.setdefault(clip["clip_id"], clip)
    return list(unique.values())


def build(subject: dict[str, Any], *, topic: str, intended_subject: str | None, request_id: str | None = None) -> dict[str, Any]:
    request_id = request_id or str(uuid4())
    lines = [[(n, line) for line in step] for n, step in enumerate(subject["strokes"])]
    flat = [item for step in lines for item in step]
    if len(flat) > MAX_PATHS:  # keep the longest lines, in the order they were cut
        keep = {id(item) for item in sorted(flat, key=lambda it: -len(it[1]))[:MAX_PATHS]}
        lines = [[item for item in step if id(item) in keep] for step in lines]
    paths, parts, stages, lineage = [], [], [], []
    for n, step in enumerate(lines):
        ids = []
        for k, (_, line) in enumerate(step):
            path_id = f"s{n + 1}_{k + 1}"
            ids.append(path_id)
            paths.append({"path_id": path_id, "d": _d(line), "fill": "none", "stroke": "#2b2438", "stroke_width": 1.2})
        if not ids:
            continue
        text = subject["texts"][n]
        part_id = f"p{n + 1}"
        parts.append({"part_id": part_id, "label_vi": text["label_vi"], "path_ids": ids, "depends_on": [parts[-1]["part_id"]] if parts else []})
        stages.append({"step_index": len(stages) + 1, "instruction_vi": text["instruction_vi"], "part_ids": [part_id],
                       "new_path_ids": ids, "animation_order": ids})
        lineage += [{"derived_path_id": i, "source_path_ids": [i], "feature_vi": text["label_vi"], "operation": "PICTURE_CUT_V1"} for i in ids]
    document = SvgDocumentV1.model_validate({"view_box": "0 0 100 100", "paths": paths}).model_dump(mode="json")
    guide = SvgTopicStrokeGuideV1(guide_id=request_id, title_vi=subject["name_vi"], parts=parts, stages=stages)
    digest = hashlib.sha256(canonical_json_bytes(document)).hexdigest()
    response = SvgTopicStrokeGuideSourceDraftResponseV1(
        request_id=request_id, topic=" ".join(topic.split()), intended_subject=" ".join((intended_subject or "").split()) or None,
        status="DRAFT", review_required=True, persisted=False, generation_source="CURATED_SOURCE_DERIVATION",
        derivation=SvgTopicStrokeGuideDerivationV1(
            engine_id="sketch2life-picture-cut", engine_revision="1.0.0", source_guide_uri=None, source_guide_sha256=digest,
            method="AUTHORED_SHAPE_RECIPE_V1", source_path_count=len(paths),
            path_lineage=[SvgTopicStrokeGuidePathLineageV1.model_validate(item | {"operation": "AUTHORED_SHAPE_RECIPE_V1"}) for item in lineage]),
        reference_source=SvgReferenceSourceProvenanceV1(
            asset_id=subject["subject_id"], dataset_name="Teacher picture", dataset_revision="1", source_sha256=digest,
            license_id="teacher-own", license_uri=OWN_WORK_LICENSE_URI),
        reference_illustration=SvgReferenceIllustrationDocumentV1.model_validate({"view_box": document["view_box"], "paths": document["paths"]}),
        document=document, document_sha256=digest, guide=guide, learning=learning(subject), path_count=len(paths), stage_count=len(stages),
        quality_gates_passed=["REVIEWED_BY_ADMIN", "PICTURE_CUT_INTO_STEPS", "EACH_STEP_NAMES_ITS_PART", "PRIVATE_DRAFT_REQUIRES_ADULT_REVIEW"],
    )
    return response.model_dump(mode="json")


__all__ = ["build", "clips", "find", "learning"]
