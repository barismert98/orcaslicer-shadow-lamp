"""The test lamp: one picture whose shadow shows what this printer, this light and this wall resolve.

A square picture, so its side is the shadow width, with the lamp at its middle. Four quarters:
- upper left: lines running outward from the lamp, each twice as wide as the one before;
- upper right: arcs running around the lamp, the same widths (these blur most, as the probe showed);
- lower left: one wide sector with straight edges, to judge how sharp an edge comes out;
- lower right: floating dots, each twice as wide as the one before, held by bars.
Print it, light it in a dark room and compare the wall with the page's Wall view: the narrowest
line, arc and dot still visible tell how far the simulation can be trusted.
"""
from __future__ import annotations

import math

import numpy as np

SPAN = 1000  # SVG units across the picture: the shadow width
CENTER = SPAN / 2
LINE_WIDTHS = (4, 8, 16, 32)  # SVG units: 2, 4, 8 and 16 mm on a 50 cm shadow
DOT_SIZES = (8, 16, 32, 64)
SPOT_RADIUS = 80  # under the lamp: dark, so the lamp's own disc hides nothing that matters
INNER, OUTER = 130, 470  # radial range of the features, inside the lit circle
EDGE_ANGLES = (200.0, 250.0)  # degrees, counterclockwise from right, y up as on the wall
SPOKE_ANGLES = (105.0, 125.0, 145.0, 165.0)
ARC_RADII = (180, 260, 340, 420)
ARC_ANGLES = (15.0, 75.0)
DOT_ANGLES = (285.0, 305.0, 325.0, 345.0)
DOT_RADIUS = 330


def line_width_mm(units: float, shadow_cm: float) -> float:
    """A feature's width on the wall for a shadow `shadow_cm` wide."""
    return units * shadow_cm * 10 / SPAN


def _point(radius: float, degrees: float) -> tuple:
    """SVG coordinates (y down) of a wall direction (y up)."""
    angle = math.radians(degrees)
    return round(CENTER + radius * math.cos(angle), 2), round(CENTER - radius * math.sin(angle), 2)


def _spoke(width: float, degrees: float) -> str:
    (x1, y1), (x2, y2) = _point(INNER, degrees), _point(OUTER, degrees)
    return f'<line class="spoke" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke-width="{width}"/>'


def _arc(width: float, radius: float) -> str:
    (x1, y1), (x2, y2) = _point(radius, ARC_ANGLES[0]), _point(radius, ARC_ANGLES[1])
    return f'<path class="arc" d="M {x1} {y1} A {radius} {radius} 0 0 0 {x2} {y2}" stroke-width="{width}" fill="none"/>'


def _edge() -> str:
    corners = [_point(INNER, EDGE_ANGLES[0]), _point(OUTER, EDGE_ANGLES[0]), _point(OUTER, EDGE_ANGLES[1]), _point(INNER, EDGE_ANGLES[1])]
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = corners
    return f'<path class="edge" d="M {ax} {ay} L {bx} {by} A {OUTER} {OUTER} 0 0 0 {cx} {cy} L {dx} {dy} A {INNER} {INNER} 0 0 1 {ax} {ay} Z"/>'


def _dot(size: float, degrees: float) -> str:
    x, y = _point(DOT_RADIUS, degrees)
    return f'<circle class="dot" cx="{x}" cy="{y}" r="{size / 2}"/>'


def test_lamp_svg() -> str:
    features = [_spoke(w, a) for w, a in zip(LINE_WIDTHS, SPOKE_ANGLES)]
    features += [_arc(w, r) for w, r in zip(LINE_WIDTHS, ARC_RADII)]
    features += [_edge()] + [_dot(s, a) for s, a in zip(DOT_SIZES, DOT_ANGLES)]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SPAN} {SPAN}">'
        f'<rect width="{SPAN}" height="{SPAN}" fill="#ffffff"/>'
        f'<g fill="#000000" stroke="#000000" stroke-linecap="butt">'
        f'<circle class="spot" cx="{CENTER:g}" cy="{CENTER:g}" r="{SPOT_RADIUS}"/>' + "".join(features) + "</g></svg>"
    )


def _between(angles: np.ndarray, low: float, high: float) -> np.ndarray:
    return (angles >= low) & (angles <= high)


def test_lamp_gray(size: int) -> np.ndarray:
    """The same picture as test_lamp_svg, drawn with numpy at size x size (0 black, 255 white).

    For tests and probes: Python has no SVG renderer. Lines are drawn to the same widths; the
    browser's antialiasing is not imitated.
    """
    scale = SPAN / size
    rows, cols = np.indices((size, size))
    x, y = (cols + 0.5) * scale - CENTER, CENTER - (rows + 0.5) * scale  # SVG units, y up as on the wall
    radius, angle = np.hypot(x, y), np.degrees(np.arctan2(y, x)) % 360
    dark = radius <= SPOT_RADIUS
    for width, degrees in zip(LINE_WIDTHS, SPOKE_ANGLES):
        direction = math.radians(degrees)
        along = x * math.cos(direction) + y * math.sin(direction)
        across = -x * math.sin(direction) + y * math.cos(direction)
        dark |= (np.abs(across) <= width / 2) & (along >= INNER) & (along <= OUTER)
    for width, arc_radius in zip(LINE_WIDTHS, ARC_RADII):
        dark |= (np.abs(radius - arc_radius) <= width / 2) & _between(angle, *ARC_ANGLES)
    dark |= (radius >= INNER) & (radius <= OUTER) & _between(angle, *EDGE_ANGLES)
    for dot, degrees in zip(DOT_SIZES, DOT_ANGLES):
        dx, dy = _point(DOT_RADIUS, degrees)
        dark |= np.hypot(x - (dx - CENTER), y - (CENTER - dy)) <= dot / 2
    return np.where(dark, 0, 255).astype(np.uint8)


test_lamp_svg.__test__ = False
test_lamp_gray.__test__ = False  # its name starts with "test", but it is not a test
