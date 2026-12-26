"""How well the simulated wall agrees with the picture. Our own simulation, not a measured wall.

The wall outlines (the same ones the preview draws) are filled on a square grid around the lamp,
blurred by the penumbra, which grows with the distance from the lamp, and read as shadow where
more than half the light is blocked. That is compared with the picture's dark area inside the lit
circle, leaving out the lamp's own disc. Wall thickness and stray light are not modeled.
"""
from __future__ import annotations

import base64
import math

import numpy as np

from .image import gaussian_blur
from .optics import APOTHEM, penumbra

FIT_CELLS = 320
CELL_SAMPLES = 3  # samples per cell side for how much of a cell is covered; odd, so one of them is the cell's center
VIEW_HALF_FACTOR = 1.15  # the grid spans the same square as the page's wall view
BLUR_BANDS = 6  # the penumbra is applied at this many radii and blended between them
# A uniform ramp `width` wide has the slope of a Gaussian with sigma = width / sqrt(2 pi).
PENUMBRA_TO_SIGMA = 1 / math.sqrt(2 * math.pi)
SEEN_LEVEL = 0.5  # a wall point reads as shadow where more than half its light is blocked
BOTH_LIGHT, BOTH_DARK, LOST, EXTRA = 0, 1, 2, 3  # LOST: dark in the picture, lit on the wall
OUTSIDE = 4  # added to the code outside the scored area
DIAGONAL_SPACING = 1 / math.sqrt(2)

# Edge-length bands, in picture widths (the long side). From `tests/probe_fit.py bands` on the default
# lamp (2026-12-22): along the noise pictures the fit falls through 0.85 at an edge length of about
# 11 and through 0.70 at about 28. The test re-checks both on two of those pictures.
EDGE_BANDS = (
    (11.0, "Simple", "Simple outline: the shadow should keep its shape."),
    (28.0, "Detailed", "Detailed outline: small parts will soften. A smaller shadow or the 5 mm window keeps more."),
)
EDGE_LAST = ("Busy", "Busy outline: much of the fine detail will merge on the wall. A bolder, simpler picture works better.")


def wall_grid(frame_radius: float, cells: int = FIT_CELLS) -> tuple:
    """Cell centers (x left to right, y top to bottom, mm from the lamp) and the grid's half size."""
    half = VIEW_HALF_FACTOR * frame_radius
    centers = (np.arange(cells) + 0.5) / cells * 2 * half - half
    return centers, centers[::-1].copy(), half


def finer(centers: np.ndarray) -> np.ndarray:
    """The centers of CELL_SAMPLES equal parts of every cell along one axis."""
    step = (centers[1] - centers[0]) / CELL_SAMPLES
    return (centers[:, None] + step * (np.arange(CELL_SAMPLES) - CELL_SAMPLES // 2)).ravel()


def cell_share(samples: np.ndarray) -> np.ndarray:
    """How much of each cell is set (0 to 1), from samples taken on the `finer` axes."""
    rows, cols = (side // CELL_SAMPLES for side in samples.shape)
    return samples.reshape(rows, CELL_SAMPLES, cols, CELL_SAMPLES).mean(axis=(1, 3))


def fill_evenodd(loops: list, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Cells inside the loops by the even-odd rule, as [row, column] with row 0 at ys[0]."""
    filled = np.zeros((ys.size, xs.size), bool)
    if not loops:
        return filled
    starts = np.concatenate([np.asarray(loop, float) for loop in loops])
    ends = np.concatenate([np.roll(np.asarray(loop, float), -1, axis=0) for loop in loops])
    x0, y0, x1, y1 = starts[:, 0], starts[:, 1], ends[:, 0], ends[:, 1]
    for row, y in enumerate(ys):
        crossing = (y0 <= y) != (y1 <= y)
        if not crossing.any():
            continue
        a, b, c, d = x0[crossing], y0[crossing], x1[crossing], y1[crossing]
        at = np.sort(a + (y - b) * (c - a) / (d - b))
        filled[row] = np.searchsorted(at, xs) % 2 == 1
    return filled


def shadow_share(shadow: np.ndarray, xs: np.ndarray, ys: np.ndarray, base_radius: float, frame_radius: float,
                 emitter_size: float, apothem: float = APOTHEM) -> np.ndarray:
    """How much of the light each wall cell misses (0 to 1), once the light's size has blurred the sharp outlines."""
    cell = abs(xs[1] - xs[0])
    radius = np.hypot(*np.meshgrid(xs, ys))
    radii = np.linspace(base_radius, frame_radius, BLUR_BANDS)
    blurred = [gaussian_blur(shadow.astype(float), PENUMBRA_TO_SIGMA * penumbra(r, emitter_size, apothem) / cell) for r in radii]
    position = np.clip(np.interp(radius, radii, np.arange(BLUR_BANDS)), 0, BLUR_BANDS - 1)
    low = np.minimum(position.astype(int), BLUR_BANDS - 2)
    share = position - low
    stack = np.stack(blurred)
    rows, cols = np.indices(shadow.shape)
    return stack[low, rows, cols] * (1 - share) + stack[low + 1, rows, cols] * share


def seen_shadow(shadow: np.ndarray, xs: np.ndarray, ys: np.ndarray, base_radius: float, frame_radius: float,
                emitter_size: float, apothem: float = APOTHEM) -> np.ndarray:
    """Where the wall reads as shadow."""
    return shadow_share(shadow, xs, ys, base_radius, frame_radius, emitter_size, apothem) > SEEN_LEVEL


def share_bytes(share: np.ndarray) -> str:
    """Shares of 0 to 1 as one byte per cell: the page paints the wall from the grid the fit is scored on."""
    return base64.b64encode(np.round(np.clip(share, 0, 1) * 255).astype(np.uint8).tobytes()).decode("ascii")


def shadow_overlap(target: np.ndarray, seen: np.ndarray, scored: np.ndarray) -> float:
    """Overlap of the two shadows divided by their union, over the scored cells."""
    union = ((target | seen) & scored).sum()
    if union == 0:
        return 1.0
    return float(((target & seen) & scored).sum() / union)


def difference_codes(target: np.ndarray, seen: np.ndarray, scored: np.ndarray) -> np.ndarray:
    codes = np.where(target, np.where(seen, BOTH_DARK, LOST), np.where(seen, EXTRA, BOTH_LIGHT)).astype(np.uint8)
    return codes | np.where(scored, 0, OUTSIDE).astype(np.uint8)


def edge_length(mask: np.ndarray) -> float:
    """Length of the dark/light boundary in picture widths (the long side).

    Counted from crossings along four directions (Cauchy-Crofton), so a curve's length does not
    depend on how it is turned. The picture's own border is not an edge.
    """
    mask = np.asarray(mask, bool)
    across = np.count_nonzero(mask[:, 1:] != mask[:, :-1])
    down = np.count_nonzero(mask[1:, :] != mask[:-1, :])
    diagonals = np.count_nonzero(mask[1:, 1:] != mask[:-1, :-1]) + np.count_nonzero(mask[1:, :-1] != mask[:-1, 1:])
    pixels = math.pi / 8 * (across + down + diagonals * DIAGONAL_SPACING)
    return float(pixels / max(mask.shape))


def edge_advice(length: float) -> tuple:
    """(word, one plain sentence) for an edge length."""
    for limit, word, advice in EDGE_BANDS:
        if length < limit:
            return word, advice
    return EDGE_LAST


def fit_report(loops: list, picture_dark, frame_radius: float, base_radius: float, emitter_size: float,
               mask: np.ndarray, cells: int = FIT_CELLS, apothem: float = APOTHEM, lit=None) -> dict:
    """`picture_dark(x, y)` says where the picture is dark, at wall points around the lamp.

    `lit(x, y)` is the lit area (the circle of `frame_radius` if None); `frame_radius` also sets the
    grid's span and the blur's outer band, so for another lit area pass its farthest reach.
    """
    xs, ys, half = wall_grid(frame_radius, cells)
    gx, gy = np.meshgrid(xs, ys)
    radius = np.hypot(gx, gy)
    inside = radius <= frame_radius if lit is None else np.asarray(lit(gx, gy), bool)
    scored = inside & (radius > base_radius)
    fine_xs, fine_ys = finer(xs), finer(ys)
    dark = np.asarray(picture_dark(*np.meshgrid(fine_xs, fine_ys)), bool)
    target = dark[CELL_SAMPLES // 2::CELL_SAMPLES, CELL_SAMPLES // 2::CELL_SAMPLES]
    share = shadow_share(cell_share(fill_evenodd(loops, fine_xs, fine_ys)), xs, ys, base_radius, frame_radius, emitter_size, apothem)
    seen = share > SEEN_LEVEL
    length = edge_length(mask)
    word, advice = edge_advice(length)
    return {
        "score": round(shadow_overlap(target, seen, scored), 3),
        "edge_length": round(length, 1), "edge_word": word, "edge_advice": advice,
        "cells": cells, "half_mm": round(half, 1),
        "codes": base64.b64encode(difference_codes(target, seen, scored).tobytes()).decode("ascii"),
        "light": share_bytes(1 - share), "picture": share_bytes(cell_share(dark)),
    }
