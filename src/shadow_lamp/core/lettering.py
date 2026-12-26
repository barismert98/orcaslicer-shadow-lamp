"""Small block letters engraved in the walls, where their shadow never reaches the lit circle.

Only the letters the lamp's marks need (IN, OUT, UP, DOWN), drawn from strokes, so no font ships
with the plugin.
"""
from __future__ import annotations

from collections import namedtuple

from manifold3d import CrossSection, JoinType, Manifold

from .optics import LED_HEIGHT
from .outline import union_all
from .walls import STRIP_TOP, WALL_BOTTOM

Size = namedtuple("Size", "height width stroke gap")

# In the top band, between the highest edge of the lit circle (the 65 cm circle at a corner,
# about 26 mm) and the cap at LED_HEIGHT.
LARGE = Size(height=2.4, width=1.6, stroke=0.5, gap=0.6)
TOP_BELOW_LIGHT = 2.0  # the top marks' middle sits this far below the light plane
TOP_MIDDLE = LED_HEIGHT - TOP_BELOW_LIGHT
# In the solid strip at the foot, which the base hides; a stroke stays about one nozzle line wide.
SMALL = Size(height=1.5, width=1.1, stroke=0.42, gap=0.4)
FOOT_MIDDLE = (WALL_BOTTOM + STRIP_TOP) / 2
ENGRAVE_DEPTH = 0.4
D_CORNER = 0.35  # of the letter's width: the D's right corners are cut off


def _bar(left: float, bottom: float, width: float, height: float) -> CrossSection:
    return CrossSection.square((width, height)).translate((left, bottom))


def _width(char: str, size: Size) -> float:
    return size.stroke if char == "I" else size.width


def _d(w: float, h: float, s: float) -> CrossSection:
    corner = D_CORNER * w
    outer = CrossSection([[(0, 0), (w - corner, 0), (w, corner), (w, h - corner), (w - corner, h), (0, h)]])
    return outer - outer.offset(-s, JoinType.Miter)


def _letter(char: str, size: Size) -> CrossSection:
    """One letter with its lower left corner at the origin."""
    w, h, s = _width(char, size), size.height, size.stroke
    left, right, bottom, top = _bar(0, 0, s, h), _bar(w - s, 0, s, h), _bar(0, 0, w, s), _bar(0, h - s, w, s)
    shapes = {
        "I": lambda: left,
        "N": lambda: union_all([left, right, CrossSection([[(w - s, 0), (w, 0), (s, h), (0, h)]])]),
        "O": lambda: union_all([left, right, bottom, top]),
        "U": lambda: union_all([left, right, bottom]),
        "T": lambda: union_all([top, _bar((w - s) / 2, 0, s, h)]),
        "P": lambda: union_all([left, top, _bar(0, (h - s) / 2, w, s), _bar(w - s, (h - s) / 2, s, (h + s) / 2)]),
        "D": lambda: _d(w, h, s),
        "W": lambda: union_all([left, right, bottom, _bar((w - s) / 2, 0, s, 0.6 * h)]),
    }
    if char not in shapes:
        raise ValueError(f"No letter shape for {char!r}")
    return shapes[char]()


def word(text: str, center_x: float, middle_y: float = TOP_MIDDLE, size: Size = LARGE) -> CrossSection:
    """`text` centered on (center_x, middle_y), reading left to right with y up."""
    span = sum(_width(char, size) for char in text) + (len(text) - 1) * size.gap
    left, letters = center_x - span / 2, []
    for char in text:
        letters.append(_letter(char, size).translate((left, middle_y - size.height / 2)))
        left += _width(char, size) + size.gap
    return union_all(letters)


def top_middle(light_height: float) -> float:
    """Where the top band's marks sit under a light at `light_height`."""
    return light_height - TOP_BELOW_LIGHT


def foot_word(text: str, center_x: float) -> CrossSection:
    return word(text, center_x, FOOT_MIDDLE, SMALL)


def engraved(solid: Manifold, words: list, top: float) -> Manifold:
    """`solid` with `words` cut ENGRAVE_DEPTH into its upper face at height `top`."""
    cut = Manifold.extrude(union_all(words), ENGRAVE_DEPTH + 0.1).translate((0.0, 0.0, top - ENGRAVE_DEPTH))
    return solid - cut
