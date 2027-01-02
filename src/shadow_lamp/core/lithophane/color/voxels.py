"""The closed surface of filled boxes on a grid, made without any boolean cut.

Cutting and joining solids whose walls coincide leaves triangles without an area, and boxes that meet
at a bare corner share an edge between four faces. Here every vertex is a grid point, every triangle
has two corners on one grid line and the third on the next, and `separated` keeps bare corners from
occurring, so neither fault can arise.

Arrays are indexed [level, row, column], which is z, y, x, all rising.
"""
from __future__ import annotations

from collections import namedtuple

import numpy as np

LEVEL, ROW, COLUMN = 0, 1, 2

# Faces across `normal` are joined into runs along `along` and stay one box wide along `side`.
# `turn` is the sign of (along x side) . normal in x, y, z. No run goes along COLUMN, so every edge in
# that direction is one box long and never needs dividing.
Family = namedtuple("Family", "normal along side turn")
FAMILIES = (Family(LEVEL, ROW, COLUMN, -1), Family(ROW, LEVEL, COLUMN, 1), Family(COLUMN, ROW, LEVEL, 1))

# Per face: its lowest corner and its run. Per run: its first and last corner, and which way it faces.
Runs = namedtuple("Runs", "faces run_of first stop facing step side_step along")


def separated(counts: np.ndarray) -> np.ndarray:
    """Layer counts per cell with a narrow strip added between neighbors: (2 rows - 1, 2 columns - 1).

    A strip is as high as the lower of its two cells and a crossing as the lowest of its four. So
    equal cells stay joined, a step moves into the higher cell, and cells that met at a corner only
    now have a gap. Around every grid point the filled boxes then form one piece and so do the
    empty ones, also with several bands on top of each other.
    """
    rows, columns = counts.shape
    fine = np.empty((2 * rows - 1, 2 * columns - 1), dtype=counts.dtype)
    fine[::2, ::2] = counts
    fine[1::2, ::2] = np.minimum(counts[:-1], counts[1:])
    fine[:, 1::2] = np.minimum(fine[:, :-1:2], fine[:, 2::2])
    return fine


def surface(filled: np.ndarray) -> tuple:
    """(grid points as rows of level, row, column; triangles facing outward) around the filled boxes."""
    lattice = tuple(size + 1 for size in filled.shape)
    points = np.arange(int(np.prod(lattice))).reshape(lattice)
    steps = (lattice[ROW] * lattice[COLUMN], lattice[COLUMN], 1)
    every_run = [_runs(filled, family, points, steps) for family in FAMILIES]
    # Where any run ends, all faces along that grid line are divided, so neighbors share their corners.
    needed = np.zeros(points.size, dtype=bool)
    for runs in every_run:
        for corner in (runs.first, runs.stop):
            needed[corner] = needed[corner + runs.side_step] = True
    triangles = np.concatenate([_triangles(runs, needed, points) for runs in every_run])
    used, renumbered = np.unique(triangles, return_inverse=True)
    return np.stack(np.unravel_index(used, lattice), axis=1), renumbered.reshape(-1, 3)


def _facing(filled: np.ndarray, normal: int) -> np.ndarray:
    """Per grid point, the face that starts there: 1 when it faces up the axis, -1 down, 0 for none."""
    padded = np.pad(filled.astype(np.int8), 1)
    after = padded[1:, 1:, 1:]
    before = padded[tuple(slice(None, -1) if axis == normal else slice(1, None) for axis in range(filled.ndim))]
    return before - after


def _runs(filled: np.ndarray, family: Family, points: np.ndarray, steps: tuple) -> Runs:
    facing = np.moveaxis(_facing(filled, family.normal), family.along, -1)
    corners = np.moveaxis(points, family.along, -1)
    previous, following = np.zeros_like(facing), np.zeros_like(facing)
    previous[..., 1:], following[..., :-1] = facing[..., :-1], facing[..., 1:]
    present = facing != 0
    starts, ends = present & (facing != previous), present & (facing != following)
    step = steps[family.along]
    return Runs(
        faces=corners[present], run_of=np.cumsum(starts[present]) - 1, first=corners[starts], stop=corners[ends] + step,
        facing=facing[starts] * family.turn, step=step, side_step=steps[family.side], along=family.along,
    )


def _triangles(runs: Runs, needed: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Each run is a rectangle cut along its diagonal; both halves are fans over the needed points of one side."""
    next_needed = _first_needed_from(needed, points, runs.along)

    def fan(side_corners: np.ndarray, tips: np.ndarray) -> tuple:
        divided = needed[side_corners]
        starts, run_of = side_corners[divided], runs.run_of[divided]
        return starts, next_needed[starts + runs.step], tips[run_of], runs.facing[run_of] > 0

    start, end, tip, ahead = fan(runs.faces, runs.first + runs.side_step)
    near = _turned(np.stack([start, end, tip], axis=1), ahead)
    start, end, tip, ahead = fan(runs.faces + runs.side_step, runs.stop)
    far = _turned(np.stack([end, start, tip], axis=1), ahead)
    return np.concatenate([near, far])


def _first_needed_from(needed: np.ndarray, points: np.ndarray, along: int) -> np.ndarray:
    """Per grid point, the first needed one from there on along the axis, itself included."""
    line = np.moveaxis(np.where(needed.reshape(points.shape), points, points.size), along, -1)
    found = np.minimum.accumulate(line[..., ::-1], axis=-1)[..., ::-1]
    return np.moveaxis(found, -1, along).reshape(-1)


def _turned(triangles: np.ndarray, ahead: np.ndarray) -> np.ndarray:
    return np.where(ahead[:, None], triangles, triangles[:, ::-1])
