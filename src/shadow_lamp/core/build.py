"""One build: the page's pixels in, the lamp's parts, the preview and the checks out. Plain data only."""
from __future__ import annotations

import base64
import dataclasses
import math
from collections import namedtuple

import numpy as np
from manifold3d import Manifold

from .box import (
    BACK_THICKNESS, BOX_SHAPE, EMITTER_MM, PART_NAMES, WALL_IDS, BoxOptions, box_checks, box_options_from, box_sections, box_solids,
    crop_pixel_mm, flat_view, handle_shadow_cm, lead_length_cm, make_box, picture_notices, picture_on_wall, shadow_loops,
)
from .checks import lost_before_tracing, lost_in_panels, wall_checks, with_lost
from .fit import fit_report
from .front import (
    BEZEL, COLLAR, FRONT_PART_NAMES, NO_PHOTO, PANEL, PANEL_LAYER, FrontSpec, bezel_solid, collar_solid, front_sizes, front_spec, lit_preview,
    panel_bodies, panel_mesh, parse_front, solid_arrays,
)
from .hairlines import vanished_lines
from .image import darkness_field, gaussian_blur
from .lithophane.color import COLOR_LAYER_HEIGHT
from .optics import DEFAULT_LAMP, DEFAULT_LIGHT_HEIGHT, FRAME_RADIUS, LAMPS, LIGHT_HEIGHTS, Lamp, edge_brightness, penumbra
from .panels import facet_shape, folding_strip, loose_pieces, outer_half_width, panel_pitch, piece_ranges
from .parts import DEFAULT_KIT_WINDOW_MM, KIT_WINDOWS_MM, base_solid, kit_cap_solid, outer_radius
from .placement import CLEAR_CROP, clamp_center, clear_spot, dark_share, hidden_outline, outside_light, suggest_center
from .size import lamp_width_mm, largest_radius, reach, size_limits_cm
from .walls import GROOVE_DEPTH, WALL_BOTTOM, Cleanup, wall_loops, wall_outline
from .walls import field as panel_darkness

MeshData = namedtuple("MeshData", "vertices triangles")
CIRCLE_SIZES_CM = (35, 50, 65)  # presets for the lit circle's diameter; any width within size_limits_cm is allowed
DEFAULT_CIRCLE_CM = 50
DEFAULT_NOZZLE_MM = 0.4
NOZZLE_RANGE_MM = (0.2, 1.0)
BAR_RANGE_MM = (0.3, 2.0)
FRAMES = ("circle", "rectangle")  # the lit area: a circle, or the picture's own rectangle (a framed lamp)
SMOOTHING_MM = 1.0  # blur on the wall before tracing: removes the spikes a noisy photo leaves
PREVIEW_REACH_FACTOR = 1.3  # the preview projects the walls this far past the lit circle
PREVIEW_SIMPLIFY_MM = 0.05  # on the panel
PART_VIEW_SIMPLIFY_MM = 0.1
PART_VIEW_GAP_MM = 3.0  # between panels in the flat view
LOW_RESOLUTION_PX = 300
DARK_SPOT_SHARE = 0.6
COVERED_OUTLINE_SHARE = 0.1  # with more of the outline than this behind the lamp, a letter or a face can go missing
CLEARER_FACTOR = 0.6  # another spot is offered only if it hides at most this share of what is hidden now
THUMBNAIL_STEP = 2
MAX_LAMP_SHIFT_SHARE = 0.2  # of the picture's long side; further out, too much of it leaves the lit circle

# Per-object slicer settings carried by the 3MF. Solid parts are opaque (sparse infill lets the
# kit's light glow through the cap); Arachne prints one-line bars as a single bead instead of
# dropping them, as a classic wall generator can.
SOLID = {"sparse_infill_density": "100%"}
PANEL_SETTINGS = {**SOLID, "wall_generator": "arachne"}
PHOTO_SETTINGS = {**PANEL_SETTINGS, "layer_height": f"{PANEL_LAYER:g}", "enable_support": "0"}  # its tones are thicknesses: fine layers draw more of them
COLOR_PHOTO_SETTINGS = {**PHOTO_SETTINGS, "layer_height": f"{COLOR_LAYER_HEIGHT:g}"}  # the color bands are whole layers of this height

LOW_RESOLUTION = "Low resolution picture: the shadow's outline will look soft. A picture of 600 px or more works best."
LIGHT_LAMP_SPOT = "The lamp sits on a light part of the picture, so its own dark spot will show. Drag a dark part of the picture under it."
COVERED_TITLE = "Part of the picture is behind the lamp"
COVERED = "About {share:.0%} of the picture's outline is hidden by the lamp's body, so it never reaches the wall. The match above leaves that area out."
COVERED_WAY_OUT = "In a wider shadow the lamp hides less."
COVERED_CROP = "No spot keeps the whole picture in the light: with the lamp moved aside, about {share:.0%} of its dark parts stay outside."
BAD_SIZE = "The picture data did not arrive complete. Pick the image again."
NOT_A_NUMBER = "What counts as dark is not a number. Set its slider again."
OUT_OF_SIZE = "The shadow can be between {low} and {high} cm wide with the light {height:g} mm from the wall."
HANDLE_SHADOW = "Not drawn: the LED handle darkens a wedge straight below the box, about {width} cm wide at the lower edge. Keep that part of the picture plain or dark."
LOOSE_PIECES = "{count} of the strip would come off when printed or folded. See Floating parts in the checks."


@dataclasses.dataclass(frozen=True)
class Request:
    width_px: int
    height_px: int
    gray: bytes
    alpha: bytes | None = None
    threshold: float | None = None
    invert: bool = False
    offset: tuple | None = None  # where the lamp sits in the picture, mm from its center (y up); None picks a spot
    circle_cm: float = DEFAULT_CIRCLE_CM
    window_mm: int = DEFAULT_KIT_WINDOW_MM  # the kit's window: sets the blur
    light_height: float = DEFAULT_LIGHT_HEIGHT  # mm from the wall; higher lights the circle more evenly, with taller walls
    nozzle_mm: float = DEFAULT_NOZZLE_MM  # judges thin lines and sets the fixes' widths
    # One nozzle line by default: narrower than the light's blur, a bar dims the wall a little instead
    # of drawing a dark line, and the 2 mm deep wall keeps even one line stiff.
    bar_mm: float | None = None
    min_line_mm: float | None = None  # thicken lines narrower than this
    drop_faint: bool = False  # leave out floating pieces too small to show
    shape: str = DEFAULT_LAMP
    frame: str = "circle"
    pieces: int = 1  # the strip is cut at corners into this many, for plates it does not fit in one
    box: BoxOptions | None = None  # set exactly when shape is BOX_SHAPE; the kit lamps' settings then mean nothing
    # A box's photo front; None is the open box. Outside the repr, which names a plate plan's revision.
    front: FrontSpec | None = dataclasses.field(default=None, repr=False)

    @property
    def frame_radius(self) -> float:
        return self.circle_cm * 10 / 2

    @property
    def lamp(self) -> Lamp:
        """The kit lamp's shape; a box has none."""
        return LAMPS[self.shape]

    @property
    def bar_width(self) -> float:
        return self.nozzle_mm if self.bar_mm is None else self.bar_mm

    def cleanup(self) -> Cleanup:
        return Cleanup(bar_width=self.bar_width, min_line=self.min_line_mm, faint_emitter=self.window_mm if self.drop_faint else None)


@dataclasses.dataclass(frozen=True)
class Part:
    name: str
    mesh: MeshData
    settings: dict = dataclasses.field(default_factory=dict)  # per-object slicer options
    # Set when the part prints in several filaments: its registered bodies, one per filament. `mesh` is then all of
    # them together, which is what the plate's planner measures.
    bodies: tuple = ()


@dataclasses.dataclass(frozen=True)
class Body:
    """One filament's share of a part, in the part's own coordinates."""
    name: str  # also what the 3MF writer finds its filament by
    mesh: MeshData


@dataclasses.dataclass
class Built:
    parts: list  # Part, in plate order: base, cap, then the panels
    preview: dict
    warnings: list


def _optional_float(value):
    return None if value in (None, "", "auto") else float(value)


def _cutoff(value) -> float | None:
    number = _optional_float(value)
    if number is not None and not math.isfinite(number):  # it would pass every comparison and blank the picture
        raise ValueError(NOT_A_NUMBER)
    return number


def _within(value: float, limits: tuple, name: str) -> float:
    if not limits[0] <= value <= limits[1]:
        raise ValueError(f"The {name} must be between {limits[0]:g} and {limits[1]:g} mm.")
    return value


def _choice(value, allowed: tuple, message: str):
    if value not in allowed:
        raise ValueError(message.format(value=value))
    return value


def request_from(data: dict, decode=bytes) -> Request:
    """`decode` turns the page's text fields into bytes (base64 on the page route)."""
    width, height = int(data["width"]), int(data["height"])
    if width < 1 or height < 1:
        raise ValueError(BAD_SIZE)
    gray = decode(data["gray"])
    alpha = decode(data["alpha"]) if data.get("alpha") else None
    if len(gray) != width * height or (alpha is not None and len(alpha) != width * height):
        raise ValueError(BAD_SIZE)
    shared = dict(
        width_px=width, height_px=height, gray=gray, alpha=alpha,
        threshold=_cutoff(data.get("threshold")), invert=bool(data.get("invert")),
        nozzle_mm=_within(float(data.get("nozzle_mm") or DEFAULT_NOZZLE_MM), NOZZLE_RANGE_MM, "nozzle"),
    )
    if data.get("shape") == BOX_SHAPE:  # before the kit's own settings: a stale one must not refuse a box
        return _box_request(data, shared, decode)
    return _kit_request(data, shared)


def _box_request(data: dict, shared: dict, decode) -> Request:
    options = box_options_from(data.get("box"), landscape=shared["width_px"] > shared["height_px"])
    front = front_spec(make_box(options), parse_front(data.get("front"), decode))
    if front is not None:  # the panel hides the light, and the LED shade would only dim it
        options = dataclasses.replace(options, baffle=False)
    return Request(**shared, shape=BOX_SHAPE, box=options, front=front)


def _kit_request(data: dict, shared: dict) -> Request:
    offset = data.get("offset")
    window_mm = _choice(int(data.get("window_mm") or DEFAULT_KIT_WINDOW_MM), KIT_WINDOWS_MM, "Unknown window size: {value} mm")
    light_height = _choice(float(data.get("light_height_mm") or DEFAULT_LIGHT_HEIGHT), LIGHT_HEIGHTS, "Unknown light height: {value:g} mm")
    shape = _choice(str(data.get("shape") or DEFAULT_LAMP), tuple(LAMPS), "Unknown lamp shape: {value}")
    frame = _choice(str(data.get("frame") or FRAMES[0]), FRAMES, "Unknown lit area: {value}")
    circle_cm = float(data.get("circle_cm") or DEFAULT_CIRCLE_CM)
    low, high = size_limits_cm(light_height, LAMPS[shape])
    if not low <= circle_cm <= high:
        raise ValueError(OUT_OF_SIZE.format(low=low, high=high, height=light_height))
    min_line = _optional_float(data.get("min_line_mm"))
    return Request(
        **shared,
        offset=None if offset is None else (float(offset[0]), float(offset[1])), circle_cm=circle_cm,
        window_mm=window_mm, light_height=light_height,
        bar_mm=None if _optional_float(data.get("bar_mm")) is None else _within(float(data["bar_mm"]), BAR_RANGE_MM, "bar width"),
        min_line_mm=None if min_line is None else _within(min_line, (0.4, 2.0), "thickest line"),
        drop_faint=bool(data.get("drop_faint")), shape=shape, frame=frame,
    )


def picture_size(width_px: int, height_px: int, frame_radius: float = FRAME_RADIUS) -> tuple:
    """The picture's size on the wall in mm: the long side fills the lit circle's diameter."""
    scale = 2 * frame_radius / max(width_px, height_px)
    return width_px * scale, height_px * scale


def sampler(field: np.ndarray, pixel_mm: float, lamp: tuple):
    """darkness(x, y) at wall points (mm from the lamp, y up); outside the picture it is light."""
    rows, cols = field.shape

    def darkness(x, y):
        col = (np.asarray(x) + lamp[0]) / pixel_mm + (cols - 1) / 2
        row = (rows - 1) / 2 - (np.asarray(y) + lamp[1]) / pixel_mm
        inside = (col >= 0) & (col <= cols - 1) & (row >= 0) & (row <= rows - 1)
        c, r = np.clip(col, 0, cols - 1), np.clip(row, 0, rows - 1)
        c0, r0 = np.minimum(c.astype(int), cols - 2 if cols > 1 else 0), np.minimum(r.astype(int), rows - 2 if rows > 1 else 0)
        fc, fr = c - c0, r - r0
        c1, r1 = np.minimum(c0 + 1, cols - 1), np.minimum(r0 + 1, rows - 1)
        top = field[r0, c0] * (1 - fc) + field[r0, c1] * fc
        bottom = field[r1, c0] * (1 - fc) + field[r1, c1] * fc
        return np.where(inside, top * (1 - fr) + bottom * fr, 0.0)

    return darkness


def to_mesh(solid: Manifold) -> MeshData:
    """Centered on the origin, standing on z = 0, as the 3MF places it."""
    left, front, low, right, back, _ = solid.bounding_box()
    placed = solid.translate((-(left + right) / 2, -(front + back) / 2, -low))
    return MeshData(*solid_arrays(placed))


def joined_mesh(meshes: list) -> MeshData:
    """Several meshes as one list of triangles, each still a closed solid of its own."""
    starts = np.cumsum([0, *(len(mesh.vertices) for mesh in meshes[:-1])])
    return MeshData(np.concatenate([mesh.vertices for mesh in meshes]), np.concatenate([mesh.triangles + start for mesh, start in zip(meshes, starts)]))


def _fields(request: Request) -> tuple:
    shape = (request.height_px, request.width_px)
    gray = np.frombuffer(request.gray, np.uint8).reshape(shape) / 255.0
    alpha = None if request.alpha is None else np.frombuffer(request.alpha, np.uint8).reshape(shape) / 255.0
    see_through = request.alpha is not None and min(request.alpha) < 128
    return darkness_field(gray, alpha, request.threshold, request.invert, see_through)


def _panel_offset(index: int, lamp: Lamp) -> float:
    """x of panel `index`'s middle in the flat view: panels side by side, as seen from inside."""
    return index * (2 * outer_half_width(lamp) + PART_VIEW_GAP_MM)


def rectangle_frame(size_mm: tuple, lamp_at: tuple):
    """distance(direction) from the lamp to the picture's edge: the lit area of a framed lamp."""
    left, right = -size_mm[0] / 2 - lamp_at[0], size_mm[0] / 2 - lamp_at[0]
    bottom, top = -size_mm[1] / 2 - lamp_at[1], size_mm[1] / 2 - lamp_at[1]

    def distance(direction):
        cos, sin = np.cos(direction), np.sin(direction)
        with np.errstate(divide="ignore", invalid="ignore"):
            across = np.where(cos > 1e-9, right / cos, np.where(cos < -1e-9, left / cos, np.inf))
            along = np.where(sin > 1e-9, top / sin, np.where(sin < -1e-9, bottom / sin, np.inf))
        return np.minimum(across, along)

    return distance, (left, bottom, right, top)


def _frame(request: Request, size_mm: tuple, lamp_at: tuple):
    """(distance(direction) or None for the circle, preview description, farthest reach) of the lit area."""
    limit = largest_radius(request.light_height, request.lamp)
    if request.frame == "circle":
        return None, {"kind": "circle"}, request.frame_radius
    distance, rect = rectangle_frame(size_mm, lamp_at)
    farthest = min(limit, float(np.max(np.hypot([rect[0], rect[2]], [rect[1], rect[3]]))))
    return (lambda direction: np.minimum(distance(direction), limit)), {"kind": "rectangle", "rect": [round(v, 1) for v in rect]}, farthest


def _picture_shows(x: np.ndarray, y: np.ndarray, hidden: float, reach_mm: float, lit) -> np.ndarray:
    """Where the room wall shows the picture: outside the lamp's own disc, inside the lit area."""
    distance = np.hypot(x, y)
    return (distance > hidden) & (distance <= reach_mm if lit is None else lit(x, y))


def _panels(request: Request, sample, level: float, frame) -> list:
    """(shape, WallOutline, flat-view offset) for each panel of the lamp."""
    lamp, panels = request.lamp, []
    for index in range(lamp.sides):
        shape = facet_shape(index, request.frame_radius, request.light_height, request.cleanup(), lamp, frame)
        panels.append((shape, wall_outline(shape, panel_darkness(shape, sample), level), _panel_offset(index, lamp)))
    return panels


def _wall_loops(panels: list, reach_mm: float, lamp: Lamp) -> list:
    """The panels' outlines projected onto the room wall, as the preview draws them."""
    loops = []
    for shape, wall, _ in panels:
        loops += wall_loops(shape, wall.outline.simplify(PREVIEW_SIMPLIFY_MM), PREVIEW_REACH_FACTOR * reach_mm, lamp.apothem)
    return loops


def _part_view(panels: list, lamp: Lamp) -> dict:
    """The panels laid flat side by side, for the checks' highlights."""
    loops = []
    for _, wall, offset in panels:
        for polygon in wall.outline.simplify(PART_VIEW_SIMPLIFY_MM).to_polygons():
            loops.append(np.round(np.asarray(polygon) + (offset, 0.0), 1).tolist())
    half = outer_half_width(lamp)
    edges = [(offset + wall.outline.bounds()[0], offset + wall.outline.bounds()[2]) for _, wall, offset in panels]
    folds = [[round(before[1], 1), round(after[0], 1)] for before, after in zip(edges, edges[1:])]
    return {"loops": loops, "folds": folds, "left": round(-half, 1), "right": round(_panel_offset(lamp.sides - 1, lamp) + half, 1),
            "bottom": round(WALL_BOTTOM, 1), "top": round(panels[0][0].top, 1)}


def strip_size(lamp: Lamp, light_height: float) -> tuple:
    """(length, width) in mm of the flat folding strip on the plate."""
    return lamp.sides * panel_pitch(lamp), light_height + GROOVE_DEPTH - WALL_BOTTOM


def _size(request: Request) -> dict:
    low, high = size_limits_cm(request.light_height, request.lamp)
    return {"circle_cm": request.circle_cm, "min_cm": low, "max_cm": high, "reach": round(reach(request.circle_cm, request.lamp), 1),
            "lamp_mm": round(lamp_width_mm(request.lamp)), "edge_light": round(1 / edge_brightness(request.frame_radius, request.light_height))}


def _preview(request: Request, loops: list, lamp_at: tuple, size_mm: tuple, frame: dict, view_radius: float) -> dict:
    return {
        "loops": [np.round(loop, 1).tolist() for loop in loops], "center": [round(lamp_at[0], 1), round(lamp_at[1], 1)],
        "base_radius": round(outer_radius(request.lamp), 1), "frame_radius": request.frame_radius, "view_radius": round(view_radius, 1),
        "led_height": request.light_height, "frame": frame, "shape": request.shape,
        "penumbra_mm": round(float(penumbra(request.frame_radius / 2, request.window_mm, request.lamp.apothem)), 1),
        "picture_size": [round(size_mm[0], 1), round(size_mm[1], 1)], "size": _size(request),
    }


def _strip_parts(request: Request, strip: Manifold, outlines: list) -> list:
    if request.pieces == 1:
        return [Part("Panels", to_mesh(strip), PANEL_SETTINGS)]
    return [
        Part(f"Panels {first + 1}-{end}" if end - first > 1 else f"Panel {end}",
             to_mesh(folding_strip(outlines, request.light_height, request.lamp, (first, end))), PANEL_SETTINGS)
        for first, end in piece_ranges(request.lamp.sides, request.pieces)
    ]


def _solids(request: Request, strip: Manifold, outlines: list) -> list:
    lamp = request.lamp
    return [
        Part("Base", to_mesh(base_solid(lamp)), SOLID), Part("Cap", to_mesh(kit_cap_solid(request.window_mm, lamp)), SOLID),
        *_strip_parts(request, strip, outlines),
    ]


def _thumbnail(preview: dict) -> dict:
    """The simulated wall at a coarser grid, enough for a small picture of each shape."""
    fit = preview["fit"]
    cells = fit["cells"]
    light = np.frombuffer(base64.b64decode(fit["light"]), dtype=np.uint8).reshape(cells, cells)[::THUMBNAIL_STEP, ::THUMBNAIL_STEP]
    return {
        "cells": light.shape[0], "half_mm": fit["half_mm"], "light": base64.b64encode(light.tobytes()).decode("ascii"),
        **{key: preview[key] for key in ("center", "base_radius", "frame_radius", "frame", "led_height", "shape")},
    }


def _loose_warning(loose: list) -> str:
    return LOOSE_PIECES.format(count="1 piece" if len(loose) == 1 else f"{len(loose)} pieces")


def _covered_check(mask: np.ndarray, pixel_mm: float, radius: float, lit_radius: float, lamp_at: tuple, covered: float) -> dict:
    """The outline behind the lamp, and in `clear` the spot that hides clearly less of it, if there is one.

    `cropped` comes with it when even that spot leaves more of the picture outside the light than a clear spot may.
    """
    check = {"id": "covered", "title": COVERED_TITLE, "status": "warn", "text": COVERED.format(share=covered)}
    clear = clear_spot(mask, pixel_mm, radius, lit_radius)
    hidden, cropped = hidden_outline(mask, pixel_mm, clear, radius), outside_light(mask, pixel_mm, clear, lit_radius)
    loses_less = hidden + cropped < covered + outside_light(mask, pixel_mm, lamp_at, lit_radius)
    if hidden > CLEARER_FACTOR * covered or not loses_less:
        return {**check, "text": f"{check['text']} {COVERED_WAY_OUT}"}
    found = {**check, "clear": [round(value, 1) for value in clear]}
    if cropped <= CLEAR_CROP:
        return found
    return {**found, "cropped": round(cropped, 3), "text": f"{check['text']} {COVERED_CROP.format(share=cropped)}"}


def _light_reach(request: Request) -> float:
    """How far from the lamp the wall is lit: a framed lamp lights the picture's corners too."""
    return request.frame_radius if request.frame == "circle" else largest_radius(request.light_height, request.lamp)


def _lamp_checks(request: Request, mask: np.ndarray, pixel_mm: float, lamp_at: tuple, dark_spot: tuple) -> list:
    """What the lamp's own body does to the picture: it hides a part of it, or it shows as a dark spot."""
    radius = outer_radius(request.lamp)
    covered = hidden_outline(mask, pixel_mm, lamp_at, radius)
    if covered >= COVERED_OUTLINE_SHARE:
        return [_covered_check(mask, pixel_mm, radius, _light_reach(request), lamp_at, covered)]
    if dark_share(mask, pixel_mm, lamp_at, radius) >= DARK_SPOT_SHARE:
        return []
    moved_aside = request.offset is not None and hidden_outline(mask, pixel_mm, dark_spot, radius) >= COVERED_OUTLINE_SHARE
    if moved_aside:  # sending the user back would only bring the other warning
        return []
    return [{"id": "lamp_spot", "title": "Lamp on a light part", "status": "warn", "text": LIGHT_LAMP_SPOT}]


def _picture_checks(request: Request) -> list:
    """What to look at in the picture itself, in the shape of the panel checks; empty when it is fine."""
    if max(request.width_px, request.height_px) >= LOW_RESOLUTION_PX:
        return []
    return [{"id": "resolution", "title": "Small picture", "status": "warn", "text": LOW_RESOLUTION}]


def build_box(request: Request, with_parts: bool = True) -> Built:
    """The rectangular box: four separate walls, a back panel, the LED handle and, if wanted, its baffle."""
    darkness, level = _fields(request)
    box = make_box(request.box)
    pixel_mm = crop_pixel_mm(box, request.width_px, request.height_px)
    smooth = gaussian_blur(darkness, SMOOTHING_MM / pixel_mm)
    # The frame reaches the outer edge of the last pixels, half a pixel past their centers, where the sampler reads light.
    bordered = np.pad(smooth, 1, mode="edge")
    sections = box_sections(box, sampler(bordered, pixel_mm, (0.0, 0.0)), level, request.box.min_line_mm)
    kept = smooth > level
    vanished = vanished_lines(darkness, kept, level, pixel_mm, lambda x, y: picture_on_wall(box, x, y))
    preview = {
        "shape": BOX_SHAPE, "frame_half": [round(v, 2) for v in box.frame_half], "box_half": [round(v, 2) for v in box.back_half],
        "picture_size": [round(request.width_px * pixel_mm, 1), round(request.height_px * pixel_mm, 1)],
        "box": dataclasses.asdict(request.box), "led_height": round(box.led_height, 1), "lead_cm": lead_length_cm(box),
        "led_from_back": round(box.led_height - BACK_THICKNESS, 1), "penumbra_mm": round(EMITTER_MM * (box.magnification - 1), 1),
        "loops": shadow_loops(box, sections), "part_view": flat_view(box, sections), "note": HANDLE_SHADOW.format(width=handle_shadow_cm(box)),
        "picture_checks": _picture_checks(request) + picture_notices(box, kept, pixel_mm), "checks": box_checks(box, sections, request.nozzle_mm, vanished),
    }
    if request.front is not None:
        preview["front"] = _front_view(request.front)
    solids = box_solids(box, sections, request.box.baffle) if with_parts else {}
    parts = [Part(PART_NAMES[name], to_mesh(solid), PANEL_SETTINGS if name in WALL_IDS else SOLID) for name, solid in solids.items()]
    if with_parts and request.front is not None:
        parts += _front_parts(box, request.front)
    return Built(parts=parts, preview=preview, warnings=[])


def _front_view(front: FrontSpec) -> dict:
    """What the page shows of the front: its sizes, and the lit photo once there is one."""
    sizes = {name: [round(side, 1) for side in size] if isinstance(size, tuple) else round(size, 1) for name, size in front_sizes(front).items()}
    return {"mode": front.mode, "sizes": sizes, "photo": front.photo_digest, "lit": None if front.photo is None else lit_preview(front.photo, front)}


def _front_parts(box, front: FrontSpec) -> list:
    if front.photo is None:
        raise ValueError(NO_PHOTO)
    solids = [Part(FRONT_PART_NAMES[name], to_mesh(make(box, front)), SOLID) for name, make in ((COLLAR, collar_solid), (BEZEL, bezel_solid))]
    return [*solids, _color_panel(front) if front.is_color else Part(FRONT_PART_NAMES[PANEL], MeshData(*panel_mesh(front.photo, front)), PHOTO_SETTINGS)]


def _color_panel(front: FrontSpec) -> Part:
    bodies = tuple(Body(name, MeshData(*arrays)) for name, arrays in panel_bodies(front.photo, front).items())
    return Part(FRONT_PART_NAMES[PANEL], joined_mesh([body.mesh for body in bodies]), COLOR_PHOTO_SETTINGS, bodies)


def build(request: Request, with_parts: bool = True) -> Built:
    """`with_parts=False` skips the solids: the preview needs only the outlines."""
    if request.box is not None:
        return build_box(request, with_parts)
    darkness, level = _fields(request)
    frame_radius = request.frame_radius
    size_mm = picture_size(request.width_px, request.height_px, frame_radius)
    pixel_mm = size_mm[0] / request.width_px
    smooth = gaussian_blur(darkness, SMOOTHING_MM / pixel_mm)
    mask = smooth > level
    hidden = outer_radius(request.lamp)
    dark_spot = suggest_center(mask, pixel_mm, hidden, MAX_LAMP_SHIFT_SHARE * max(size_mm), frame_radius)
    wanted = dark_spot if request.offset is None else request.offset
    lamp = clamp_center(wanted, (size_mm[0] / 2, size_mm[1] / 2), 0.0)
    picture_dark = sampler(smooth, pixel_mm, lamp)
    frame, frame_view, view_radius = _frame(request, size_mm, lamp)
    panels = _panels(request, picture_dark, level, frame)
    loops = _wall_loops(panels, view_radius, request.lamp)
    preview = _preview(request, loops, lamp, size_mm, frame_view, view_radius)
    lit = None if frame is None else (lambda x, y: np.hypot(x, y) <= frame(np.arctan2(y, x)))
    preview["fit"] = fit_report(loops, lambda x, y: picture_dark(x, y) > level, view_radius, hidden, request.window_mm, mask,
                                apothem=request.lamp.apothem, lit=lit)
    outlines = [wall.outline for _, wall, _ in panels]
    strip = folding_strip(outlines, request.light_height, request.lamp) if with_parts else None
    loose = None if strip is None else loose_pieces(strip, request.lamp)  # nothing of 1 mm³ or more ships unreported
    warnings = [_loose_warning(loose)] if loose else []
    preview["picture_checks"] = _picture_checks(request) + _lamp_checks(request, mask, pixel_mm, lamp, dark_spot)
    vanished = vanished_lines(darkness, mask, level, pixel_mm, lambda x, y: _picture_shows(x, y, hidden, frame_radius, lit), lamp)
    lost = lost_in_panels(panels, 2 * frame_radius) + lost_before_tracing(vanished, 2 * frame_radius)
    preview["checks"] = with_lost(wall_checks(panels, request.nozzle_mm, request.bar_width, request.window_mm, loose), lost)
    preview["part_view"] = _part_view(panels, request.lamp)
    return Built(parts=_solids(request, strip, outlines) if with_parts else [], preview=preview, warnings=warnings)


def gallery(request: Request, only: str | None = None) -> list:
    """Every shape's fit, or that of `only` one, for this picture and these settings, with its strip's size on the plate.

    A box has another light, so it is never scored against the kit lamps.
    """
    if request.box is not None:
        return []
    found = []
    for name, lamp in LAMPS.items():
        if only not in (None, name):
            continue
        low, high = size_limits_cm(request.light_height, lamp)
        if not low <= request.circle_cm <= high:
            found.append({"shape": name, "score": None, "strip_mm": [round(v) for v in strip_size(lamp, request.light_height)]})
            continue
        built = build(dataclasses.replace(request, shape=name, offset=request.offset), with_parts=False)
        found.append({"shape": name, "score": built.preview["fit"]["score"], "sides": lamp.sides,
                      "strip_mm": [round(v) for v in strip_size(lamp, request.light_height)],
                      "thumb": _thumbnail(built.preview)})
    return found
