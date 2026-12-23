"""A bird that does not peck in a scene does not stand behind the heap of food before it."""

from __future__ import annotations

from types import SimpleNamespace

from PIL import Image

from sketch2life.infrastructure.story_video.layers.scene.route import _clear_of_heaps


def _heap() -> SimpleNamespace:
    art = Image.new("RGBA", (200, 100), (0, 0, 0, 0))
    art.paste((200, 160, 40, 255), (0, 0, 200, 100))
    return SimpleNamespace(
        picture=art, corner=(400, 300), anchored=False, eaten=((-1.0, 1.0),),
    )


def _setting(gestures: tuple, things: tuple) -> SimpleNamespace:
    return SimpleNamespace(gestures=gestures, things=things, shift=lambda share: 0)


def _renderer() -> SimpleNamespace:
    return SimpleNamespace(size=(1000, 600))


def test_a_bird_over_the_heap_steps_clear_when_it_does_not_peck() -> None:
    setting = _setting((), (_heap(),))
    x = _clear_of_heaps(_renderer(), setting, 0.5, 0.1, 0.1)  # type: ignore[arg-type]
    assert x <= 0.4 - 0.1 + 1e-6 or x >= 0.6 + 0.1 - 1e-6


def test_a_bird_that_pecks_stays_where_its_beak_comes_down() -> None:
    setting = _setting(((0, 500, "peck"),), (_heap(),))
    assert _clear_of_heaps(_renderer(), setting, 0.5, 0.1, 0.1) == 0.5  # type: ignore[arg-type]


def test_a_bird_clear_of_the_heap_does_not_move() -> None:
    setting = _setting((), (_heap(),))
    assert _clear_of_heaps(_renderer(), setting, 0.9, 0.05, 0.05) == 0.9  # type: ignore[arg-type]
