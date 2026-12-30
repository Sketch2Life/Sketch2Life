"""Small things put right where they are drawn: the steam, the pot, the crow, the trunk."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core import woodwork
from sketch2life.infrastructure.story_video.layers.core.picture_library import reading_as
from sketch2life.infrastructure.story_video.layers.families.bird import auto_bird
from sketch2life.infrastructure.story_video.layers.families.vehicle.vessel import funnel_mouth
from sketch2life.infrastructure.story_video.layers.families.walker import journey
from sketch2life.infrastructure.story_video.layers.scene.making import _same_stance

_INK = (60, 60, 60, 255)


def test_steam_comes_from_the_top_of_the_funnel() -> None:
    body = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    draw = ImageDraw.Draw(body)
    draw.rectangle((20, 100, 180, 180), fill=_INK)
    draw.rectangle((40, 40, 60, 100), fill=_INK)
    x, y = funnel_mouth(body, (10, 5), (52.0, 95.0))  # the joint lies deep in the funnel
    assert x == pytest.approx(60, abs=1.5)
    assert 45 <= y < 60


def test_a_pot_stands_on_a_table_and_its_opening_stays_free() -> None:
    pot = Image.new("RGBA", (200, 160), (200, 40, 40, 255))
    with reading_as("chef"):
        made = woodwork.pot_on_table(pot)
    assert made is not None
    whole, before, corner = made
    assert whole.height > pot.height
    inside = (corner[0] + 100, corner[1] + 15)
    assert whole.getpixel(inside)[3] == 255  # type: ignore[index]
    assert before.getpixel(inside)[3] == 0  # type: ignore[index]


def test_a_crow_draws_breath_first_and_then_stretches_up() -> None:
    call = [auto_bird._crowing(i / 24) for i in range(round(24 * auto_bird._CROW_SECONDS))]
    assert min(call) < -0.3
    assert max(call) > 0.9
    assert call.index(min(call)) < call.index(max(call))


def test_a_raised_trunk_does_not_change_the_size_of_the_body() -> None:
    def elephant(up: int, scale: float) -> Image.Image:
        image = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((60, 100, 240, 220), fill=_INK)
        for x in (70, 210):
            draw.rectangle((x, 220, x + 20, 280), fill=_INK)
        draw.rectangle((40, up, 60, 150), fill=_INK)
        return image.resize((round(300 * scale), round(300 * scale)))

    stand = elephant(100, 1.0)
    assert _same_stance(elephant(10, 0.9), stand).width == pytest.approx(300, abs=6)


def _held_at(monkeypatch: pytest.MonkeyPatch, aside: float, low_end: int) -> int:
    """How far the held branch's bark lies over the trunk's own end, in pixels."""

    layer = Image.new("RGBA", (journey.W, journey.H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).rectangle((500, 200, 900, 600), fill=_INK)
    branch = Image.new("RGBA", (200, 12), (230, 120, 60, 255))
    monkeypatch.setattr(journey.company, "trunk_tip", lambda _layer: (490, 210))
    monkeypatch.setattr(journey.company, "trunk_end", lambda *_args: (480, low_end))
    walker = SimpleNamespace(_carried=(branch, 300, 590, -100, aside))
    with reading_as("elephant"):
        journey.WalkStory._hold_up(walker, Image.new("RGBA", layer.size), layer)  # type: ignore[arg-type]
    rows = [y for y in range(journey.H) if layer.getpixel((484, y))[:3] == (230, 120, 60)]  # type: ignore[index]
    return min(rows)


def test_a_branch_is_at_the_tip_as_soon_as_the_trunk_is_drawn_raised(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    early = next(a / 100 for a in range(12, 50) if journey.trunk_height(a / 100) > 0.36)
    raised = _held_at(monkeypatch, early, 330)
    hanging = _held_at(monkeypatch, early, 590)
    assert raised < 300 < hanging
