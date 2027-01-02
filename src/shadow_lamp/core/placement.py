"""Where the lamp goes in the picture: its own dark spot should land on a dark area near the middle."""
from __future__ import annotations

import numpy as np

COARSE_MM = 2.0
CENTER_PULL = 0.3  # how strongly a spot near the middle is preferred
CLEAR_CROP = 0.01  # a spot counts as clear only if it pushes at most this share of the picture's dark out of the light
CROP_COST = 8.0  # losing an eighth of the subject at the rim is as bad as a fully lit lamp spot


def _coarse(mask: np.ndarray, pixel_mm: float) -> tuple:
    factor = max(1, int(round(COARSE_MM / pixel_mm)))
    rows, cols = (mask.shape[0] // factor) * factor, (mask.shape[1] // factor) * factor
    blocks = mask[:rows, :cols].reshape(rows // factor, factor, cols // factor, factor).mean(axis=(1, 3))
    return blocks, factor * pixel_mm


def _disc_mean(grid: np.ndarray, radius_cells: int) -> np.ndarray:
    """Mean of grid over a disc around every cell (cells outside the image count as light)."""
    padded = np.pad(grid, radius_cells)
    total = np.zeros_like(grid)
    count = 0
    for dy in range(-radius_cells, radius_cells + 1):
        for dx in range(-radius_cells, radius_cells + 1):
            if dx * dx + dy * dy <= radius_cells * radius_cells:
                total += padded[radius_cells + dy: radius_cells + dy + grid.shape[0], radius_cells + dx: radius_cells + dx + grid.shape[1]]
                count += 1
    return total / count


def _cropped_share(grid: np.ndarray, radius_cells: float) -> np.ndarray:
    """For a lamp at every cell: the share of the picture's dark that falls outside a circle around it."""
    rows, cols = grid.shape
    reach_y, reach_x = np.ogrid[-(rows - 1):rows, -(cols - 1):cols]
    disc = (np.hypot(reach_x, reach_y) <= radius_cells).astype(float)
    shape = (3 * rows, 3 * cols)
    kept = np.fft.irfft2(np.fft.rfft2(grid, shape) * np.fft.rfft2(disc, shape), shape)
    total = float(grid.sum())
    if total == 0:
        return np.zeros_like(grid)
    return np.clip(1.0 - kept[rows - 1:2 * rows - 1, cols - 1:2 * cols - 1] / total, 0.0, 1.0)


def suggest_center(mask: np.ndarray, pixel_mm: float, radius: float, max_shift: float | None = None,
                   lit_radius: float | None = None) -> tuple:
    """(x, y) in mm, image centered, y up: the darkest disc-sized spot, leaning toward the middle.

    `max_shift` keeps the spot within that distance of the middle. `lit_radius` is the lit circle that moves
    with the lamp: spots that would push the picture's dark parts out of it lose.
    """
    grid, cell_mm = _coarse(mask.astype(float), pixel_mm)
    darkness = _disc_mean(grid, max(1, int(round(radius / cell_mm))))
    rows, cols = np.indices(grid.shape)
    x = (cols - (grid.shape[1] - 1) / 2) * cell_mm
    y = ((grid.shape[0] - 1) / 2 - rows) * cell_mm
    half = max(grid.shape) * cell_mm / 2
    score = darkness - CENTER_PULL * np.hypot(x, y) / half
    if lit_radius is not None:
        score = score - CROP_COST * _cropped_share(grid, lit_radius / cell_mm)
    if max_shift is not None:
        score = np.where(np.hypot(x, y) <= max_shift, score, -np.inf)
    row, col = np.unravel_index(int(np.argmax(score)), score.shape)
    return float(x[row, col]), float(y[row, col])


def outline_pixels(mask: np.ndarray) -> np.ndarray:
    """How many of each pixel's left and upper borders are an edge between dark and light."""
    edges = np.zeros(mask.shape)
    edges[:, 1:] += mask[:, 1:] != mask[:, :-1]
    edges[1:] += mask[1:] != mask[:-1]
    return edges


def hidden_outline(mask: np.ndarray, pixel_mm: float, center: tuple, radius: float) -> float:
    """The share of the picture's outline behind a lamp of `radius` at `center`: it never reaches the wall."""
    rows, cols = np.nonzero(outline_pixels(mask))
    if not rows.size:
        return 0.0
    x = (cols - (mask.shape[1] - 1) / 2) * pixel_mm
    y = ((mask.shape[0] - 1) / 2 - rows) * pixel_mm
    return float((np.hypot(x - center[0], y - center[1]) <= radius).mean())


def outside_light(mask: np.ndarray, pixel_mm: float, center: tuple, lit_radius: float) -> float:
    """The share of the picture's dark that a lamp at `center` leaves outside its lit circle."""
    rows, cols = np.nonzero(mask)
    if not rows.size:
        return 0.0
    x = (cols - (mask.shape[1] - 1) / 2) * pixel_mm
    y = ((mask.shape[0] - 1) / 2 - rows) * pixel_mm
    return float((np.hypot(x - center[0], y - center[1]) > lit_radius).mean())


def clear_spot(mask: np.ndarray, pixel_mm: float, radius: float, lit_radius: float) -> tuple:
    """(x, y) of the spot that hides the least outline while the lit circle still holds the picture; ties go to the middle.

    Some pictures fit the lit circle nowhere. Then it is the spot that loses the least, to the dark around
    the circle and behind the lamp together; `outside_light` tells how much.
    """
    grid, cell_mm = _coarse(mask.astype(float), pixel_mm)
    edges, _ = _coarse(outline_pixels(mask), pixel_mm)
    lamp_cells = max(1, int(round(radius / cell_mm)))
    hidden = _disc_mean(edges, lamp_cells) / max(float(edges.mean()), 1e-9)
    rows, cols = np.indices(grid.shape)
    x = (cols - (grid.shape[1] - 1) / 2) * cell_mm
    y = ((grid.shape[0] - 1) / 2 - rows) * cell_mm
    away = np.hypot(x, y) / (max(grid.shape) * cell_mm)
    cropped = _cropped_share(grid, lit_radius / cell_mm)
    if cropped.min() <= CLEAR_CROP:
        cost = np.where(cropped <= CLEAR_CROP, hidden + CENTER_PULL * away, np.inf)
    else:
        hidden_share = hidden * np.pi * lamp_cells ** 2 / grid.size
        cost = cropped + hidden_share
    row, col = np.unravel_index(int(np.argmin(cost)), cost.shape)
    return float(x[row, col]), float(y[row, col])


def dark_share(mask: np.ndarray, pixel_mm: float, center: tuple, radius: float) -> float:
    rows, cols = np.indices(mask.shape)
    x = (cols - (mask.shape[1] - 1) / 2) * pixel_mm
    y = ((mask.shape[0] - 1) / 2 - rows) * pixel_mm
    inside = np.hypot(x - center[0], y - center[1]) <= radius
    return float(mask[inside].mean()) if inside.any() else 0.0


def clamp_center(center: tuple, half_size: tuple, margin: float) -> tuple:
    """Keep the lamp inside the picture, `margin` from its edges."""
    limit_x, limit_y = max(0.0, half_size[0] - margin), max(0.0, half_size[1] - margin)
    return float(np.clip(center[0], -limit_x, limit_x)), float(np.clip(center[1], -limit_y, limit_y))
