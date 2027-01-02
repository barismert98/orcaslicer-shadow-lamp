"""The rectangular box lamp: four separate walls, a grooved back panel and a chip LED on an L-shaped handle.

The box hangs with its back panel on the room wall and opens toward the room. The LED sits on the axis
just past the walls' open rim and faces back toward the wall. It shares only the picture work with the
kit lamps (optics.LAMPS): no folding strip, no hinges, no cap, and walls of its own thickness.

Lamp coordinates: the room wall is z = 0, x points right and y up as seen from the room, and the LED
sits on the axis at z = led_height. Walls are numbered bottom, right, top, left: counterclockwise.

The walls' rim casts the frame line. The picture fills the frame, which has the box's own proportions,
so every wall reaches it at one height, frame_z.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from manifold3d import CrossSection, JoinType, Manifold

from .checks import LINES_PER_THIN_LIMIT, ROUND, lost_before_tracing, lost_pieces, with_lost
from .contours import trace
from .lettering import Size, engraved, word
from .outline import clean_section, lost_parts, thin_parts, traced_section, union_all
from .placement import outline_pixels
from .walls import LIT_INSET, thicken
from .wiring import LEADS_BELOW_CM, SHORTEST_LEADS_CM

BOX_SHAPE = "box"
BOTTOM, RIGHT, TOP, LEFT = WALLS = range(4)
FIRST_WALL_DEGREES = -90.0

# What the user may choose, all of it the inside of the box.
SHORT_SIDE_MM, LONG_SIDE_MM = 102.0, 152.0  # a 10 x 15 cm photo print lines the back
SIDE_RANGE_MM = (60.0, 200.0)
DEFAULT_DEPTH_MM = 65.0  # from the back panel's inner face to the walls' rim
DEPTH_RANGE_MM = (40.0, 100.0)
MIN_LINE_RANGE_MM = (0.4, 2.0)  # what lines can be thickened to, as for the folding lamps
WALL_SIZES_CM = (50, 70, 100)  # the picture's long side on the room wall
DEFAULT_WALL_CM = 70

WALL_THICKNESS = 1.0
BACK_THICKNESS = 3.0
RIM_WIDTH = 0.8  # the solid rim along the far walls' open edge
EMITTER_MM = 1.0  # a bare 0805 chip LED: the blur grows with it

# Tracing a wall.
GRID_MM = 0.05
GROOVE_DEPTH = 1.5
FOOT_BOTTOM = BACK_THICKNESS - GROOVE_DEPTH  # where a seated wall begins
FOOT_TOP = 3.5  # solid up to here: the groove hides it, and the back panel's own shadow covers the rest
TRACE_MARGIN = 1.0  # traced this far above the frame line, so cleaning cannot round the rim off
END_MARGIN = 1.0  # and this far past the wall's ends, for the same reason
FEATURE_HALF = 0.25
SPECK_AREA = 0.5
BAR_WIDTH = 0.8
BAR_OVERLAP = 0.2
MAX_ROUNDS = 6  # of joining islands: a bar can end on another island, which the next round joins
LED_PLANE_MARGIN = 0.5
PROBE_RADIUS = 0.05
BAR_SLACK = 0.05  # around a bar, so its edges do not count as thin lines

# What the page warns about in the picture; the two dark limits and the covered share are the folding lamps' own.
CROP_SHARE = 0.05
COVERED_SHARE = 0.1
DARK_SHARES = (0.1, 0.9)

# The back panel.
GROOVE_WIDTH = 1.2
BACK_MARGIN = 10.0  # the band outside the groove
SCREW_HOLE = 4.0
SCREW_INSET = 15.0
PHOTO_POCKET = 0.4
CIRCLE_SEGMENTS = 32
WIRE_HOLE = 2.0
CHANNEL_WIDTH, CHANNEL_DEPTH = 3.0, 1.2
CUT = 0.1  # cutters run this far past a face

# The LED handle: a stem below the axis and a hook that reaches over it.
STEM_WIDTH = 1.6
STEM_NEAR, STEM_FAR = 5.0, 10.0  # distances below the axis
SOCKET_DEPTH = 2.0
SOCKET_CLEARANCE = 0.15
LED_DEPTH = 0.8  # the chip hangs this far under the hook, so its face is at led_height
HOOK_THICKNESS = 1.5
HOOK_PAST_AXIS = 2.5
WIRE_Y = -12.5  # below the stem: a hole behind it would be closed by the seated stem
BAFFLE_SIDE, BAFFLE_THICKNESS = 12.0, 1.0
LEAD_STEP_CM = 5  # LEDs are sold with leads of 20, 30 or 50 cm; finer numbers would not help

# The marks in each wall's hidden foot: OUT, then one to four dots.
FOOT_LETTERS = Size(height=1.2, width=0.9, stroke=0.42, gap=0.35)
FOOT_MIDDLE = 2.25
DOT_RADIUS = 0.45
DOT_SPACING = 1.4
DOTS_GAP = 3.0

VIEW_SIMPLIFY_MM = 0.05
VIEW_GAP_MM = 6.0

WALL_IDS = ("bottom", "right", "top", "left")
PART_NAMES = {
    "bottom": "Wall 1 (bottom)", "right": "Wall 2 (right)", "top": "Wall 3 (top)", "left": "Wall 4 (left)",
    "back": "Back panel", "handle": "LED handle", "baffle": "LED shade",
}

# The one wording for what nobody has tried, wherever the box is chosen or described (the page, the guide, README, docs).
BOX_NEW = "New, not yet printed."
BOX_OPEN_QUESTIONS = "Nobody has checked yet whether the 1 mm walls stand firmly in the groove, whether the handle holds the LED, or how the light looks on a wall."

BAD_BOX = "The box settings did not arrive complete. Choose the rectangular box again."
BAD_NUMBER = "{name} must be between {low:g} and {high:g} mm."
BAD_WALL_SIZE = "Shadow long side must be 50, 70 or 100 cm."
BAD_BAFFLE = "LED shade must be on or off."
LOOSE_WALL = "{name} has a piece that nothing can hold. Move \"What counts as dark\" in step 1, or pick a simpler picture."


@dataclass(frozen=True)
class BoxOptions:
    width_mm: float
    height_mm: float
    depth_mm: float = DEFAULT_DEPTH_MM
    wall_cm: int = DEFAULT_WALL_CM
    baffle: bool = False
    min_line_mm: float | None = None  # lines narrower than this are thickened to it


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _length(data: dict, key: str, default: float | None, limits: tuple, name: str) -> float | None:
    """The default stands in only for a missing value: a zero or a text is the user's mistake to see."""
    value = data.get(key)
    if value is None:
        return default
    if not _is_number(value) or not limits[0] <= value <= limits[1]:
        raise ValueError(BAD_NUMBER.format(name=name, low=limits[0], high=limits[1]))
    return float(value)


def box_options_from(data: dict | None, landscape: bool) -> BoxOptions:
    data = {} if data is None else data
    if not isinstance(data, dict):
        raise ValueError(BAD_BOX)
    width, height = (LONG_SIDE_MM, SHORT_SIDE_MM) if landscape else (SHORT_SIDE_MM, LONG_SIDE_MM)
    wall_cm = DEFAULT_WALL_CM if data.get("wall_cm") is None else data["wall_cm"]
    if not _is_number(wall_cm) or wall_cm not in WALL_SIZES_CM:
        raise ValueError(BAD_WALL_SIZE)
    baffle = False if data.get("baffle") is None else data["baffle"]
    if not isinstance(baffle, bool):
        raise ValueError(BAD_BAFFLE)
    return BoxOptions(
        width_mm=_length(data, "width_mm", width, SIDE_RANGE_MM, "Inside width"),
        height_mm=_length(data, "height_mm", height, SIDE_RANGE_MM, "Inside height"),
        depth_mm=_length(data, "depth_mm", DEFAULT_DEPTH_MM, DEPTH_RANGE_MM, "Depth"),
        wall_cm=int(wall_cm), baffle=baffle,
        min_line_mm=_length(data, "min_line_mm", None, MIN_LINE_RANGE_MM, "Thinnest line"),
    )


@dataclass(frozen=True)
class Box:
    """The box's inside and its light; the walls and the picture on the room wall follow from these."""
    half_x: float
    half_y: float
    led_height: float
    magnification: float  # the picture's size over the box's inside

    @property
    def frame_z(self) -> float:
        """Where each wall's rim begins: its shadow is the picture's edge."""
        return self.led_height * (1 - 1 / self.magnification)

    @property
    def frame_half(self) -> tuple:
        return self.half_x * self.magnification, self.half_y * self.magnification

    @property
    def back_half(self) -> tuple:
        """The back panel's half size, the outermost part of the lamp."""
        extra = GROOVE_WIDTH + BACK_MARGIN
        return self.half_x + extra, self.half_y + extra

    def apothem(self, index: int) -> float:
        """From the axis to the wall's inner face."""
        return self.half_y if index in (BOTTOM, TOP) else self.half_x

    def open_half_width(self, index: int) -> float:
        """Half the span the light reaches: between the neighboring walls."""
        return self.half_x if index in (BOTTOM, TOP) else self.half_y

    def wall_half_width(self, index: int) -> float:
        """Half the printed length: the side walls run past the corners and cover the others' ends."""
        return self.open_half_width(index) + (WALL_THICKNESS if index in (LEFT, RIGHT) else 0.0)

    def scale(self, z):
        """How much a wall point at height z grows on its way to the room wall."""
        return self.led_height / (self.led_height - np.asarray(z, dtype=float))

    def rim_top(self, index: int) -> float:
        """The wall's open edge. The far walls get RIM_WIDTH, the near ones the rim whose shadow is as wide."""
        line_width = max(self.half_x, self.half_y) * (float(self.scale(self.frame_z + RIM_WIDTH)) - self.magnification)
        return self.led_height * (1 - 1 / (self.magnification + line_width / self.apothem(index)))

    def wall_point(self, index: int, u, z) -> tuple:
        """Room wall x, y of the shadow of wall point(s) (u, z); u runs counterclockwise around the axis."""
        angle = math.radians(FIRST_WALL_DEGREES + index * 360.0 / len(WALLS))
        outward, along = self.apothem(index) * self.scale(z), np.asarray(u, dtype=float) * self.scale(z)
        return outward * math.cos(angle) - along * math.sin(angle), outward * math.sin(angle) + along * math.cos(angle)


def make_box(options: BoxOptions) -> Box:
    long_side, short_side = max(options.width_mm, options.height_mm), min(options.width_mm, options.height_mm)
    magnification = options.wall_cm * 10 / long_side
    highest_rim = RIM_WIDTH * long_side / short_side  # a little more than the near walls' rim needs, see rim_top
    frame_z = BACK_THICKNESS + options.depth_mm - highest_rim
    led_height = frame_z * magnification / (magnification - 1)
    return Box(options.width_mm / 2, options.height_mm / 2, led_height, magnification)


def lead_length_cm(box: Box) -> int:
    """How long the LED's leads must be: along the stem, down the rear channel and on to the resistor, in steps of LEAD_STEP_CM."""
    inside_mm = box.led_height + box.back_half[1]
    return max(SHORTEST_LEADS_CM, LEAD_STEP_CM * math.ceil((inside_mm / 10 + LEADS_BELOW_CM) / LEAD_STEP_CM))


def crop_pixel_mm(box: Box, width_px: int, height_px: int) -> float:
    """The size of a picture pixel on the room wall: the picture covers the frame, and what sticks out is cropped."""
    return max(2 * box.frame_half[0] / width_px, 2 * box.frame_half[1] / height_px)


# --- The walls' outlines, in (u along the wall, z from the room wall) ---


@dataclass(frozen=True)
class WallSection:
    index: int
    outline: CrossSection
    islands: int  # floating pieces that got a bar
    bars: list  # each a (CrossSection, (u, z) where it crosses the light)
    lost: list = field(default_factory=list)  # what of the picture is too thin to print


def _strip(half_width: float, low: float, high: float) -> CrossSection:
    return CrossSection.square((2 * half_width, high - low)).translate((-half_width, low))


def _grid(box: Box, index: int) -> tuple:
    """u and z of the samples, z falling, so the rows run downward like a picture's."""
    traced_top = box.frame_z + TRACE_MARGIN
    columns = math.ceil(2 * (box.wall_half_width(index) + END_MARGIN) / GRID_MM) + 1
    rows = math.ceil((traced_top - FOOT_BOTTOM) / GRID_MM) + 1
    return (np.arange(columns) - (columns - 1) / 2) * GRID_MM, traced_top - np.arange(rows) * GRID_MM


def _darkness(box: Box, index: int, u: np.ndarray, z: np.ndarray, sample) -> np.ndarray:
    """The picture's darkness each wall point stands for; 1 where the wall is solid whatever the picture says.

    Past the open span the picture's edge column goes on: tracing through the ends keeps a piece from
    being joined only by material the final clip takes away.
    """
    uu, zz = np.meshgrid(u, z)
    open_half = box.open_half_width(index)
    # Half a grid step of slack: a sample row lies on the frame line itself, and rounding must not thin the rim.
    solid = (zz <= FOOT_TOP) | (zz >= box.frame_z - GRID_MM / 2)
    if box.wall_half_width(index) > open_half:
        solid |= np.abs(uu) > open_half
    darkness = np.ones_like(uu)
    x, y = box.wall_point(index, np.clip(uu, -open_half, open_half)[~solid], zz[~solid])
    darkness[~solid] = sample(x, y)
    return darkness


def _part_at(parts: list, point: tuple) -> int | None:
    probe = CrossSection.circle(PROBE_RADIUS, 8).translate(point)
    return next((i for i, part in enumerate(parts) if not (part ^ probe).is_empty()), None)


def _bar(u: float, z_from: float, z_to: float) -> CrossSection:
    low, high = min(z_from, z_to) - BAR_OVERLAP, max(z_from, z_to) + BAR_OVERLAP
    return CrossSection.square((BAR_WIDTH, high - low)).translate((u - BAR_WIDTH / 2, low))


def _shadow_length(box: Box, z_low: float, z_high: float) -> float:
    """How long a bar from z_low to z_high looks on the room wall, up to a factor all bars of a wall share."""
    top = min(z_high, box.led_height - LED_PLANE_MARGIN)
    return 1 / (box.led_height - top) - 1 / (box.led_height - z_low)


def _island_bar(box: Box, index: int, island: CrossSection) -> CrossSection:
    """From the island to the foot or to the rim, whichever leaves the shorter line on the room wall."""
    points = np.concatenate([np.asarray(polygon) for polygon in island.to_polygons()])
    low, high = points[np.argmin(points[:, 1])], points[np.argmax(points[:, 1])]
    if _shadow_length(box, FOOT_TOP, low[1]) <= _shadow_length(box, high[1], box.frame_z):
        return _bar(float(low[0]), float(low[1]), FOOT_BOTTOM + 0.5)
    return _bar(float(high[0]), float(high[1]), box.rim_top(index) - 0.5)


def _center(part: CrossSection) -> tuple:
    left, bottom, right, top = part.bounds()
    return (left + right) / 2, (bottom + top) / 2


def _gap_middle(bar: CrossSection, outline: CrossSection) -> tuple:
    """Where a bar crosses the light: along the rest of it, its shadow is lost in the picture's own."""
    return _center(max((bar - outline).decompose(), key=CrossSection.area, default=bar))


def _darkest_column(box: Box, index: int, u: np.ndarray, darkness: np.ndarray) -> float:
    """Where a bar from foot to rim shows least."""
    usable = np.abs(u) <= box.open_half_width(index) - BAR_WIDTH
    return float(u[np.argmax(np.where(usable, darkness.mean(axis=0), -1.0))])


def _connect(box: Box, index: int, outline: CrossSection, spare_column: float) -> WallSection:
    """Joins the foot to the rim, and every island to one of them."""
    top, bars, islands = box.rim_top(index), [], 0
    for _ in range(MAX_ROUNDS):
        parts = outline.decompose()
        if len(parts) <= 1:
            break
        foot, rim = _part_at(parts, (0.0, FOOT_BOTTOM + 0.3)), _part_at(parts, (0.0, top - 0.3))
        loose = [part for i, part in enumerate(parts) if i not in (foot, rim)]
        added = [_island_bar(box, index, part) for part in loose]
        if foot != rim:
            added.append(_bar(spare_column, FOOT_BOTTOM, top))
        bars, islands = bars + [(bar, _gap_middle(bar, outline)) for bar in added], islands + len(loose)
        outline = union_all([outline, *added])
    return WallSection(index, outline, islands, bars)


def wall_section(box: Box, index: int, sample, level: float, min_line: float | None = None) -> WallSection:
    """One wall's printable outline. It is clipped to the wall before islands are joined, and once more after.

    Clipping only at the end would cut off a joint that runs past the wall's end and leave a loose piece.
    """
    u, z = _grid(box, index)
    darkness = _darkness(box, index, u, z, sample)
    middle = (z[0] + z[-1]) / 2  # trace() centers its loops on the grid
    loops = [loop + np.array([0.0, middle]) for loop in trace(darkness, level, GRID_MM)]
    half, top = box.wall_half_width(index), box.rim_top(index)
    solid_foot, solid_rim = _strip(half, FOOT_BOTTOM, FOOT_TOP), _strip(half, box.frame_z + TRACE_MARGIN / 2, top)
    traced = union_all([clean_section(loops, FEATURE_HALF, SPECK_AREA), solid_foot, solid_rim])
    lit = _strip(box.open_half_width(index), FOOT_TOP + LIT_INSET, box.frame_z - LIT_INSET)
    lost = lost_parts(traced_section(loops), traced, lit)
    if min_line:
        traced = thicken(traced, min_line)
    wall = _strip(half, FOOT_BOTTOM, top)
    joined = _connect(box, index, traced ^ wall, _darkest_column(box, index, u, darkness))
    outline = joined.outline ^ wall
    if len(outline.decompose()) != 1:
        raise ValueError(LOOSE_WALL.format(name=PART_NAMES[WALL_IDS[index]]))
    return WallSection(index, outline, joined.islands, joined.bars, lost)


def box_sections(box: Box, sample, level: float, min_line: float | None = None) -> list:
    return [wall_section(box, index, sample, level, min_line) for index in WALLS]


# --- What the page draws ---


def shadow_loops(box: Box, sections: list) -> list:
    """The walls' material between the hidden foot and the rim, projected onto the room wall."""
    loops = []
    for section in sections:
        # The side walls' ends lie behind their neighbors: projected, they would draw a false line at each corner.
        lit = _strip(box.open_half_width(section.index), FOOT_TOP, box.rim_top(section.index))
        for polygon in (section.outline.simplify(VIEW_SIMPLIFY_MM) ^ lit).to_polygons():
            points = np.asarray(polygon)
            loops.append(np.round(np.column_stack(box.wall_point(section.index, points[:, 0], points[:, 1])), 1).tolist())
    return loops


def _flat_middles(box: Box) -> list:
    """Where each wall's middle is in the flat view."""
    middles, left = [], 0.0
    for index in WALLS:
        half = box.wall_half_width(index)
        middles.append(left + half)
        left += 2 * half + VIEW_GAP_MM
    return middles


def flat_view(box: Box, sections: list) -> dict:
    """The four walls side by side, each seen from outside with its foot down, as they lie on the plate."""
    loops, labels, middles = [], [], _flat_middles(box)
    for section, middle in zip(sections, middles):
        for polygon in section.outline.simplify(VIEW_SIMPLIFY_MM).to_polygons():
            loops.append(np.round(np.asarray(polygon) + (middle, 0.0), 1).tolist())
        labels.append({"text": PART_NAMES[WALL_IDS[section.index]], "x": round(middle, 1)})
    right = middles[-1] + box.wall_half_width(WALLS[-1])
    return {"loops": loops, "folds": [], "labels": labels, "left": 0.0, "right": round(right, 1),
            "bottom": FOOT_BOTTOM, "top": round(max(box.rim_top(index) for index in WALLS), 1)}


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _spot(box: Box, middles: list, index: int, at: tuple) -> dict:
    """A place to highlight: on the four walls laid flat, and where its shadow lands on the room wall."""
    u, z = at[0], min(at[1], box.rim_top(index))
    x, y = box.wall_point(index, u, z)
    return {"panel": index, "part": [round(u + middles[index], 1), round(z, 1)], "wall": [round(float(x), 1), round(float(y), 1)]}


def _parts_check(box: Box, sections: list) -> dict:
    islands, middles = sum(s.islands for s in sections), _flat_middles(box)
    items = [_spot(box, middles, s.index, spot) for s in sections for _, spot in s.bars]
    text = f"{_count(islands, 'floating piece')} joined. " if islands else "Nothing floats. "
    if items:
        text += (f"{_count(len(items), 'bar')}, {BAR_WIDTH:g} mm wide, {'keeps' if len(items) == 1 else 'keep'} every wall in one piece."
                 " On the wall a bar is a thin line pointing away from the box.")
    return {"id": "parts", "title": "Floating islands", "status": "ok", "text": text, "items": items, "fix": None}


def _thin_check(box: Box, sections: list, nozzle_mm: float) -> dict:
    """Bars, rims and the side walls' ends do not count: they are 0.8 and 1 mm on purpose, and thickening would not change them."""
    limit, middles, items = round(LINES_PER_THIN_LIMIT * nozzle_mm, ROUND), _flat_middles(box), []
    for section in sections:
        half, open_half, top = box.wall_half_width(section.index), box.open_half_width(section.index), box.rim_top(section.index)
        frame = _strip(half, FOOT_BOTTOM, top) - _strip(open_half, FOOT_BOTTOM, box.frame_z)
        planned = union_all([frame, *(bar for bar, _ in section.bars)]).offset(BAR_SLACK, JoinType.Miter)
        thin = [part for part in (thin_parts(section.outline, limit) - planned).decompose() if part.area() >= limit * limit]
        items += [_spot(box, middles, section.index, _center(part)) for part in thin]
    found = {"id": "thin", "title": "Thin bridges", "items": items, "fix": None}
    if not items:
        return {**found, "status": "ok", "text": f"Nothing is narrower than {limit:g} mm (two lines of the {nozzle_mm:g} mm nozzle)."}
    text = (f"{_count(len(items), 'spot')} narrower than {limit:g} mm (two lines of the {nozzle_mm:g} mm nozzle)."
            " They snap easily when you lift a 1 mm wall off the plate. Thickening makes them a little bolder on the wall.")
    return {**found, "status": "warn", "text": text, "fix": {"label": f"Thicken to {limit:g} mm", "set": {"min_line_mm": limit}}}


def _lost_in_walls(box: Box, sections: list) -> list:
    middles, found = _flat_middles(box), []
    for section in sections:
        pieces = lost_pieces(section.lost, lambda u, z, index=section.index: box.wall_point(index, u, z), 2 * max(box.frame_half))
        found += [(_spot(box, middles, section.index, spot), share) for spot, share in pieces]
    return found


def picture_on_wall(box: Box, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Where the room wall shows the picture: inside the lit frame, outside the box's own back panel."""
    lit = (np.abs(x) <= box.frame_half[0]) & (np.abs(y) <= box.frame_half[1])
    return lit & ~((np.abs(x) <= box.back_half[0]) & (np.abs(y) <= box.back_half[1]))


def box_checks(box: Box, sections: list, nozzle_mm: float, vanished: list = ()) -> list:
    """Can the walls be printed: what floated and how it is held, what is too thin, and what is left out for it.

    `vanished`: the lines smoothing took away, from hairlines.vanished_lines.
    """
    lost = _lost_in_walls(box, sections) + lost_before_tracing(vanished, 2 * max(box.frame_half))
    return with_lost([_parts_check(box, sections), _thin_check(box, sections, nozzle_mm)], lost)


# --- What the box does to the picture ---


def handle_shadow_cm(box: Box) -> int:
    """How wide the handle's stem darkens the picture at its lower edge. It is said, not drawn."""
    return round(STEM_WIDTH / STEM_NEAR * box.frame_half[1] / 10)


def _notice(name: str, title: str, text: str) -> dict:
    return {"id": name, "title": title, "status": "warn", "text": text}


def _crop_notice(box: Box, size_mm: tuple) -> list:
    """`size_mm` is the picture's size on the room wall; it covers the lit rectangle, so only one side can stick out."""
    shares = [1 - 2 * half / side for half, side in zip(box.frame_half, size_mm)]
    lost = max(shares)
    if lost < CROP_SHARE:
        return []
    sides = "left and right" if shares[0] > shares[1] else "top and bottom"
    return [_notice("crop", "Part of the picture is cut off", f"The box has other proportions than your picture, so {lost:.0%} of it is cut away, half at the {sides} each.")]


def picture_notices(box: Box, mask: np.ndarray, pixel_mm: float) -> list:
    """What of the picture does not reach the wall: cut off, hidden by the box, or without enough light or shadow."""
    rows, cols = np.indices(mask.shape)
    x, y = (cols - (mask.shape[1] - 1) / 2) * pixel_mm, ((mask.shape[0] - 1) / 2 - rows) * pixel_mm
    lit = (np.abs(x) <= box.frame_half[0]) & (np.abs(y) <= box.frame_half[1])
    behind = (np.abs(x) <= box.back_half[0]) & (np.abs(y) <= box.back_half[1])
    found = _crop_notice(box, (mask.shape[1] * pixel_mm, mask.shape[0] * pixel_mm))
    edges = outline_pixels(mask) * lit
    hidden = float(edges[behind].sum() / edges.sum()) if edges.any() else 0.0
    if hidden >= COVERED_SHARE:
        found.append(_notice("covered", "Part of the picture is behind the box", f"The box hangs in the middle and hides about {hidden:.0%} of the picture's outline. A larger shadow or a smaller box hides less; a picture with a plain middle loses nothing."))
    dark = float(mask[lit & ~behind].mean())
    if not DARK_SHARES[0] <= dark <= DARK_SHARES[1]:
        title, advice = (("Hardly any shadow", "Use a bolder picture, or swap light and shadow in step 1.") if dark < DARK_SHARES[0]
                         else ("Hardly any light", "Swap light and shadow in step 1, or pick a picture with more white around the subject."))
        found.append(_notice("dark", title, f"{dark:.0%} of the lit area is shadow. {advice}"))
    return found


# --- The solids ---


def _rectangle(half_x: float, half_y: float) -> CrossSection:
    return CrossSection.square((2 * half_x, 2 * half_y), center=True)


def groove_ring(box: Box) -> CrossSection:
    """Outward from the inside's rectangle, where the walls stand."""
    return _rectangle(box.half_x + GROOVE_WIDTH, box.half_y + GROOVE_WIDTH) - _rectangle(box.half_x, box.half_y)


def screw_points(box: Box) -> list:
    y = box.half_y + GROOVE_WIDTH + BACK_MARGIN / 2
    x = box.half_x - SCREW_INSET if box.half_x > box.half_y else box.half_x / 2
    return [(-x, y), (x, y)]


def _socket(clearance: float) -> CrossSection:
    width, length = STEM_WIDTH + 2 * clearance, STEM_FAR - STEM_NEAR + 2 * clearance
    return CrossSection.square((width, length)).translate((-width / 2, -STEM_FAR - clearance))


def _cutter(section: CrossSection, depth: float) -> Manifold:
    """Cuts `section` this deep into the back panel's inner face."""
    return Manifold.extrude(section, depth + CUT).translate((0.0, 0.0, BACK_THICKNESS - depth))


def back_solid(box: Box) -> Manifold:
    """Inner face up. The wire goes through beside the stem and down a channel in the rear face to the lower edge."""
    holes = union_all([CrossSection.circle(SCREW_HOLE / 2, CIRCLE_SEGMENTS).translate(point) for point in screw_points(box)]
                      + [CrossSection.circle(WIRE_HOLE / 2, CIRCLE_SEGMENTS).translate((0.0, WIRE_Y))])
    panel = Manifold.extrude(_rectangle(*box.back_half) - holes, BACK_THICKNESS)
    lower_edge = -box.back_half[1] - 1.0
    channel_end = WIRE_Y + WIRE_HOLE / 2
    channel = Manifold.cube((CHANNEL_WIDTH, channel_end - lower_edge, CHANNEL_DEPTH + CUT)).translate((-CHANNEL_WIDTH / 2, lower_edge, -CUT))
    return (panel - _cutter(groove_ring(box), GROOVE_DEPTH) - _cutter(_rectangle(box.half_x, box.half_y), PHOTO_POCKET)
            - _cutter(_socket(SOCKET_CLEARANCE), SOCKET_DEPTH) - channel)


def handle_profile(box: Box) -> CrossSection:
    """The handle lying on its side: x is the height above the back panel's inner face, y the lamp's own y."""
    hook = box.led_height - BACK_THICKNESS + LED_DEPTH
    stem = CrossSection.square((hook + HOOK_THICKNESS + SOCKET_DEPTH, STEM_FAR - STEM_NEAR)).translate((-SOCKET_DEPTH, -STEM_FAR))
    return stem + CrossSection.square((HOOK_THICKNESS, STEM_FAR + HOOK_PAST_AXIS)).translate((hook, -STEM_FAR))


def handle_solid(box: Box) -> Manifold:
    return Manifold.extrude(handle_profile(box), STEM_WIDTH)


def baffle_solid() -> Manifold:
    """Glued on the hook's room side: it keeps the chip's glare out of the viewer's eyes."""
    return Manifold.cube((BAFFLE_SIDE, BAFFLE_SIDE, BAFFLE_THICKNESS), center=True)


def _wall_marks(index: int) -> CrossSection:
    text = word("OUT", 0.0, FOOT_MIDDLE, FOOT_LETTERS)
    first_dot = text.bounds()[2] + DOTS_GAP
    dots = [CrossSection.circle(DOT_RADIUS, CIRCLE_SEGMENTS).translate((first_dot + k * DOT_SPACING, FOOT_MIDDLE)) for k in range(index + 1)]
    return union_all([text, *dots])


def wall_solid(section: WallSection) -> Manifold:
    """Outer face up: u runs to the right with the foot down when the wall is seen from outside."""
    return engraved(Manifold.extrude(section.outline, WALL_THICKNESS), [_wall_marks(section.index)], WALL_THICKNESS)


def box_solids(box: Box, sections: list, baffle: bool) -> dict:
    """Every part by its ID, in the order they are named to the user."""
    solids = {WALL_IDS[section.index]: wall_solid(section) for section in sections}
    solids.update(back=back_solid(box), handle=handle_solid(box))
    if baffle:
        solids["baffle"] = baffle_solid()
    return solids


def part_sizes(options: BoxOptions) -> dict:
    """(width, height) on the plate of every part by its ID, as box_solids makes them, without making them."""
    box = make_box(options)
    sizes = {WALL_IDS[index]: (2 * box.wall_half_width(index), box.rim_top(index) - FOOT_BOTTOM) for index in WALLS}
    left, low, right, high = handle_profile(box).bounds()
    sizes.update(back=(2 * box.back_half[0], 2 * box.back_half[1]), handle=(right - left, high - low))
    if options.baffle:
        sizes["baffle"] = (BAFFLE_SIDE, BAFFLE_SIDE)
    return sizes


def plate_order(options: BoxOptions) -> list:
    """The walls as (ID, degrees): long, short, long, short, the short ones turned to stand beside the long ones."""
    across, upright = ("bottom", "top"), ("left", "right")
    longs, shorts = (upright, across) if options.height_mm + 2 * WALL_THICKNESS >= options.width_mm else (across, upright)
    return [(longs[0], 0), (shorts[0], 90), (longs[1], 0), (shorts[1], 90)]
