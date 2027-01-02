"""What both lamp shapes share: carry the picture from the wall onto an upright wall of the lamp,
then make that outline printable and one piece.

Wall coordinates: u across the wall (0 in the middle), z the height above the room wall. A
shape (octagon panel or cylinder) says where each (u, z) casts its shadow.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field as dataclass_field
from typing import Callable

import numpy as np
from manifold3d import CrossSection, JoinType

from .contours import trace
from .optics import LED_HEIGHT, LIGHT_HEIGHTS, penumbra
from .outline import clean_section, lost_parts, thin_parts, traced_section, union_all

GRID_MM = 0.05
BASE_THICKNESS = 2.4  # slim: a 0.9 mm floor under the 1.5 mm groove
GROOVE_DEPTH = 1.5
WALL_BOTTOM = BASE_THICKNESS - GROOVE_DEPTH  # sits in the base's groove
STRIP_TOP = BASE_THICKNESS + 0.5  # the solid strip at the bottom; the base hides its shadow
WALL_TOP = LED_HEIGHT + GROOVE_DEPTH  # reaches into the cap's groove
TALLEST_WALL_TOP = max(LIGHT_HEIGHTS) + GROOVE_DEPTH  # clipping windows reach this high, whatever the light's height
FEATURE_HALF = 0.25  # nothing narrower than 0.5 mm survives: a single nozzle line
SPECK_AREA = 0.5  # mm²
BAR_WIDTH = 0.8  # vertical bars: on the wall only about 3x wider, as thin radial lines
BAR_OVERLAP = 0.2
MAX_ROUNDS = 6
LIT_INSET = 0.2  # from the solid foot and band: along them cleaning rounds the outline, which is no loss
LIT_WINDOW_POINTS = 41  # along the lit area's edge on one panel, which is a curve
LED_PLANE_MARGIN = 0.5  # a bar's wall length is measured to just below the LED plane


@dataclass(frozen=True)
class Cleanup:
    """The build settings the checks' fixes change; the defaults give the 0.11.0 outline."""
    bar_width: float = BAR_WIDTH
    min_line: float | None = None  # lines narrower than this are thickened to it
    faint_emitter: float | None = None  # leave out pieces whose shadow is narrower than this light's blur


@dataclass
class WallOutline:
    """One wall's printable outline and what was done to make it so (for the checks)."""
    outline: CrossSection
    islands: list = dataclass_field(default_factory=list)  # floating pieces, each tied by a bar
    bars: list = dataclass_field(default_factory=list)  # (bar, spot): spot is (u, z) of what it holds
    dropped: list = dataclass_field(default_factory=list)  # faint pieces and crumbs left out
    unjoined: list = dataclass_field(default_factory=list)  # pieces connect() could not join: each would come off
    lost: list = dataclass_field(default_factory=list)  # what of the picture is too thin to print (see checks.with_lost)


@dataclass(frozen=True)
class Shape:
    """One upright wall of the lamp, in wall coordinates."""
    half_width: float  # u runs from -half_width to half_width
    sample_u: Callable  # u as used for the projection (a bevel repeats the edge column)
    wall_point: Callable  # (u, z) -> wall x, y
    frame_height: Callable  # u -> height above which the shadow leaves the lit circle
    reach: Callable  # u -> distance from the axis to the wall's inner face along the ray's foot
    bar_half_width: float  # every bar's middle stays within this
    marks: CrossSection  # small cuts in the strip: panel numbers or an alignment notch
    # The printed wall's true half width: a panel's bevel cuts away everything beyond it at every
    # depth (the bevel's plane holds the light). None: the whole outline prints.
    face_half_width: float | None = None
    preview_step: float | None = None  # densify outlines before projecting (curved walls)
    light_height: float = LED_HEIGHT
    cleanup: Cleanup = Cleanup()

    @property
    def top(self) -> float:
        """The wall's top edge, inside the cap's groove."""
        return self.light_height + GROOVE_DEPTH


def grid(shape: Shape) -> tuple:
    """Cell centers: u across (columns) and z down the rows (row 0 at the top)."""
    columns = int(math.ceil(2 * shape.half_width / GRID_MM)) + 1
    rows = int(math.ceil((shape.top - WALL_BOTTOM) / GRID_MM)) + 1
    u = (np.arange(columns) - (columns - 1) / 2) * GRID_MM
    z = shape.top - np.arange(rows) * GRID_MM
    return u, z


def field(shape: Shape, sample) -> np.ndarray:
    """Darkness over the wall; `sample(x, y)` gives the picture's darkness at room-wall points.

    The strip at the bottom and the band above the lit circle are solid (1).
    """
    u, z = grid(shape)
    uu, zz = np.meshgrid(shape.sample_u(u), z)
    solid = (zz <= STRIP_TOP) | (zz >= shape.frame_height(uu))
    darkness = np.ones_like(uu)
    open_area = ~solid
    x, y = shape.wall_point(uu[open_area], zz[open_area])
    darkness[open_area] = sample(x, y)
    return darkness


def outline_rectangle(shape: Shape) -> CrossSection:
    width = 2 * shape.half_width
    return CrossSection.square((width, shape.top - WALL_BOTTOM)).translate((-width / 2, WALL_BOTTOM))


def _box(left: float, right: float, bottom: float, top: float) -> CrossSection:
    if right <= left or top <= bottom:
        return CrossSection()
    return CrossSection.square((right - left, top - bottom)).translate((left, bottom))


def face_window(shape: Shape) -> CrossSection:
    """Where the printed wall holds material: the true face, with the foot and the top band at full width.

    Beyond the face only the solid foot and band print (their ends meet the neighbors' when folded);
    a piece of the picture joined to the rest only out there would be loose in the print.
    """
    face, half = shape.face_half_width, shape.half_width
    if face is None or face >= half:
        return outline_rectangle(shape)
    band_left, band_right = (float(shape.frame_height(u)) for u in (-face, face))
    return union_all([
        _box(-face, face, WALL_BOTTOM, shape.top),
        _box(-half, half, WALL_BOTTOM, STRIP_TOP),
        _box(-half, -face, band_left, shape.top),
        _box(face, half, band_right, shape.top),
    ])


def lit_window(shape: Shape) -> CrossSection:
    """Where the panel shows the picture: between the solid foot and the solid band, inside the printed face."""
    half = shape.half_width if shape.face_half_width is None else min(shape.face_half_width, shape.half_width)
    u = np.linspace(-half, half, LIT_WINDOW_POINTS)
    top, bottom = np.broadcast_to(shape.frame_height(u), u.shape) - LIT_INSET, STRIP_TOP + LIT_INSET
    return CrossSection([np.concatenate([[(-half, bottom), (half, bottom)], np.column_stack((u, top))[::-1]])])


def _to_wall(shape: Shape, loops: list, rows: int) -> list:
    """trace() centers its output on the grid; move it to wall coordinates."""
    middle = shape.top - (rows - 1) / 2 * GRID_MM
    return [loop + np.array([0.0, middle]) for loop in loops]


def _part_at(parts: list, point: tuple):
    probe = CrossSection.circle(0.05, 8).translate(point)
    return next((i for i, part in enumerate(parts) if not (part ^ probe).is_empty()), None)


def _bar(u: float, z_from: float, z_to: float, width: float = BAR_WIDTH) -> CrossSection:
    low, high = min(z_from, z_to) - BAR_OVERLAP, max(z_from, z_to) + BAR_OVERLAP
    return CrossSection.square((width, high - low)).translate((u - width / 2, low))


def _wall_length(shape: Shape, u: float, z_low: float, z_high: float) -> float:
    light = shape.light_height
    top = min(z_high, light - LED_PLANE_MARGIN)
    return float(shape.reach(u)) * light * (1 / (light - top) - 1 / (light - z_low))


def _within_bar_reach(shape: Shape, part: CrossSection) -> CrossSection:
    """The part of `part` a bar can hold: a bar's middle stays within bar_half_width, inside the face."""
    return part ^ _box(-shape.bar_half_width, shape.bar_half_width, WALL_BOTTOM - 1, shape.top + 1)


def _island_bar(shape: Shape, part: CrossSection) -> CrossSection | None:
    """A vertical bar from the island to the strip or to the top band, whichever is shorter on the wall.

    It starts from the island's lowest or highest point within reach; None if no bar can reach it.
    """
    reachable = _within_bar_reach(shape, part)
    if reachable.is_empty():
        return None
    points = np.concatenate([np.asarray(p) for p in reachable.to_polygons()])
    low = points[np.argmin(points[:, 1])]
    high = points[np.argmax(points[:, 1])]
    down = _wall_length(shape, low[0], STRIP_TOP, low[1])
    up = _wall_length(shape, high[0], high[1], float(shape.frame_height(high[0])))
    width = shape.cleanup.bar_width
    if down <= up:
        return _bar(float(low[0]), float(low[1]), WALL_BOTTOM + 0.5, width)
    return _bar(float(high[0]), float(high[1]), shape.top - 0.5, width)


def _center(part: CrossSection) -> tuple:
    left, bottom, right, top = part.bounds()
    return (left + right) / 2, (bottom + top) / 2


def is_faint(shape: Shape, piece: CrossSection, emitter_size: float) -> bool:
    """True if the piece's shadow is narrower, across or along, than the light's blur where it lands."""
    left, bottom, right, top = piece.bounds()
    u, z = (left + right) / 2, (bottom + top) / 2
    light = shape.light_height
    if top >= light:
        return False
    scale = light / (light - z)
    reach = float(shape.reach(u))
    across = (right - left) * scale
    along = reach * light * (1 / (light - top) - 1 / (light - bottom))
    return min(across, along) < penumbra(reach * scale, emitter_size, float(shape.reach(0.0)))


def thicken(section: CrossSection, limit: float) -> CrossSection:
    """Lines narrower than `limit` grown so even the narrowest that survives cleaning reaches it."""
    thin = thin_parts(section, limit)
    if thin.is_empty():
        return section
    return section + thin.offset(max(0.0, limit / 2 - FEATURE_HALF), JoinType.Round, 2.0, 12)


def darkest_column(shape: Shape, darkness: np.ndarray, allowed: np.ndarray | None = None) -> float:
    """The u of the darkest column within bar_half_width (and `allowed`, a mask over the columns)."""
    u, _ = grid(shape)
    usable = np.abs(u) <= shape.bar_half_width
    if allowed is not None:
        usable &= allowed
    return float(u[int(np.argmax(np.where(usable, darkness.mean(axis=0), -1.0)))])


STRIP_POINT_Z, BAND_POINT_INSET = WALL_BOTTOM + 0.3, 0.3


def _anchors(shape: Shape, parts: list) -> tuple:
    return _part_at(parts, (0.0, STRIP_POINT_Z)), _part_at(parts, (0.0, shape.top - BAND_POINT_INSET))


def connect(shape: Shape, section: CrossSection, darkness: np.ndarray, record: WallOutline | None = None) -> tuple:
    """One piece: the strip joined to the top band, every island tied to one of them.

    Returns the section and how many pieces it is still in (1 when joined). An island no bar can
    reach is a crumb and is left out. `record` collects the islands of the first round, every bar
    with the spot it holds, and the crumbs.
    """
    for round_index in range(MAX_ROUNDS):
        parts = section.decompose()
        if len(parts) <= 1:
            break
        strip, band = _anchors(shape, parts)
        bars = []
        if strip != band:
            u = darkest_column(shape, darkness)
            bars.append((_bar(u, WALL_BOTTOM, shape.top, shape.cleanup.bar_width), (u, float(shape.frame_height(u)) / 2)))
        islands = [part for i, part in enumerate(parts) if i not in (strip, band)]
        tied = [(_island_bar(shape, part), part) for part in islands]
        crumbs = [part for bar, part in tied if bar is None]
        bars += [(bar, _center(part)) for bar, part in tied if bar is not None]
        if record is not None:
            if round_index == 0:
                record.islands.extend(part for bar, part in tied if bar is not None)
            record.bars.extend(bars)
            record.dropped.extend(crumbs)
        section = union_all([section, *(bar for bar, _ in bars)]) - union_all(crumbs)
    return section, len(section.decompose())


def _drop_faint(shape: Shape, section: CrossSection, emitter_size: float) -> tuple:
    parts = section.decompose()
    anchors = set(_anchors(shape, parts))
    faint = [part for i, part in enumerate(parts) if i not in anchors and is_faint(shape, part, emitter_size)]
    if not faint:
        return section, []
    return section - union_all(faint), faint


def section(shape: Shape, sample, level: float) -> CrossSection:
    return outline_from_field(shape, field(shape, sample), level)


def outline_from_field(shape: Shape, darkness: np.ndarray, level: float, solids: tuple = ()) -> CrossSection:
    """The printable one-piece outline; `solids` are added before the parts are joined."""
    return wall_outline(shape, darkness, level, solids).outline


def wall_outline(shape: Shape, darkness: np.ndarray, level: float, solids: tuple = ()) -> WallOutline:
    """The outline, with the islands, bars and dropped pieces the checks report."""
    loops = _to_wall(shape, trace(darkness, level, GRID_MM), darkness.shape[0])
    window = face_window(shape)  # so one piece here is one piece in the print
    cleaned = union_all([clean_section(loops, FEATURE_HALF, SPECK_AREA, window), *solids])
    lost = lost_parts(traced_section(loops, window), cleaned, lit_window(shape))
    cleanup = shape.cleanup
    if cleanup.min_line:
        cleaned = thicken(cleaned, cleanup.min_line) ^ window
    report = WallOutline(CrossSection(), lost=lost)
    if cleanup.faint_emitter:
        cleaned, report.dropped = _drop_faint(shape, cleaned, cleanup.faint_emitter)
    joined, pieces = connect(shape, cleaned, darkness, report)
    if pieces > 1:
        report.unjoined = sorted(joined.decompose(), key=lambda part: part.area())[:-1]
    report.outline = (joined ^ outline_rectangle(shape)) - shape.marks
    return report


def _densify(points: np.ndarray, step: float) -> np.ndarray:
    following = np.roll(points, -1, axis=0)
    pieces = []
    for start, end in zip(points, following):
        count = max(1, int(math.ceil(np.linalg.norm(end - start) / step)))
        pieces.append(start + np.outer(np.arange(count) / count, end - start))
    return np.concatenate(pieces)


def wall_loops(shape: Shape, outline: CrossSection, reach: float, inner_reach: float) -> list:
    """The outline projected onto the room wall, cut where the shadow passes `reach`.

    `inner_reach` is the smallest reach(u) of the shape, so the cut never falls short anywhere.
    """
    clip_z = shape.light_height * (1 - inner_reach / reach)
    width = 4 * shape.half_width
    visible = outline ^ CrossSection.square((width, clip_z - WALL_BOTTOM)).translate((-width / 2, WALL_BOTTOM))
    loops = []
    for polygon in visible.to_polygons():
        points = np.asarray(polygon)
        if shape.preview_step:
            points = _densify(points, shape.preview_step)
        x, y = shape.wall_point(points[:, 0], points[:, 1])
        loops.append(np.column_stack((x, y)))
    return loops
