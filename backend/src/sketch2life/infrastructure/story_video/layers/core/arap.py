# Copyright (c) Meta Platforms, Inc. and affiliates.
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.
#
# Ported from facebookresearch/AnimatedDrawings, animated_drawings/model/arap.py (MIT; the
# licence text is in THIRD_PARTY.md beside this file). Changes from the original: numpy only
# (no scipy): the normal equations are built and solved densely once, when the mesh is set
# up, so a pose is a few small matrix products; pins are given as weights on mesh vertices.
"""As-rigid-as-possible shape manipulation of a 2D triangle mesh.

Takeo Igarashi and Yuki Igarashi, "Implementing As-Rigid-As-Possible Shape Manipulation and
Surface Flattening", Journal of Graphics, GPU, and Game Tools 14(1), 2009.

Given the mesh and where its pins go, each vertex is placed so that every edge keeps its length
as well as it can: first with rotation and scale free, then with the rotation each edge took in
that first solve and its own length.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

import numpy as np

Pin = tuple[Sequence[int], Sequence[float]]  # mesh vertices and their weights (they sum to 1)

_W = 1000.0  # how strongly a pin holds, as in the original


class ARAP:
    def __init__(self, vertices: np.ndarray, triangles: np.ndarray, pins: Sequence[Pin]) -> None:
        """``vertices`` [N, 2], ``triangles`` [T, 3] (vertex ids), ``pins``: each the vertices
        whose weighted sum is where the pin is (barycentric weights in its triangle)."""

        vertices = np.asarray(vertices, np.float64)
        count = len(vertices)
        pairs: set[tuple[int, int]] = set()
        neighbours: dict[int, set[int]] = defaultdict(set)
        for v0, v1, v2 in np.asarray(triangles, np.int64).tolist():
            for a, b in ((v0, v1), (v1, v2), (v2, v0)):
                pairs.add((min(a, b), max(a, b)))
            neighbours[v0] |= {v1, v2}
            neighbours[v1] |= {v2, v0}
            neighbours[v2] |= {v0, v1}
        edges = sorted(pairs)
        self.edges = np.array(edges, np.int64).reshape(-1, 2)
        self.edge_vectors = vertices[self.edges[:, 1]] - vertices[self.edges[:, 0]]
        self.pin_count = len(pins)

        # First solve (rotation and scale free): normal matrix of every edge's rows and the
        # pins', and the rows that read each edge's rotation off the solution.
        first = np.zeros((2 * count, 2 * count))
        rotation_rows: list[tuple[np.ndarray, np.ndarray]] = []
        for (vi, vj), (ex, ey) in zip(edges, self.edge_vectors.tolist(), strict=True):
            around = [vi, vj, *sorted(neighbours[vi] & neighbours[vj])]
            origin = vertices[vi]
            rows: list[tuple[float, float]] = []
            for v in around[1:]:
                dx, dy = vertices[v] - origin
                rows.extend(((dx, dy), (dy, -dx)))
            g_k = np.array(rows)
            g_star = np.linalg.inv(g_k.T @ g_k) @ g_k.T
            n = len(around)
            to_edges = np.hstack([np.tile(-np.identity(2), (n - 1, 1)), np.identity(2 * (n - 1))])
            g = g_star @ to_edges  # (2, 2n): the edge's rotation from its vertices
            h = np.array([[ex, ey], [ey, -ex]]) @ g
            block = -h
            block[:, 0:2] -= np.identity(2)
            block[:, 2:4] += np.identity(2)
            columns = np.array([[2 * v, 2 * v + 1] for v in around]).ravel()
            first[np.ix_(columns, columns)] += block.T @ block
            rotation_rows.append((columns, g))

        pin_first = np.zeros((2 * count, 2 * self.pin_count))
        second = np.zeros((count, count))
        pin_second = np.zeros((count, self.pin_count))
        for index, (ids, weights) in enumerate(pins):
            ids_a = np.asarray(ids, np.int64)
            row = _W * np.asarray(weights, np.float64)
            for axis in (0, 1):
                columns = 2 * ids_a + axis
                first[np.ix_(columns, columns)] += np.outer(row, row)
                pin_first[columns, 2 * index + axis] += _W * row
            second[np.ix_(ids_a, ids_a)] += np.outer(row, row)
            pin_second[ids_a, index] += row
        for vi, vj in edges:
            second[vi, vi] += 1
            second[vj, vj] += 1
            second[vi, vj] -= 1
            second[vj, vi] -= 1
        first += 1e-8 * np.identity(2 * count)
        second += 1e-8 * np.identity(count)

        # Everything that does not change with the pins is worked out once.
        solved = np.linalg.solve(first, pin_first)  # vertices of the first solve, per pin
        self._turns = np.zeros((2 * len(edges), 2 * self.pin_count))
        for k, (columns, g) in enumerate(rotation_rows):
            self._turns[2 * k:2 * k + 2] = g @ solved[columns]
        inverse = np.linalg.inv(second)
        self._from_edges = inverse
        self._from_pins = inverse @ pin_second

    def solve(self, pins: np.ndarray) -> np.ndarray:
        """Where every vertex goes when the pins go to ``pins`` [P, 2] (in their given order)."""

        flat = np.asarray(pins, np.float64).reshape(-1)
        turns = self._turns @ flat
        c, s = turns[0::2], turns[1::2]
        scale = 1.0 / np.maximum(np.hypot(c, s), 1e-12)
        c, s = c * scale, s * scale
        ex, ey = self.edge_vectors[:, 0], self.edge_vectors[:, 1]
        turned = np.stack([c * ex + s * ey, -s * ex + c * ey], axis=1)
        count = len(self._from_edges)
        out = np.empty((count, 2))
        for axis in (0, 1):
            pull = (np.bincount(self.edges[:, 1], turned[:, axis], count)
                    - np.bincount(self.edges[:, 0], turned[:, axis], count))
            out[:, axis] = self._from_edges @ pull + self._from_pins @ (_W * pins[:, axis])
        return out
