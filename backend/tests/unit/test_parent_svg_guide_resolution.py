"""FEAT-097 and FEAT-099: guides come from the project's own recipes, one level for every age."""

from __future__ import annotations

import pytest

from sketch2life.infrastructure.svg.openmoji_guide import build_openmoji_guide
from sketch2life.infrastructure.svg.parent_guide import build_parent_svg_guide


@pytest.mark.parametrize("subject", ["Rùa biển", "Con rùa biển", "Rua Bien"])
def test_parent_svg_guide_resolves_sea_turtle_aliases(subject: str) -> None:
    result = build_parent_svg_guide(topic="Đại dương", intended_subject=subject)

    assert result is not None
    assert result["intended_subject"] == subject
    assert result["generation_source"] == "CURATED_SOURCE_DERIVATION"
    assert result["derivation"]["engine_id"] == "sketch2life-shape-recipe"
    assert result["derivation"]["method"] == "AUTHORED_SHAPE_RECIPE_V1"
    assert result["reference_source"]["asset_id"] == "recipe-turtle-simple"
    assert result["status"] == "DRAFT" and result["review_required"] is True
    assert 5 <= result["stage_count"] <= 8
    assert result["path_count"] <= 20


def test_an_idea_that_names_nothing_falls_back_to_the_topic() -> None:
    result = build_parent_svg_guide(topic="con bướm", intended_subject="một ngày thật vui")

    assert result["reference_source"]["asset_id"] == "recipe-butterfly-simple"


def test_a_subject_without_a_recipe_has_no_guide() -> None:
    assert build_parent_svg_guide(topic="Đại dương", intended_subject="Con hổ") is None


def test_openmoji_does_not_match_unrelated_sea_subject_to_turtle() -> None:
    assert build_openmoji_guide("Sao biển") is None


def test_session_guide_uses_current_gallery_strokes() -> None:
    from sketch2life.infrastructure.svg.session_drawing_source import automatic_drawing_steps

    guide = build_parent_svg_guide(topic="Động vật", intended_subject="con cá")
    assert guide is not None
    assert guide["reference_source"]["asset_id"] == "gallery-drawing-fish"
    assert guide["stage_count"] == 8
    assert guide["path_count"] == sum(map(len, automatic_drawing_steps("fish")))
    assert len(guide["learning"]["steps"]) == 6


def test_session_guide_uses_published_geometry_and_instructions(monkeypatch) -> None:
    from sketch2life.infrastructure.svg import parent_guide

    layer = {"drawing": {"steps": [
        {"part": "Thân", "text": "Con vẽ nét ngắn.", "strokes": [[[1, 2], [3, 4]]]}
        for _ in range(8)
    ]}}
    monkeypatch.setattr(parent_guide, "published_customization", lambda _subject: layer)
    guide = build_parent_svg_guide(topic="Động vật", intended_subject="con cá")
    assert guide is not None
    assert guide["reference_source"]["asset_id"] == "published-drawing-fish"
    assert guide["document"]["paths"][0]["d"] == "M 1.00 2.00 L 3.00 4.00"
    assert guide["guide"]["stages"][0]["instruction_vi"] == "Con vẽ nét ngắn."
    assert build_openmoji_guide("Rùa biển") is not None
