"""Traced loops cleaned into a printable outline."""
from __future__ import annotations

from manifold3d import CrossSection, FillRule, JoinType, OpType

SIMPLIFY_MM = 0.02
ROUND_SEGMENTS = 12  # per full circle; a fraction of a millimeter of rounding needs no more


def _round(section: CrossSection, delta: float) -> CrossSection:
    return section.offset(delta, JoinType.Round, 2.0, ROUND_SEGMENTS)


def open_close(section: CrossSection, half_width: float) -> CrossSection:
    """Remove dark features and light gaps narrower than 2 x half_width."""
    opened = _round(_round(section, -half_width), half_width)
    return _round(_round(opened, half_width), -half_width)


def union_all(parts: list) -> CrossSection:
    return CrossSection.batch_boolean(parts, OpType.Add) if parts else CrossSection()


def drop_specks(section: CrossSection, min_area: float) -> CrossSection:
    """Remove dark specks and fill light pinholes, both under min_area."""
    solid = union_all([part for part in section.decompose() if part.area() >= min_area])
    if solid.is_empty():
        return solid
    left, bottom, right, top = solid.bounds()
    frame = CrossSection.square((right - left + 2, top - bottom + 2)).translate((left - 1, bottom - 1))
    pinholes = [light for light in (frame - solid).decompose() if light.area() < min_area]
    return solid + union_all(pinholes)


def traced_section(loops: list, within: CrossSection | None = None) -> CrossSection:
    section = CrossSection(list(loops), FillRule.EvenOdd).simplify(SIMPLIFY_MM)
    return section if within is None else section ^ within


def clean_section(loops: list, half_width: float, min_area: float, within: CrossSection | None = None) -> CrossSection:
    """`within` clips the traced outline first, so the slivers the clip leaves are cleaned away too."""
    return drop_specks(open_close(traced_section(loops, within), half_width), min_area)


SLIVER = 0.05  # opening a curved outline leaves slivers this thin along it; they are not lines


RIM_GAP = 1.5  # mm: this near the solid band or foot, what closes up is the gap between it and the picture, not a line


def lost_parts(traced: CrossSection, printed: CrossSection, lit: CrossSection) -> list:
    """What cleaning took from the picture inside `lit`: dark lines too thin to print, and light ones that closed up."""
    lost = ((traced - printed) + (printed - traced)) ^ lit
    lost = lost.offset(-SLIVER / 2, JoinType.Miter).offset(SLIVER / 2, JoinType.Miter)
    inner = lit.translate((0.0, -RIM_GAP)) ^ lit.translate((0.0, RIM_GAP))
    return [part for part in lost.decompose() if not (part ^ inner).is_empty()]


def thin_parts(section: CrossSection, limit: float) -> CrossSection:
    """The material narrower than `limit`: what an opening at half that width takes away.

    The opening runs a hair under half the limit, so a line exactly `limit` wide is not thin. Slivers
    along curves and the rounded-off corners of wide shapes (smaller than limit x limit) do not count.
    """
    half = limit / 2 - 0.01
    lost = section - _round(_round(section, -half), half)
    lost = lost.offset(-SLIVER, JoinType.Miter).offset(SLIVER, JoinType.Miter)
    return union_all([part for part in lost.decompose() if part.area() >= limit * limit])
