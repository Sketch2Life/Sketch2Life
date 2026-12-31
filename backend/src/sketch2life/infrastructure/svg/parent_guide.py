"""Build private SVG drawing guides for Parent sessions from shape recipes (FEAT-097)."""

from __future__ import annotations

import hashlib
from typing import Any, Final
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
from sketch2life.infrastructure.svg.guide_customization_store import published as published_customization
from sketch2life.infrastructure.svg.guide_pack_library import build_learning
from sketch2life.infrastructure.svg.recipe_guide import build_recipe_guide, find_recipe
from sketch2life.infrastructure.svg.sanitizer import canonical_json_bytes
from sketch2life.infrastructure.svg.session_drawing_source import build_session_drawing


class ParentSvgGuideUnavailable(ValueError):
    """The request cannot name a subject."""


def build_parent_svg_guide(
    *,
    topic: str,
    intended_subject: str | None,
    request_id: str | None = None,
    subject_id: str | None = None,
    customization: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """The recipe named by the adult's idea, else by the topic; ``None`` when neither names one."""
    normalized_topic = " ".join(topic.split())
    subject = " ".join((intended_subject or "").split())
    if len(normalized_topic) < 2 or len(normalized_topic) > 120 or len(subject) > 160:
        raise ParentSvgGuideUnavailable("PARENT_SVG_GUIDE_INPUT_INVALID")

    source_guide = build_recipe_guide(
        [text for text in (subject, normalized_topic) if text], subject_id=subject_id
    )
    if source_guide is None:
        return None

    layer = customization if customization is not None else published_customization(source_guide.subject_id)
    session_guide = build_session_drawing(source_guide, layer)
    drawing_updated = session_guide is not source_guide
    source_guide = session_guide
    request_id = request_id or str(uuid4())
    generated = source_guide.generated
    document = generated.document.model_dump(mode="json")
    document_sha256 = hashlib.sha256(canonical_json_bytes(document)).hexdigest()
    guide = SvgTopicStrokeGuideV1(
        guide_id=request_id,
        title_vi=generated.title_vi,
        parts=generated.parts,
        stages=generated.stages,
    )
    derivation = SvgTopicStrokeGuideDerivationV1(
        engine_id=source_guide.engine_id,
        engine_revision=source_guide.engine_revision,
        source_guide_uri=source_guide.source_guide_uri,
        source_guide_sha256=source_guide.source_guide_sha256,
        method=source_guide.derivation_method,
        source_path_count=source_guide.source_path_count,
        path_lineage=[
            SvgTopicStrokeGuidePathLineageV1.model_validate(item)
            for item in source_guide.path_lineage
        ],
    )
    response = SvgTopicStrokeGuideSourceDraftResponseV1(
        request_id=request_id,
        topic=normalized_topic,
        intended_subject=subject or None,
        status="DRAFT",
        review_required=True,
        persisted=False,
        generation_source="CURATED_SOURCE_DERIVATION",
        derivation=derivation,
        reference_source=source_guide.reference_source,
        reference_illustration=source_guide.reference_illustration,
        document=generated.document,
        document_sha256=document_sha256,
        guide=guide,
        learning=build_learning(source_guide.subject_id, layer),
        path_count=len(generated.document.paths),
        stage_count=len(generated.stages),
        quality_gates_passed=[
            "GALLERY_DRAWING_ORDER_PRESERVED",
            "ADAPTIVE_4_TO_8_STAGES",
            "DRAWING_SOURCE_PROVENANCE_INCLUDED",
            "PRIVATE_DRAFT_REQUIRES_ADULT_REVIEW",
        ] if drawing_updated else [
            "RECIPE_LEVEL_RULES_PASSED",
            "BIGGEST_PART_FIRST_AND_CONNECTED",
            "INSTRUCTION_NAMES_ITS_PART",
            "ADAPTIVE_4_TO_8_STAGES",
            "RECIPE_PROVENANCE_INCLUDED",
            "PRIVATE_DRAFT_REQUIRES_ADULT_REVIEW",
        ],
    )
    return response.model_dump(mode="json")


def _clean_names(topic: str, intended_subject: str | None) -> tuple[str, str]:
    normalized_topic = " ".join(topic.split())
    subject = " ".join((intended_subject or "").split())
    if len(normalized_topic) < 2 or len(normalized_topic) > 120 or len(subject) > 160:
        raise ParentSvgGuideUnavailable("PARENT_SVG_GUIDE_INPUT_INVALID")
    return normalized_topic, subject


def catalog_topic_key(*, topic: str, intended_subject: str | None) -> str | None:
    """The catalog topic of the subject the adult named, or ``None`` when no subject is named.

    Names are still matched with the authored aliases; the drawing itself is read from the catalog.
    """
    normalized_topic, subject = _clean_names(topic, intended_subject)
    recipe = find_recipe([text for text in (subject, normalized_topic) if text])
    return None if recipe is None else recipe.subject_id.replace("_", "-")


def build_parent_svg_guide_from_catalog(
    *,
    topic: str,
    intended_subject: str | None,
    item: dict[str, Any],
    request_id: str | None = None,
) -> dict[str, Any]:
    """The same private draft, built from an approved catalog item read from object storage."""
    normalized_topic, subject = _clean_names(topic, intended_subject)
    request_id = request_id or str(uuid4())
    document = SvgDocumentV1.model_validate(item["document"])
    document_json = document.model_dump(mode="json")
    stored_guide = item["guide"]
    guide = SvgTopicStrokeGuideV1(
        guide_id=request_id,
        title_vi=stored_guide["title_vi"],
        parts=stored_guide["parts"],
        stages=stored_guide["stages"],
    )
    labels = {
        path_id: part.label_vi for part in guide.parts for path_id in part.path_ids
    }
    method: Final = "AUTHORED_SHAPE_RECIPE_V1"
    derivation = SvgTopicStrokeGuideDerivationV1(
        engine_id="sketch2life-svg-catalog",
        engine_revision="1.0.0",
        source_guide_uri=None,
        source_guide_sha256=item["guide_sha256"],
        method=method,
        source_path_count=len(document.paths),
        path_lineage=[
            SvgTopicStrokeGuidePathLineageV1.model_validate(
                {
                    "derived_path_id": path.path_id,
                    "source_path_ids": [path.path_id],
                    "feature_vi": labels.get(path.path_id, guide.title_vi),
                    "operation": method,
                }
            )
            for path in document.paths
        ],
    )
    response = SvgTopicStrokeGuideSourceDraftResponseV1(
        request_id=request_id,
        topic=normalized_topic,
        intended_subject=subject or None,
        status="DRAFT",
        review_required=True,
        persisted=False,
        generation_source="CURATED_SOURCE_DERIVATION",
        derivation=derivation,
        reference_source=SvgReferenceSourceProvenanceV1(
            asset_id=item["catalog_entry_id"],
            dataset_name="Sketch2Life SVG catalog",
            dataset_revision="1",
            source_sha256=item["source_sha256"],
            license_id=item["license_id"],
            license_uri=item["license_uri"],
        ),
        reference_illustration=SvgReferenceIllustrationDocumentV1.model_validate(
            {"view_box": document_json["view_box"], "paths": document_json["paths"]}
        ),
        document=document,
        document_sha256=hashlib.sha256(canonical_json_bytes(document_json)).hexdigest(),
        guide=guide,
        path_count=len(document.paths),
        stage_count=len(guide.stages),
        quality_gates_passed=[
            "APPROVED_CATALOG_GUIDE",
            "READ_FROM_OBJECT_STORAGE",
            "BIGGEST_PART_FIRST_AND_CONNECTED",
            "INSTRUCTION_NAMES_ITS_PART",
            "PRIVATE_DRAFT_REQUIRES_ADULT_REVIEW",
        ],
    )
    return response.model_dump(mode="json")


__all__ = [
    "ParentSvgGuideUnavailable",
    "build_parent_svg_guide",
    "build_parent_svg_guide_from_catalog",
    "catalog_topic_key",
]
