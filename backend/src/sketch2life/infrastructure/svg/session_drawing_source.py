"""Adapt the gallery drawing to the bounded Parent session SVG contract."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from typing import Any

from sketch2life.contracts.schemas.svg_engine import (
    SvgReferenceIllustrationDocumentV1,
    SvgTopicStrokeGuideModelResultV1,
)
from sketch2life.domain.guide_drawing import check_drawing
from sketch2life.infrastructure.svg.recipe_guide import RecipeGuide
from sketch2life.infrastructure.svg.sanitizer import canonical_json_bytes

ENGINE_ID = "sketch2life-session-drawing"
_AUTO_STEPS = (
    Path(__file__).resolve().parents[2]
    / "resources"
    / "guide_drawings"
    / "auto_steps.json"
)


@lru_cache(maxsize=1)
def _automatic_drawings() -> dict[str, Any]:
    try:
        return json.loads(_AUTO_STEPS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def automatic_drawing_steps(subject_id: str) -> list[list[list[list[float]]]]:
    return _automatic_drawings().get(subject_id, [])


def _svg_polyline(points: list[list[float]]) -> str:
    return "M " + " L ".join(f"{x:.2f} {y:.2f}" for x, y in points)


def build_session_drawing(
    recipe: RecipeGuide,
    customization: dict[str, Any] | None,
) -> RecipeGuide:
    published = (customization or {}).get("drawing")
    is_published = isinstance(published, dict) and not check_drawing(published)
    steps = published.get("steps", []) if is_published else []
    is_published = 4 <= len(steps) <= 14 and all(step.get("strokes") for step in steps)
    if not is_published:
        steps = [
            {"strokes": strokes}
            for strokes in automatic_drawing_steps(recipe.subject_id)
            if strokes
        ]
    if len(steps) < 4:
        return recipe

    count = min(len(steps), 8)
    # Consecutive stages keep the original stroke order. A published layer can have 14 steps.
    groups = [
        steps[index * len(steps) // count : (index + 1) * len(steps) // count]
        for index in range(count)
    ]
    source_count = sum(len(step["strokes"]) for step in steps)
    paths, stages, parts, lineage = [], [], [], []
    source_index = 0
    for index, group in enumerate(groups, start=1):
        labels = [
            step["part"].strip() for step in group if step.get("part", "").strip()
        ]
        label = " · ".join(labels) or f"Nét vẽ {index}"
        instruction = " ".join(
            step["text"].strip() for step in group if step.get("text", "").strip()
        )
        if not instruction:
            instruction = "Con vẽ theo các nét mẫu đang hiện nhé."
        strokes = [stroke for step in group for stroke in step["strokes"]]
        chunk_size = 2 if len(strokes) > 64 or source_count > 400 else 1
        path_ids = []
        for offset in range(0, len(strokes), chunk_size):
            chunk = strokes[offset : offset + chunk_size]
            path_id = f"drawing-{index}-{offset + 1}"
            path_ids.append(path_id)
            paths.append(
                {
                    "path_id": path_id,
                    "d": " ".join(map(_svg_polyline, chunk)),
                    "fill": "none",
                    "stroke": "#2b2438",
                    "stroke_width": 1.2,
                }
            )
            lineage.append(
                {
                    "derived_path_id": path_id,
                    "feature_vi": label[:120],
                    "source_path_ids": [
                        f"stroke-{n}"
                        for n in range(source_index + 1, source_index + len(chunk) + 1)
                    ],
                    "operation": recipe.derivation_method,
                }
            )
            source_index += len(chunk)
        part_id = f"part-{index}"
        parts.append(
            {
                "part_id": part_id,
                "label_vi": label,
                "path_ids": path_ids,
                "depends_on": [parts[-1]["part_id"]] if parts else [],
            }
        )
        stages.append(
            {
                "step_index": index,
                "instruction_vi": instruction[:120].rstrip(),
                "part_ids": [part_id],
                "new_path_ids": path_ids,
                "animation_order": path_ids,
            }
        )

    document = {
        "schema_version": "SvgDocumentV1",
        "view_box": "0 0 100 100",
        "paths": paths,
    }
    generated = SvgTopicStrokeGuideModelResultV1.model_validate(
        {
            "schema_version": "SvgTopicStrokeGuideContentV1",
            "title_vi": recipe.generated.title_vi,
            "document": document,
            "parts": parts,
            "stages": stages,
        }
    )
    digest = hashlib.sha256(canonical_json_bytes(steps)).hexdigest()
    source = recipe.reference_source.model_dump()
    origin = "published" if is_published else "gallery"
    source.update(
        asset_id=f"{origin}-drawing-{recipe.subject_id}",
        dataset_name="Sketch2Life published guide"
        if is_published
        else "Sketch2Life guide gallery",
        dataset_revision="1",
        source_sha256=digest,
    )
    illustration = SvgReferenceIllustrationDocumentV1.model_validate(
        {
            "view_box": "0 0 100 100",
            "paths": paths,
        }
    )
    return replace(
        recipe,
        generated=generated,
        reference_source=type(recipe.reference_source).model_validate(source),
        reference_illustration=illustration,
        engine_id=ENGINE_ID,
        engine_revision="1.0.0",
        source_guide_sha256=digest,
        source_path_count=source_count,
        path_lineage=tuple(lineage),
    )
