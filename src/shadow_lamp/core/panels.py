"""The panels: flat walls joined by thin hinges into one strip, folded into the lamp's cage.

A panel's own coordinates are x = u, y = z, z = thickness (0 on the inner face). Each panel is the
inner-face outline grown toward the outer face along the light's rays (a cone from the light), so
a thick wall shades none of its own openings and its sides come out beveled to meet the neighbors.
The strip lies on the panels' outer faces (so IN, engraved on top, ends up inside), turned half round
about y so nothing comes out mirrored: neighbors leave a V between them that opens upward and closes
as the strip is folded inward, so the corners find their places by themselves.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from manifold3d import CrossSection, Manifold, OpType

from .lettering import engraved, foot_word, top_middle, word
from .optics import FRAME_RADIUS, LED_HEIGHT, OCTAGON, PANEL_THICKNESS, Lamp, column_direction, frame_height, wall_point
from .walls import BAR_WIDTH, BASE_THICKNESS, STRIP_TOP, TALLEST_WALL_TOP, WALL_BOTTOM, Cleanup, Shape, section

NUMBER_HOLE = 0.8
NUMBER_HEIGHT = (WALL_BOTTOM + BASE_THICKNESS) / 2  # inside the groove, so the hole casts nothing
HINGE_THICKNESS = 0.2  # one layer on the plate: folds easily, once
# The hinge bends over this width; it is cleared of the panels' material up to RELIEF_HEIGHT, and
# the bevels above that still meet when folded, so no light gets through at the corners.
HINGE_WIDTH = 1.0
RELIEF_HEIGHT = 0.7
HINGE_GRIP = 0.4  # how far the hinge reaches past the relief into each panel
PROBE_WIDTH = 0.2
INSIDE_MARK = "IN"  # on the face that lies upward, which folds inward
UP_MARK, DOWN_MARK = "UP", "DOWN"  # in the top band and the foot strip
UP_OFFSET = 8.0  # UP beside IN, toward the panel's side
DOWN_OFFSET = 11.0  # clear of panel 1's alignment hole in the middle of the foot
WIDE_PANEL = 2 * (DOWN_OFFSET + 4.0)  # narrower panels carry one mark each, in turn (the round lamp)
# An opening right beside a panel's beveled edge can leave a sliver that only the hinge's relief
# held; loose bits under this volume (mm³) are crumbs and are left off the strip.
CRUMB_VOLUME = 1.0
# Cut the strip this far above the plate and each panel must still be one piece: anything more
# hangs only on the 0.2 mm hinge layer (or floats) and breaks off when the strip is folded.
HINGE_SKIN_CUT = 0.35  # above HINGE_THICKNESS, below RELIEF_HEIGHT
PLATE_SPAN = 2000.0  # wider than any strip


@dataclass(frozen=True)
class LoosePiece:
    """A piece of the printed strip that would come off: floating, or held only by the hinge skin."""
    panel: int
    spot: tuple  # (u, z) of its middle on the panel
    volume: float  # mm³
    hinge_only: bool


def outer_half_width(lamp: Lamp = OCTAGON) -> float:
    """Half width of a panel's outer face, where the bevels end."""
    return (lamp.apothem + PANEL_THICKNESS) * math.tan(math.pi / lamp.sides)


def ray_scale(lamp: Lamp = OCTAGON) -> float:
    """How much larger a ray's footprint is on the outer face than on the inner face."""
    return (lamp.apothem + PANEL_THICKNESS) / lamp.apothem


def number_holes(index: int) -> CrossSection:
    """Panel 1 has one small hole at its foot: it stands at the base's notch. The strip fixes the rest."""
    if index != 0:
        return CrossSection()
    return CrossSection.circle(NUMBER_HOLE / 2, 16).translate((0.0, NUMBER_HEIGHT))


def facet_shape(index: int, frame_radius=FRAME_RADIUS, light_height: float = LED_HEIGHT, cleanup: Cleanup = Cleanup(),
                lamp: Lamp = OCTAGON, frame=None) -> Shape:
    """`frame(direction)` gives the lit area's edge distance on the wall; None is the circle of `frame_radius`."""
    half = lamp.half_width

    def frame_at(u):
        column = np.clip(u, -half, half)
        radius = frame_radius if frame is None else frame(column_direction(index, column, lamp))
        return frame_height(column, radius, light_height, lamp)

    return Shape(
        half_width=outer_half_width(lamp),
        sample_u=lambda u: np.clip(u, -half, half),
        wall_point=lambda u, z: wall_point(index, u, z, light_height, lamp),
        frame_height=frame_at,
        reach=lambda u: np.hypot(lamp.apothem, u),
        bar_half_width=half - BAR_WIDTH,
        marks=number_holes(index),
        face_half_width=half,
        light_height=light_height,
        cleanup=cleanup,
    )


def panel_section(index: int, sample, level: float, frame_radius: float = FRAME_RADIUS, light_height: float = LED_HEIGHT,
                  lamp: Lamp = OCTAGON) -> CrossSection:
    return section(facet_shape(index, frame_radius, light_height, lamp=lamp), sample, level)


def _height_window() -> CrossSection:
    return CrossSection.square((1000.0, TALLEST_WALL_TOP - WALL_BOTTOM)).translate((-500.0, WALL_BOTTOM))


def _foot(outline: CrossSection) -> CrossSection:
    return outline ^ CrossSection.square((1000.0, STRIP_TOP - WALL_BOTTOM)).translate((-500.0, WALL_BOTTOM))


def outer_face(outline: CrossSection, light_height: float, lamp: Lamp = OCTAGON) -> CrossSection:
    """The outer face's outline: the rays' outline grown about the light's own point, and the straight foot."""
    k = ray_scale(lamp)
    grown = outline.translate((0.0, -light_height)).scale((k, k)).translate((0.0, light_height)) ^ _height_window()
    return grown + _foot(outline)


def _bevel_prism(lamp: Lamp) -> Manifold:
    """The slab between the two beveled sides, in panel coordinates, cut to the wall's height range."""
    inner, outer = lamp.half_width, outer_half_width(lamp)
    trapezoid = CrossSection([[(-inner, 0.0), (inner, 0.0), (outer, PANEL_THICKNESS), (-outer, PANEL_THICKNESS)]])
    span = TALLEST_WALL_TOP - WALL_BOTTOM
    prism = Manifold.extrude(trapezoid, span).rotate((90.0, 0.0, 0.0))  # (u, w, s) -> (u, -s, w)
    return prism.translate((0.0, TALLEST_WALL_TOP, 0.0))


def panel_solid(outline: CrossSection, light_height: float = LED_HEIGHT, lamp: Lamp = OCTAGON) -> Manifold:
    """Lying on its inner face; every edge of every opening runs along a ray from the light.

    The foot strip stays a straight block: grown along the rays, its outer face would drop below the
    groove's floor. Its shadow lands under the base, so the straight block costs nothing on the wall.
    """
    k = ray_scale(lamp)
    cone = Manifold.extrude(outline.translate((0.0, -light_height)), PANEL_THICKNESS, scale_top=(k, k))
    top = outline.bounds()[3]
    slab = Manifold.cube((1000.0, top - WALL_BOTTOM, PANEL_THICKNESS)).translate((-500.0, WALL_BOTTOM, 0.0))
    solid = (cone.translate((0.0, light_height, 0.0)) ^ slab) + Manifold.extrude(_foot(outline), PANEL_THICKNESS)
    return solid ^ _bevel_prism(lamp)


def panel_pitch(lamp: Lamp = OCTAGON) -> float:
    """Each panel's share of the strip: the width of its outer face."""
    return 2 * outer_half_width(lamp)


def _joint(index: int, lamp: Lamp) -> float:
    """x of the hinge between panel `index` and panel `index` + 1 on the strip (the strip runs toward -x)."""
    return -(index + 0.5) * panel_pitch(lamp)


def _on_strip(index: int, outline: CrossSection, lamp: Lamp) -> CrossSection:
    """The panel's outline as the strip shows it from above (seen from outside, so mirrored)."""
    return outline.scale((-1.0, 1.0)).translate((-index * panel_pitch(lamp), 0.0))


def _columns(left: float, right: float) -> CrossSection:
    return CrossSection.square((right - left, TALLEST_WALL_TOP - WALL_BOTTOM + 2)).translate((left, WALL_BOTTOM - 1))


def _rows_with_material(flat: CrossSection, at_x: float, left: float, right: float) -> CrossSection:
    """The heights where `flat` has material at `at_x`, as bands spanning left to right."""
    probe = flat ^ _columns(at_x - PROBE_WIDTH / 2, at_x + PROBE_WIDTH / 2)
    stretch = (right - left) / PROBE_WIDTH
    return probe.translate((-(at_x - PROBE_WIDTH / 2), 0.0)).scale((stretch, 1.0)).translate((left, 0.0))


def _hinge(joint: float, left: CrossSection, right: CrossSection) -> Manifold:
    """Only where both edges have material, so a hinge never bridges a hole and casts nothing new."""
    reach = HINGE_WIDTH / 2 + HINGE_GRIP
    probe = HINGE_WIDTH / 2 + HINGE_GRIP - PROBE_WIDTH / 2
    both = _rows_with_material(left, joint - probe, joint - reach, joint + reach) ^ _rows_with_material(
        right, joint + probe, joint - reach, joint + reach
    )
    return Manifold.extrude(both, HINGE_THICKNESS)


def _relief(joint: float) -> Manifold:
    return Manifold.extrude(_columns(joint - HINGE_WIDTH / 2, joint + HINGE_WIDTH / 2), RELIEF_HEIGHT)


def piece_ranges(panels: int, pieces: int) -> list:
    """The strip cut at corners into `pieces` runs of neighboring panels, as (first, past last), the longer runs first."""
    short, longer = divmod(panels, pieces)
    ends = np.cumsum([short + (1 if i < longer else 0) for i in range(pieces)]).tolist()
    return list(zip([0, *ends[:-1]], ends))


def folding_strip(outlines: list, light_height: float = LED_HEIGHT, lamp: Lamp = OCTAGON, run: tuple | None = None) -> Manifold:
    """The panels in a row on their outer faces, each joined to the next by a hinge on the plate.

    `run` (first, past last) builds only those panels, where the whole strip would have them. Its
    ends are the plain bevels of the strip's own ends, so a cut corner closes like the last one does.
    """
    first, end = run or (0, len(outlines))
    indexes = range(first, end)
    pitch = panel_pitch(lamp)
    turned = [
        panel_solid(outlines[index], light_height, lamp).rotate((0.0, 180.0, 0.0)).translate((-index * pitch, 0.0, PANEL_THICKNESS))
        for index in indexes
    ]
    joints = range(first, end - 1)
    strip = Manifold.batch_boolean(turned, OpType.Add)
    if joints:
        strip -= Manifold.batch_boolean([_relief(_joint(i, lamp)) for i in joints], OpType.Add)
    # the hinges lie on the plate, which is the outer face
    flat = {i: _on_strip(i, outer_face(outlines[i], light_height, lamp), lamp) for i in indexes}
    hinges = [_hinge(_joint(i, lamp), flat[i + 1], flat[i]) for i in joints]  # panel i lies right of its joint
    joined = _without_crumbs(Manifold.batch_boolean([strip, *hinges], OpType.Add))
    marks = [mark for index in indexes for mark in panel_marks(index, light_height, lamp)]
    return engraved(joined, marks, PANEL_THICKNESS)


def _without_crumbs(solid: Manifold) -> Manifold:
    pieces = solid.decompose()
    if len(pieces) <= 1:
        return solid
    return Manifold.batch_boolean([piece for piece in pieces if piece.volume() >= CRUMB_VOLUME], OpType.Add)


def _spot_on_panel(piece: Manifold, lamp: Lamp) -> tuple:
    """(panel index, (u, z)) of a strip piece's middle; the strip shows each panel mirrored, panel 1 at x = 0."""
    left, front, _, right, back, _ = piece.bounding_box()
    x, z = (left + right) / 2, (front + back) / 2
    index = min(max(int(round(-x / panel_pitch(lamp))), 0), lamp.sides - 1)
    return index, (-(x + index * panel_pitch(lamp)), z)


def _above_hinge_skin(strip: Manifold) -> Manifold:
    _, _, _, _, _, high = strip.bounding_box()
    return strip ^ Manifold.cube((PLATE_SPAN, PLATE_SPAN, high)).translate((-PLATE_SPAN / 2, -PLATE_SPAN / 2, HINGE_SKIN_CUT))


def _contains(outer: Manifold, point: tuple) -> bool:
    left, front, _, right, back, _ = outer.bounding_box()
    return left <= point[0] <= right and front <= point[1] <= back


def loose_pieces(strip: Manifold, lamp: Lamp = OCTAGON) -> list:
    """What would come off the strip as built (lying on its outer faces, panel 1 at x = 0).

    Floating: every piece but the largest. Held only by the hinge skin: what is left above the skin
    beyond the largest piece of each panel, unless it is one of the floating pieces.
    """
    pieces = sorted(strip.decompose(), key=lambda piece: piece.volume(), reverse=True)
    found = [LoosePiece(*_spot_on_panel(piece, lamp), piece.volume(), False) for piece in pieces[1:]]
    floating = pieces[1:]
    by_panel = {}
    for piece in _above_hinge_skin(strip).decompose():
        by_panel.setdefault(_spot_on_panel(piece, lamp)[0], []).append(piece)
    for panel_pieces in by_panel.values():
        for piece in sorted(panel_pieces, key=lambda p: p.volume(), reverse=True)[1:]:
            left, front, _, right, back, _ = piece.bounding_box()
            middle = ((left + right) / 2, (front + back) / 2)
            if not any(_contains(other, middle) for other in floating):
                found.append(LoosePiece(*_spot_on_panel(piece, lamp), piece.volume(), True))
    return found


def panel_marks(index: int, light_height: float = LED_HEIGHT, lamp: Lamp = OCTAGON) -> list:
    """IN and UP in the top band, DOWN in the foot strip, on panel `index` of the strip.

    A wide panel carries all three; on narrow panels they take turns (IN, UP, DOWN), so DOWN never
    lands on panel 1, where the alignment hole is.
    """
    middle = -index * panel_pitch(lamp)
    top = top_middle(light_height)
    if panel_pitch(lamp) >= WIDE_PANEL:
        return [word(INSIDE_MARK, middle, top), word(UP_MARK, middle + UP_OFFSET, top), foot_word(DOWN_MARK, middle + DOWN_OFFSET)]
    turn = index % 3
    if turn == 0:
        return [word(INSIDE_MARK, middle, top)]
    if turn == 1:
        return [word(UP_MARK, middle, top)]
    return [foot_word(DOWN_MARK, middle)]
