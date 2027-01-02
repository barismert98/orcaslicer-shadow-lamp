"""From the page's pixels to a darkness field: 1 is shadow, 0 is light."""
from __future__ import annotations

import numpy as np

HISTOGRAM_BINS = 256
OPAQUE = 0.5
MIN_DARK_SHARE, MAX_DARK_SHARE = 0.01, 0.99
NOTHING_DARK = "The image has almost nothing dark to cast a shadow. In step 1, move \"What counts as dark\", or swap light and shadow."
ALL_DARK = "The image is almost all dark, so the lamp would cast no light. In step 1, move \"What counts as dark\", or swap light and shadow."


def otsu_level(values: np.ndarray) -> float:
    """The cutoff that best splits the values into two groups (Otsu's method)."""
    counts, edges = np.histogram(values, bins=HISTOGRAM_BINS, range=(0.0, 1.0))
    centers = (edges[:-1] + edges[1:]) / 2
    weight_low = np.cumsum(counts)
    weight_high = weight_low[-1] - weight_low
    sum_low = np.cumsum(counts * centers)
    mean_low = sum_low / np.maximum(weight_low, 1)
    mean_high = (sum_low[-1] - sum_low) / np.maximum(weight_high, 1)
    between = weight_low * weight_high * (mean_low - mean_high) ** 2
    return float(edges[int(np.argmax(between)) + 1])


def has_transparency(alpha: np.ndarray | None) -> bool:
    return alpha is not None and float(np.min(alpha)) < OPAQUE


def darkness_field(gray: np.ndarray, alpha: np.ndarray | None, threshold: float | None, invert: bool,
                   transparent: bool | None = None) -> tuple:
    """A transparent PNG's subject is the shadow; otherwise the dark tones are.

    gray and alpha run 0..1 (1 is white or opaque). threshold is a darkness cutoff 0..1, None for automatic.
    `transparent` comes from the full-size picture when known: resampling can hide a thin see-through edge.
    """
    if transparent is None:
        transparent = has_transparency(alpha)
    transparent = transparent and alpha is not None
    field = np.asarray(alpha, dtype=float) if transparent else 1.0 - np.asarray(gray, dtype=float)
    if invert:
        field = 1.0 - field
    level = threshold
    if level is None:
        level = OPAQUE if transparent else otsu_level(field)
    share = float((field > level).mean())
    if share < MIN_DARK_SHARE:
        raise ValueError(NOTHING_DARK)
    if share > MAX_DARK_SHARE:
        raise ValueError(ALL_DARK)
    return field, float(level)


def gaussian_blur(field: np.ndarray, sigma_px: float) -> np.ndarray:
    """Separable Gaussian blur with edge padding."""
    if sigma_px <= 0:
        return field
    radius = max(1, int(np.ceil(3 * sigma_px)))
    offsets = np.arange(-radius, radius + 1)
    kernel = np.exp(-(offsets**2) / (2 * sigma_px**2))
    kernel /= kernel.sum()
    padded = np.pad(np.asarray(field, dtype=float), radius, mode="edge")
    rows, cols = field.shape
    across = sum(weight * padded[:, radius + o: radius + o + cols] for o, weight in zip(offsets, kernel))
    return sum(weight * across[radius + o: radius + o + rows, :] for o, weight in zip(offsets, kernel))
