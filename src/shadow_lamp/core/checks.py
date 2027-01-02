"""The checks panel: what the build did to the picture to make the panels printable, and what to fix.

Each check has an id, a title, a status (ok, info or warn), one plain sentence, the items to
highlight (on the flat panel and on the wall) and, where a setting helps, a one-click fix: the
request fields to change. Thin lines are judged against two lines of the printer's nozzle.
"""
from __future__ import annotations

import numpy as np
from manifold3d import CrossSection, JoinType

from .outline import thin_parts, union_all
from .walls import FEATURE_HALF, Shape, is_faint

LINES_PER_THIN_LIMIT = 2  # a line narrower than two nozzle lines prints as a single line: weak, easily snapped
LINES_PER_STRONG_BAR = 2  # the fix's bar: two lines, for those who would rather have the strength than the fainter line
WIDTH_STEP = 0.05  # mm; thinnest_width searches in these steps
THIN_OK_REST = "The lines that do print are wide enough. Others are missing: see Too fine to print."
ROUND = 2  # decimals for widths sent to the page
# How long a lost line is on the wall, as a share of the lit area's width. The tip of a crescent stays under these.
LOST_PIECE = 0.04  # shorter pieces are rounded-off corners
LOST_LINE = 0.08  # one piece this long is missed
LOST_IN_ALL = 0.15  # and so is a line cut into short pieces by the corners of a round lamp


def thinnest_width(section: CrossSection, limit: float) -> float | None:
    """About the narrowest line in the section, if any is narrower than `limit` (to 0.1 mm)."""
    for half in np.arange(FEATURE_HALF - WIDTH_STEP, limit / 2 + WIDTH_STEP / 2, WIDTH_STEP):
        if not thin_parts(section, 2 * half).is_empty():
            return round(2 * half - WIDTH_STEP, ROUND)
    return None


def _item(shape: Shape, index: int, offset: float, spot: tuple) -> dict:
    u, z = spot
    z = min(z, shape.light_height - 1.0)  # a spot in the top band would land far off the wall view
    x, y = shape.wall_point(u, z)
    return {"panel": index, "part": [round(u + offset, 1), round(z, 1)], "wall": [round(float(x), 1), round(float(y), 1)]}


def _center(part: CrossSection) -> tuple:
    left, bottom, right, top = part.bounds()
    return (left + right) / 2, (bottom + top) / 2


def _loose_spots(walls: list, loose: list | None) -> list:
    """(panel index, (u, z)) of every piece that would come off: from the solids when built, else the outlines."""
    if loose is not None:
        return [(piece.panel, piece.spot) for piece in loose]
    return [(i, _center(part)) for i, (_, wall, _) in enumerate(walls) for part in wall.unjoined]


def _bars_text(count: int, bars: int, bar_width: float) -> str:
    held = {0: "Nothing floats, but the panels need", 1: "1 floating piece is held by"}.get(count, f"{count} floating pieces are held by")
    return (f"{held} {bars} {'bar' if bars == 1 else 'bars'}, {bar_width:g} mm wide."
            " On the wall a bar is a faint line pointing away from the lamp.")


def _loose_text(count: int) -> str:
    pieces = "1 piece" if count == 1 else f"{count} pieces"
    return (f"{pieces} would still come off the printed strip (loose, or held only by the one-layer hinge)."
            " Glue them back after folding, or change the picture there.")


def _parts_check(walls: list, bar_width: float, nozzle: float, loose: list | None = None) -> dict:
    """`loose`: the LoosePiece list from the solids; None (a preview) counts the outlines' unjoined pieces."""
    count = sum(len(wall.islands) for _, wall, _ in walls)
    bars = sum(len(wall.bars) for _, wall, _ in walls)
    items = [_item(shape, i, offset, spot) for i, (shape, wall, offset) in enumerate(walls) for _, spot in wall.bars]
    spots = _loose_spots(walls, loose)
    items += [_item(walls[i][0], i, walls[i][2], spot) for i, spot in spots]
    strong = round(LINES_PER_STRONG_BAR * nozzle, ROUND)
    if bars == 0 and not spots:
        text, status = "Nothing floats: no bars needed.", "ok"
    else:
        sentences = [_bars_text(count, bars, bar_width)] if bars else []
        sentences += [_loose_text(len(spots))] if spots else []
        text = " ".join(sentences)
        status = "warn" if spots or bar_width < nozzle - 1e-6 else "ok"
    fix = {"label": f"Use {strong:g} mm bars", "set": {"bar_mm": strong}} if bars and bar_width < strong - 1e-6 else None
    return {"id": "parts", "title": "Floating parts", "status": status, "count": count, "loose": len(spots), "text": text,
            "items": items, "fix": fix}


def _thin_check(walls: list, nozzle: float) -> dict:
    limit = round(LINES_PER_THIN_LIMIT * nozzle, ROUND)
    items, area, thinnest = [], 0.0, []
    for i, (shape, wall, offset) in enumerate(walls):
        bars = union_all([bar for bar, _ in wall.bars]).offset(0.05, JoinType.Miter)  # bars are one line wide on purpose
        thin = thin_parts(wall.outline, limit) - bars
        thin = union_all([part for part in thin.decompose() if part.area() >= limit * limit])
        if thin.is_empty():
            continue
        area += thin.area()
        items += [_item(shape, i, offset, _center(part)) for part in thin.decompose()]
        width = thinnest_width(wall.outline, limit)
        if width is not None:
            thinnest.append(width)
    fix = {"label": f"Thicken to {limit:g} mm", "set": {"min_line_mm": limit}}
    if not items:
        text = f"No lines narrower than {limit:g} mm (two lines of the {nozzle:g} mm nozzle)."
        return {"id": "thin", "title": "Thin lines", "status": "ok", "count": 0, "text": text, "items": [], "fix": None}
    narrowest = f", the narrowest about {min(thinnest):.1f} mm" if thinnest else ""
    text = (f"{len(items)} {'spot' if len(items) == 1 else 'spots'} narrower than {limit:g} mm (two lines of the {nozzle:g} mm nozzle), {area:.0f} mm² in all{narrowest}."
            " Lines this thin snap easily. Thickening makes them a little bolder on the wall.")
    return {"id": "thin", "title": "Thin lines", "status": "warn", "count": len(items), "text": text, "items": items, "fix": fix}


def faint_text(count: int) -> str:
    if count == 1:
        return ("1 floating piece casts a shadow smaller than the light's blur, so it shows as a faint smudge"
                " at best. It needs its own bar.")
    return (f"{count} floating pieces cast shadows smaller than the light's blur, so they show as faint smudges"
            " at best. Each needs its own bar.")


def _shown_text(floating: int, dropped: int) -> str:
    """What to say when no floating piece is faint."""
    if dropped:
        pieces = "1 piece" if dropped == 1 else f"{dropped} pieces"
        return f"{pieces} too faint to show, or out of a bar's reach at a panel's edge, left out."
    return "Every floating piece is big enough to show." if floating else "Nothing floats, so nothing is too small to show."


def _faint_check(walls: list, emitter_size: float) -> dict:
    faint = [(i, shape, offset, island) for i, (shape, wall, offset) in enumerate(walls) for island in wall.islands
             if is_faint(shape, island, emitter_size)]
    dropped = sum(len(wall.dropped) for _, wall, _ in walls)
    items = [_item(shape, i, offset, _center(island)) for i, shape, offset, island in faint]
    if faint:
        fix = {"label": "Leave them out", "set": {"drop_faint": True}}
        return {"id": "faint", "title": "Faint pieces", "status": "warn", "count": len(faint), "text": faint_text(len(faint)),
                "items": items, "fix": fix}
    text = _shown_text(sum(len(wall.islands) for _, wall, _ in walls), dropped)
    return {"id": "faint", "title": "Faint pieces", "status": "ok", "count": 0, "text": text, "items": [], "fix": None}


def lost_pieces(parts: list, wall_point, lit_width: float) -> list:
    """(middle (u, z), length on the wall as a share of `lit_width`) of every lost part that is more than a corner."""
    found = []
    for part in parts:
        points = np.concatenate([np.asarray(polygon) for polygon in part.to_polygons()])
        x, y = wall_point(points[:, 0], points[:, 1])
        share = float(np.hypot(np.ptp(x), np.ptp(y))) / lit_width
        if share >= LOST_PIECE:
            found.append((_center(part), share))
    return found


def with_lost(checks: list, pieces: list) -> list:
    """The checks, and one more when lines of the picture are left out: the thin-line check then speaks only of what is printed.

    `pieces`: (item to highlight, length share) of all walls.
    """
    if max((share for _, share in pieces), default=0.0) < LOST_LINE and sum(share for _, share in pieces) < LOST_IN_ALL:
        return checks
    items = [item for item, _ in pieces]
    places = "1 place" if len(items) == 1 else f"{len(items)} places"
    text = (f"Details of your picture will be missing from the shadow in {places}: dark lines too thin to print disappear, and very narrow light gaps close."
            " Press Show me, then widen those lines or gaps in your original picture and open it again.")
    lost = {"id": "lost", "title": "Too fine to print", "status": "warn", "count": len(items), "text": text, "items": items, "fix": None}
    told = [{**check, "text": THIN_OK_REST} if check["id"] == "thin" and check["status"] == "ok" else check for check in checks]
    return [*told, lost]


def lost_before_tracing(lines: list, lit_width: float) -> list:
    """What `with_lost` takes, from `hairlines.vanished_lines`: they are on no wall, so only the room wall can show them."""
    return [({"wall": [round(x, 1), round(y, 1)]}, length / lit_width) for (x, y), length in lines if length >= LOST_PIECE * lit_width]


def lost_in_panels(walls: list, lit_width: float) -> list:
    """What `with_lost` takes, for the folding lamps; `walls` as in wall_checks."""
    return [(_item(shape, i, offset, spot), share) for i, (shape, wall, offset) in enumerate(walls)
            for spot, share in lost_pieces(wall.lost, shape.wall_point, lit_width)]


def wall_checks(walls: list, nozzle: float, bar_width: float, emitter_size: float, loose: list | None = None) -> list:
    """`walls`: (shape, WallOutline, x offset of the panel in the flat view) for each panel; `loose`: see _parts_check."""
    return [_parts_check(walls, bar_width, nozzle, loose), _thin_check(walls, nozzle), _faint_check(walls, emitter_size)]

