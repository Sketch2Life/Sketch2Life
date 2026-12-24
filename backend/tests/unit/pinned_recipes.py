"""The sample drawings the layer engine tests were written against.

The drawing guides are redrawn for children from time to time; a test of the engine needs a
drawing that stays the same. A subject without a pinned copy is read from the guides.
"""

from __future__ import annotations

import json
from pathlib import Path

from sketch2life.benchmark.part_masks import scoring_set
from sketch2life.benchmark.part_masks.scoring_set import Recipe, parse_recipe

_PINNED = Path(__file__).resolve().parents[1] / "fixtures" / "drawing_recipes"


def load_recipe(subject: str) -> Recipe:
    pinned = _PINNED / f"vi.{subject}.simple.json"
    if not pinned.is_file():
        return scoring_set.load_recipe(subject)
    return parse_recipe(json.loads(pinned.read_text(encoding="utf-8")))
