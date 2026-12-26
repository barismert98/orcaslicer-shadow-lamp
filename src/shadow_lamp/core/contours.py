"""Marching squares: closed outlines of the dark area, in millimeters.

x points right and y up, with the origin at the image center. The field is padded with light
cells, so every outline closes, even where the dark area touches the image border.
"""
from __future__ import annotations

import numpy as np

TOP, RIGHT, BOTTOM, LEFT = range(4)
# Corner bits: top-left 8, top-right 4, bottom-right 2, bottom-left 1.
SEGMENTS = {
    1: [(LEFT, BOTTOM)], 2: [(BOTTOM, RIGHT)], 3: [(LEFT, RIGHT)], 4: [(TOP, RIGHT)],
    6: [(TOP, BOTTOM)], 7: [(TOP, LEFT)], 8: [(TOP, LEFT)], 9: [(TOP, BOTTOM)],
    11: [(TOP, RIGHT)], 12: [(LEFT, RIGHT)], 13: [(RIGHT, BOTTOM)], 14: [(LEFT, BOTTOM)],
}
# Saddles: which corners the outline cuts off depends on whether the cell center is dark.
SADDLES = {
    5: {True: [(TOP, LEFT), (RIGHT, BOTTOM)], False: [(TOP, RIGHT), (LEFT, BOTTOM)]},
    10: {True: [(TOP, RIGHT), (LEFT, BOTTOM)], False: [(TOP, LEFT), (RIGHT, BOTTOM)]},
}


def _crossing(v0: float, v1: float, level: float) -> float:
    return (level - v0) / (v1 - v0)


def _edge(field, level, row, col, side, width):
    """A key shared by the two cells on this grid edge, and the crossing point as (row, col)."""
    if side == TOP:
        return (row * width + col) * 2, (row, col + _crossing(field[row, col], field[row, col + 1], level))
    if side == BOTTOM:
        return ((row + 1) * width + col) * 2, (row + 1, col + _crossing(field[row + 1, col], field[row + 1, col + 1], level))
    if side == LEFT:
        return (row * width + col) * 2 + 1, (row + _crossing(field[row, col], field[row + 1, col], level), col)
    return (row * width + col + 1) * 2 + 1, (row + _crossing(field[row, col + 1], field[row + 1, col + 1], level), col + 1)


def _cell_cases(field: np.ndarray, level: float) -> np.ndarray:
    inside = (field > level).astype(np.int8)
    return inside[:-1, :-1] * 8 + inside[:-1, 1:] * 4 + inside[1:, 1:] * 2 + inside[1:, :-1]


def _links(field: np.ndarray, level: float) -> tuple:
    width = field.shape[1]
    cases = _cell_cases(field, level)
    neighbors: dict = {}
    points: dict = {}
    for row, col in zip(*np.nonzero((cases != 0) & (cases != 15))):
        case = int(cases[row, col])
        if case in SADDLES:
            center_dark = field[row:row + 2, col:col + 2].mean() > level
            pairs = SADDLES[case][bool(center_dark)]
        else:
            pairs = SEGMENTS[case]
        for first, second in pairs:
            key_a, point_a = _edge(field, level, row, col, first, width)
            key_b, point_b = _edge(field, level, row, col, second, width)
            points[key_a], points[key_b] = point_a, point_b
            neighbors.setdefault(key_a, []).append(key_b)
            neighbors.setdefault(key_b, []).append(key_a)
    return neighbors, points


def _walk_loops(neighbors: dict) -> list:
    """Every crossing point has exactly two neighbors, so the links form closed loops."""
    loops, seen = [], set()
    for start in neighbors:
        if start in seen:
            continue
        loop, previous, current = [start], None, start
        seen.add(start)
        while True:
            options = neighbors[current]
            following = options[1] if options[0] == previous else options[0]
            if following in seen:
                break
            loop.append(following)
            seen.add(following)
            previous, current = current, following
        if len(loop) >= 3:
            loops.append(loop)
    return loops


def trace(field: np.ndarray, level: float, pixel_mm: float) -> list:
    """Closed outlines of field > level, each an (N, 2) array in mm."""
    padded = np.pad(np.asarray(field, dtype=float), 1, constant_values=min(0.0, level - 1.0))
    neighbors, points = _links(padded, level)
    rows, cols = field.shape
    center_row, center_col = (rows - 1) / 2 + 1, (cols - 1) / 2 + 1
    outlines = []
    for loop in _walk_loops(neighbors):
        grid = np.array([points[key] for key in loop])
        outlines.append(np.column_stack(((grid[:, 1] - center_col) * pixel_mm, (center_row - grid[:, 0]) * pixel_mm)))
    return outlines


def polygon_area(outline: np.ndarray) -> float:
    x, y = outline[:, 0], outline[:, 1]
    return float(abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2)
