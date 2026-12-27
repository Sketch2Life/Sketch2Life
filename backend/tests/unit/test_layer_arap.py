"""The as-rigid-as-possible solver (``core.arap``) and the mesh the elephant is bent on."""

from __future__ import annotations

import math

import numpy as np

from sketch2life.infrastructure.story_video.layers.core.arap import ARAP
from sketch2life.infrastructure.story_video.layers.families.quadruped import auto_quadruped


def _strip(columns: int = 20, rows: int = 4) -> tuple[np.ndarray, np.ndarray]:
    xs, ys = np.meshgrid(np.arange(columns), np.arange(rows))
    vertices = np.stack([xs.ravel(), ys.ravel()], axis=1).astype(float)
    triangles = []
    for j in range(rows - 1):
        for i in range(columns - 1):
            a, b = j * columns + i, j * columns + i + 1
            c, d = (j + 1) * columns + i + 1, (j + 1) * columns + i
            triangles += [(a, b, c), (a, c, d)]
    return vertices, np.array(triangles)


def test_pins_left_where_they_were_leave_the_mesh_as_it_was() -> None:
    vertices, triangles = _strip()
    ends = [0, 19, 60, 79]
    solver = ARAP(vertices, triangles, [([v], [1.0]) for v in ends])
    assert np.abs(solver.solve(vertices[ends]) - vertices).max() < 0.01


def test_a_bent_strip_keeps_its_edges_near_their_length() -> None:
    vertices, triangles = _strip()
    ends = [0, 19, 60, 79]
    solver = ARAP(vertices, triangles, [([v], [1.0]) for v in ends])
    c, s = math.cos(math.pi / 2), math.sin(math.pi / 2)
    pins = vertices[ends].copy()
    pins[[1, 3]] = (pins[[1, 3]] - [10, 0]) @ np.array([[c, s], [-s, c]]) + [10, 0]
    placed = solver.solve(pins)
    lengths = np.hypot(*np.diff(placed[:20], axis=0).T)
    assert lengths.min() > 0.7 and lengths.max() < 1.3


def test_the_mesh_never_joins_two_parts_a_gap_keeps_apart() -> None:
    solid = np.zeros((40, 40), bool)
    solid[:, 5:15] = True  # two legs, a gap of four pixels between them, inside one square
    solid[:, 19:30] = True
    mesh = auto_quadruped._grid_mesh(solid, 20)
    left = set(np.unique(mesh.pixel_quad[:, 5:15]).tolist())
    right = set(np.unique(mesh.pixel_quad[:, 19:30]).tolist())
    assert not left & right
    corners_left = set(mesh.triangles[np.isin(mesh.quad, list(left))].ravel().tolist())
    corners_right = set(mesh.triangles[np.isin(mesh.quad, list(right))].ravel().tolist())
    assert not corners_left & corners_right
