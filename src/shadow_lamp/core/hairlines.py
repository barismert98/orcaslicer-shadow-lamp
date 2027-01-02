"""Lines of the picture so fine that the smoothing before the tracing takes them away, so that no wall ever sees them.

Smoothing removes the spikes a noisy photo leaves. It also removes a dark line of about 1 mm on the wall,
and the reader has to be told.
"""
from __future__ import annotations

import numpy as np

EDGE_BAND_MM = 3.0  # smoothing moves an outline by up to about this much; what lies this near a kept shape is its edge
MAX_PIXELS = 30_000  # more than this is grain, not lines
NEIGHBORS = [(row, col) for row in (-1, 0, 1) for col in (-1, 0, 1) if row or col]


def _widened(mask: np.ndarray, pixels: int) -> np.ndarray:
    wide = mask.copy()
    for _ in range(pixels):
        grown = wide.copy()
        grown[1:] |= wide[:-1]
        grown[:-1] |= wide[1:]
        grown[:, 1:] |= wide[:, :-1]
        grown[:, :-1] |= wide[:, 1:]
        wide = grown
    return wide


def _pieces(mask: np.ndarray) -> list:
    """The connected pieces, each a list of (row, column)."""
    left, pieces = set(zip(*(axis.tolist() for axis in np.nonzero(mask)))), []
    while left:
        piece, at = [left.pop()], 0
        while at < len(piece):
            row, col = piece[at]
            at += 1
            for near in ((row + down, col + right) for down, right in NEIGHBORS):
                if near in left:
                    left.remove(near)
                    piece.append(near)
        pieces.append(piece)
    return pieces


def vanished_lines(darkness: np.ndarray, kept: np.ndarray, level: float, pixel_mm: float, lit, lamp_at: tuple = (0.0, 0.0)) -> list:
    """((x, y) of the middle, length in mm) on the room wall of every dark piece that smoothing took away.

    `kept` is the dark area after smoothing; `lit(x, y)` says where the wall shows the picture, seen from the lamp.
    """
    lost = (darkness > level) & ~_widened(kept, int(np.ceil(EDGE_BAND_MM / pixel_mm)))
    rows, cols = np.nonzero(lost)
    height, width = darkness.shape
    seen = lit((cols - (width - 1) / 2) * pixel_mm - lamp_at[0], ((height - 1) / 2 - rows) * pixel_mm - lamp_at[1])
    lost[rows[~seen], cols[~seen]] = False
    if lost.sum() > MAX_PIXELS:
        return []
    found = []
    for piece in _pieces(lost):
        spots = np.array(piece)
        low, high = spots.min(axis=0), spots.max(axis=0)
        row, col = (low + high) / 2
        middle = ((col - (width - 1) / 2) * pixel_mm - lamp_at[0], ((height - 1) / 2 - row) * pixel_mm - lamp_at[1])
        found.append((middle, float(np.hypot(*(high - low))) * pixel_mm))
    return found
