"""Bundled drawing recipes turned into SVG catalog intake material.

Each recipe becomes deterministic SVG bytes, catalog metadata and a stroke guide whose source
binding is added after the asset exists. Nothing here writes storage or rows.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any, Final
from xml.sax.saxutils import quoteattr

from sketch2life.application.ports.svg_catalog import SvgSample
from sketch2life.domain.drawing_recipe import (
    DrawingRecipeError,
    Recipe,
    check_recipe,
    compile_recipe,
    parse_recipe,
)
from sketch2life.infrastructure.svg.recipe_guide import RECIPE_DIRECTORY

REPOSITORY_URL: Final = "https://github.com/CaoDat-2410/Sketch2Life"
_SOURCE_BASE: Final = (
    f"{REPOSITORY_URL}/blob/main/backend/src/sketch2life/resources/drawing_recipes"
)


def _svg_source(compiled: Mapping[str, Any]) -> str:
    paths = "".join(
        f"<path id={quoteattr(path['path_id'])} d={quoteattr(path['d'])} "
        f"fill={quoteattr(path['fill'])} stroke={quoteattr(path['stroke'])} "
        f"stroke-width={quoteattr(str(path['stroke_width']))}/>"
        for path in compiled["paths"]
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox={quoteattr(compiled["view_box"])}>'
        f"{paths}</svg>"
    )


def build_sample(file_name: str, recipe: Recipe) -> SvgSample:
    compiled = compile_recipe(recipe)
    source_svg = _svg_source(compiled)
    return SvgSample(
        file_name=file_name,
        asset_request={
            "contract": "SvgCatalogAssetCreateRequestV1",
            "title_vi": compiled["title_vi"],
            "topic_key": recipe.subject_id.replace("_", "-"),
            "alt_text_vi": f"Hình nét vẽ: {recipe.aliases[0]}",
            "source_uri": f"{_SOURCE_BASE}/{file_name}",
            "license_id": "PROJECT-OWNED",
            "license_uri": REPOSITORY_URL,
            "source_svg": source_svg,
        },
        source_sha256=hashlib.sha256(source_svg.encode("utf-8")).hexdigest(),
        guide={
            "schema_version": "SketchStrokeGuideV3",
            "guide_id": f"recipe-{recipe.subject_id}-{recipe.level}",
            "title_vi": compiled["title_vi"],
            "parts": compiled["parts"],
            "stages": compiled["stages"],
        },
    )


def _load_sample(path: Path) -> SvgSample:
    try:
        recipe = parse_recipe(json.loads(path.read_bytes().decode("utf-8")))
        broken = check_recipe(recipe)
        if broken:
            return SvgSample(file_name=path.name, error_code=broken[0])
        return build_sample(path.name, recipe)
    except DrawingRecipeError as exc:
        return SvgSample(file_name=path.name, error_code=exc.code)
    except (OSError, UnicodeError, ValueError, TypeError, AttributeError):
        return SvgSample(file_name=path.name, error_code="RECIPE_UNREADABLE")


def load_recipe_samples(directory: Path) -> tuple[SvgSample, ...]:
    """Every recipe file in a stable order; a bad file is reported, never dropped."""

    return tuple(_load_sample(path) for path in sorted(directory.glob("*.json")))


@lru_cache(maxsize=1)
def bundled_recipe_samples() -> tuple[SvgSample, ...]:
    return load_recipe_samples(RECIPE_DIRECTORY)


__all__ = ["REPOSITORY_URL", "build_sample", "bundled_recipe_samples", "load_recipe_samples"]
