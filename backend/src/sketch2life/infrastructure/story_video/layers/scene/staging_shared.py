"""Values and helpers that the layers engine shares with its family staging modules."""

from __future__ import annotations

from PIL import Image, ImageChops


def _differ(one: Image.Image, other: Image.Image) -> bool:
    """Whether two sceneries are different pictures, not one picture shown again."""

    small = (64, 36)
    gap = ImageChops.difference(
        one.convert("L").resize(small), other.convert("L").resize(small)
    )
    return sum(gap.histogram()[24:]) > 0.05 * small[0] * small[1]
