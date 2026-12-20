"""Two bones' feathered edges that meet leave no see-through line between them."""

from __future__ import annotations

import numpy as np
from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.rig_skin import _without_seams


def test_a_dip_where_two_half_layers_meet_is_closed() -> None:
    size = (20, 20)
    canvas = Image.new("RGBA", size, (200, 150, 20, 255))
    pixels = np.asarray(canvas).copy()
    pixels[:, 10, 3] = 191  # two layers half there each, laid over one another: 1 - 0.5 * 0.5
    seam = Image.fromarray(pixels, "RGBA")
    cover = np.ones((20, 20), np.float32)  # the layers' own alphas add up to a whole
    cover[:, 10] = 1.0
    colour = np.zeros((20, 20, 3), np.float32)

    closed = np.asarray(_without_seams(seam, cover, colour))

    assert (closed[:, 10, 3] == 255).all()
    assert (closed[:, 10, :3] == (200, 150, 20)).all()  # colour of what was laid stays


def test_nothing_is_added_outside_the_figure() -> None:
    canvas = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    out = _without_seams(canvas, np.zeros((10, 10), np.float32), np.zeros((10, 10, 3), np.float32))

    assert out is canvas
