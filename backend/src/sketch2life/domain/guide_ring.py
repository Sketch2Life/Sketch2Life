"""Which colour a ring takes so that it shows on the picture under it (FEAT-113 amendment 10).

An orange ring on an orange cat cannot be seen. The ring is drawn along the edge of the part, so the colours that matter are the
ones the picture has along that edge: the ring takes the colour of the six that differs most from the worst of them.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Final

Rgb = tuple[int, int, int]
RING_RGB: Final[dict[str, Rgb]] = {
    "orange": (242, 154, 31), "blue": (43, 125, 233), "green": (47, 168, 79),
    "pink": (232, 67, 147), "purple": (142, 68, 173), "red": (230, 57, 70),
}
_ORDER: Final = ("blue", "purple", "green", "pink", "red", "orange")  # the tie-break: the colours that rarely hide on a warm picture first
_SPREAD: Final = 0.8  # a colour within this share of the best score may be chosen when the best one is already used by another part


def _lab(rgb: Rgb) -> tuple[float, float, float]:
    def linear(channel: int) -> float:
        value = channel / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = (linear(channel) for channel in rgb)
    x, y, z = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047, 0.2126 * r + 0.7152 * g + 0.0722 * b, (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def _distance(a: Rgb, b: Rgb) -> float:
    la, lb = _lab(a), _lab(b)
    return sum((p - q) ** 2 for p, q in zip(la, lb)) ** 0.5


def scores(samples: Sequence[Rgb]) -> dict[str, float]:
    """How well each ring colour shows on the samples: its distance from the quarter of them it is closest to."""

    if not samples:
        return {name: 0.0 for name in RING_RGB}
    out = {}
    for name, rgb in RING_RGB.items():
        distances = sorted(_distance(rgb, sample) for sample in samples)
        out[name] = distances[max(0, len(distances) // 5 - 1)]
    return out


def best_ring_color(samples: Sequence[Rgb], avoid: Iterable[str] = ()) -> str:
    """The ring colour that shows best on the samples; prefers one no other part of the step already uses."""

    ranked = scores(samples)
    top = max(ranked.values())
    taken = set(avoid)
    free = [name for name in _ORDER if ranked[name] >= _SPREAD * top and name not in taken]
    pool = free or [name for name in _ORDER if ranked[name] >= _SPREAD * top]
    return max(pool, key=lambda name: ranked[name])


__all__ = ["RING_RGB", "best_ring_color", "scores"]
