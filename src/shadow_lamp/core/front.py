"""The box's photo front: a collar on the walls' rims, a white or color lithophane panel and a bezel that holds it.

Lamp coordinates are the box's own: z runs from the room wall to the viewer, +y is up. Every solid
is returned as it prints. R(a) below is the box's inside grown by `a` on each side.

    P  the plane the panel rests on, PANEL_GAP in front of the light
    T  the panel's border thickness
"""
from __future__ import annotations

import base64
import hashlib
from collections import OrderedDict
from dataclasses import dataclass, field

import numpy as np
from manifold3d import CrossSection, Manifold

from .box import CUT, HOOK_THICKNESS, LED_DEPTH, WALL_THICKNESS, WALLS, Box, _rectangle, _strip
from .lithophane import color, mesh, optics, relief, shape
from .lithophane.image import RgbImage

NONE, WHITE, CMY = "none", "white", "cmy"
GENERATOR_VERSION = "white-1"  # change it when the same photo would give another panel
COLOR_GENERATOR_VERSION = "cmy-2"  # and this one for a color panel

T_WHITE = 3.60
BORDER = 5.0  # of the panel around the art
PANEL_REACH = 2.0  # the panel ends this far outside the box's inside, so the collar's face carries it
RIM_REACH = 5.0  # and the collar and the bezel this far
EDGE_CLEARANCE = 0.25
AXIAL_PLAY = 0.20
BEZEL_FACE = 1.60
BEZEL_OVERLAP = 0.50  # of the art, on each edge, so no bright line shows beside the bezel
PANEL_GAP = 12.0  # from the light to the panel: room for the hook, and distance that evens the light out
MIN_STEP = 1e-6

THIN, THICK = 0.80, 3.20
PANEL_PITCH = 0.25
PREVIEW_PITCH = 0.50  # a quarter of the samples: quick enough to follow the controls
LINE_WIDTH = 0.42
PANEL_LAYER = 0.10
KEPT_RESULTS = 2  # panels and previews remembered: the current photo and the one before it

# A color panel is as thick as a white one, so the same collar and bezel hold it: what its white
# first layer and its three color bands take, the relief on top of them gives up.
COLOR_ZONE = color.zone_height(color.DEFAULT_LAYERS, color.COLOR_LAYER_HEIGHT)
COLOR_THICK = T_WHITE - COLOR_ZONE

COLLAR, BEZEL, PANEL = "front_collar", "front_bezel", "front_panel"
FRONT_PART_NAMES = {COLLAR: "Front collar", BEZEL: "Front bezel", PANEL: "Front photo"}

# The bodies of a color panel by the filament each prints in, in the order the page lists the slots.
CMY_BODIES = {"white": f"{PANEL}_white", "cyan": f"{PANEL}_cyan", "magenta": f"{PANEL}_magenta", "yellow": f"{PANEL}_yellow"}

BAD_FRONT = "Unknown front panel. Choose None, White Lithophane or Color (CMY + AMS)."
BAD_PHOTO = "We couldn’t open that photo. Choose a PNG or JPEG."
NO_PHOTO = "Choose a photo for the front. Your shadow image stays separate."
BUILD_FAILED = "The panel couldn’t be built. Try another photo or choose None."
SLOTS_MISSING = "Choose a filament slot for White, Cyan, Magenta and Yellow."
SLOTS_SHARED = "White, Cyan, Magenta and Yellow each need their own filament slot."


@dataclass(frozen=True)
class FrontSpec:
    """A white or color front on one box. `photo` is None until the user has chosen one; sizes do not need it."""
    width: float  # the box's inside
    height: float
    led_height: float
    mode: str = WHITE
    photo_digest: str = ""
    photo: RgbImage | None = field(default=None, repr=False, compare=False)

    @property
    def key(self) -> tuple:
        """What the panel's mesh follows from; the version tells a white panel from a color one."""
        return self.photo_digest, self.width, self.height, COLOR_GENERATOR_VERSION if self.is_color else GENERATOR_VERSION

    @property
    def is_color(self) -> bool:
        return self.mode == CMY


def parse_front(raw, decode=bytes) -> tuple:
    """(mode, photo or None) from the page's `front`; a missing one means no front, as in lamps saved before it existed."""
    if not raw:
        return NONE, None
    if not isinstance(raw, dict):
        raise ValueError(BAD_FRONT)
    mode = raw.get("mode") or NONE
    if mode not in (NONE, WHITE, CMY):
        raise ValueError(BAD_FRONT)
    return mode, None if mode == NONE else _photo_from(raw.get("photo"), decode)


def _photo_from(raw, decode) -> RgbImage | None:
    if raw is None:
        return None
    try:
        width, height = int(raw["width"]), int(raw["height"])
        data = decode(raw["rgb"])
        if width < 1 or height < 1:
            raise ValueError(BAD_PHOTO)
        return RgbImage(width, height, data)
    except (KeyError, TypeError, ValueError):
        raise ValueError(BAD_PHOTO) from None


def body_filaments(slots) -> dict:
    """{body ID: filament slot} from {"white": 1, "cyan": 2, ...}; a ValueError unless all four are set and differ.

    All four are asked for even when the photo has no yellow, say: which bodies there are is only
    known once the panel is built, and the user chooses before that.
    """
    if not isinstance(slots, dict):
        raise ValueError(SLOTS_MISSING)
    found = {body_id: _slot_number(slots.get(filament)) for filament, body_id in CMY_BODIES.items()}
    if len(set(found.values())) < len(found):
        raise ValueError(SLOTS_SHARED)
    return found


def _slot_number(value) -> int:
    """A filament slot counts from 1. The page sends what its selector holds, a string."""
    if isinstance(value, str) and value.isdecimal():
        value = int(value)
    if type(value) is not int or value < 1:  # a bool is an int to isinstance
        raise ValueError(SLOTS_MISSING)
    return value


def front_spec(box: Box, front: tuple) -> FrontSpec | None:
    """The front of this box, `front` being parse_front's answer; None without one."""
    mode, photo = front
    if mode == NONE:
        return None
    return FrontSpec(2 * box.half_x, 2 * box.half_y, box.led_height, mode, "" if photo is None else _digest(photo), photo)


def _digest(photo: RgbImage) -> str:
    return hashlib.sha256(f"{photo.width}x{photo.height}:".encode("ascii") + photo.data).hexdigest()


# --- Sizes ---


def front_sizes(spec: FrontSpec) -> dict:
    """Every size of the front in mm. `visible` is what the bezel leaves of the art."""
    def grown(reach: float) -> tuple:
        return spec.width + 2 * reach, spec.height + 2 * reach

    art_reach = PANEL_REACH - BORDER
    plane = spec.led_height + PANEL_GAP
    return {
        "panel": grown(PANEL_REACH), "art": grown(art_reach), "visible": grown(art_reach - BEZEL_OVERLAP), "cover": grown(RIM_REACH),
        "E": spec.led_height, "P": plane, "T": T_WHITE, "assembled_depth": plane + T_WHITE + AXIAL_PLAY + BEZEL_FACE,
        "hook_clearance": plane - (spec.led_height + LED_DEPTH + HOOK_THICKNESS),
    }


def front_part_sizes(spec: FrontSpec) -> dict:
    """(width, height) on the plate of every part by its ID."""
    sizes = front_sizes(spec)
    return {COLLAR: sizes["cover"], BEZEL: sizes["cover"], PANEL: sizes["panel"]}


# --- Solids ---


def _grown(box: Box, reach: float) -> CrossSection:
    return _rectangle(box.half_x + reach, box.half_y + reach)


def _raised(section: CrossSection, low: float, high: float) -> Manifold:
    return Manifold.extrude(section, high - low).translate((0.0, 0.0, low))


def _face_down(solid: Manifold) -> Manifold:
    """Turned over, so the side toward the viewer lies on the plate. A half turn, never a mirror."""
    turned = solid.rotate((0.0, 180.0, 0.0))
    return turned.translate((0.0, 0.0, -turned.bounding_box()[2]))


def _rim_strip(box: Box, index: int) -> CrossSection:
    """The wall's own footprint, seen along the axis: the side walls cover the others' ends."""
    along = _strip(box.wall_half_width(index), box.apothem(index), box.apothem(index) + WALL_THICKNESS)
    return along.rotate(180.0 + index * 360.0 / len(WALLS))


def collar_solid(box: Box, spec: FrontSpec) -> Manifold:
    """A ring that evens out the walls' two rim heights: a step reaches down to each rim that is lower."""
    plane = front_sizes(spec)["P"]
    highest = max(box.rim_top(index) for index in WALLS)
    collar = _raised(_grown(box, RIM_REACH) - _grown(box, 0.0), highest, plane)
    for index in WALLS:
        rim = box.rim_top(index)
        if highest - rim > MIN_STEP:
            # The step runs up through the ring, so the two share a volume and not just a face.
            collar += _raised(_rim_strip(box, index), rim, plane)
    return _face_down(collar)


def bezel_solid(box: Box, spec: FrontSpec) -> Manifold:
    """A tray around the panel with a window in its floor: pocket up on the plate."""
    plane = front_sizes(spec)["P"]
    pocket_end = plane + T_WHITE + AXIAL_PLAY
    face = pocket_end + BEZEL_FACE
    pocket = _raised(_grown(box, PANEL_REACH + EDGE_CLEARANCE), plane - CUT, pocket_end)
    window = _raised(_grown(box, PANEL_REACH - BORDER - BEZEL_OVERLAP), plane, face + CUT)
    return _face_down(_raised(_grown(box, RIM_REACH), plane, face) - pocket - window)


# --- The photo panel ---


def panel_design(spec: FrontSpec, pitch: float = PANEL_PITCH) -> relief.Design:
    """The relief of the panel. A color panel's thicknesses are those above its color zone, the frame's too."""
    art_width, art_height = front_sizes(spec)["art"]
    frame, thick, layer = (COLOR_THICK, COLOR_THICK, color.COLOR_LAYER_HEIGHT) if spec.is_color else (T_WHITE, THICK, PANEL_LAYER)
    return relief.Design(
        shape=shape.RECTANGLE, form=relief.FLAT_PANEL, orientation=relief.FLAT_PRINT, width=art_width, height=art_height,
        frame=BORDER, frame_thickness=frame, pitch=pitch, thin=THIN, thick=thick, layer_height=layer, line_width=LINE_WIDTH,
        relief_inside=False,
    )


def panel_mesh(rgb: RgbImage | None, spec: FrontSpec) -> tuple:
    """(vertices, triangles) of the panel as it prints: smooth face on the plate, the photo's top at +y.

    The relief comes out unmirrored seen from above, so from the smooth side, which faces the room,
    it would read backward. It is mirrored in x once; that turns every triangle inside out, so
    their corners are listed the other way round as well.
    """
    if rgb is None:
        raise ValueError(NO_PHOTO)
    return _remembered(_panels, spec.key, lambda: _make_panel(rgb, spec))


def _make_panel(rgb: RgbImage, spec: FrontSpec) -> tuple:
    design = panel_design(spec)
    made = mesh.build_mesh(relief.build_field(design, rgb.gray(), relief.PHYSICAL), design)
    vertices = np.asarray(made.vertices, dtype=float)
    vertices[:, 0] *= -1.0
    vertices[:, 1] -= (vertices[:, 1].min() + vertices[:, 1].max()) / 2
    triangles = np.asarray(made.triangles, dtype=np.int64)[:, ::-1].copy()
    if signed_volume(vertices, triangles) <= 0:
        raise ValueError(BUILD_FAILED)
    return _read_only(vertices, triangles)


def _read_only(*arrays: np.ndarray) -> tuple:
    """Panels are remembered and handed out again."""
    for array in arrays:
        array.setflags(write=False)
    return arrays


def panel_bodies(rgb: RgbImage | None, spec: FrontSpec) -> dict:
    """{body ID: (vertices, triangles)} of a color panel as it prints, white first, for the filaments it needs.

    All bodies share one frame, the panel's own, so nothing may center or drop them one by one.
    A color the photo never calls for has no body.
    """
    if rgb is None:
        raise ValueError(NO_PHOTO)
    return _remembered(_panels, spec.key, lambda: _make_bodies(rgb, spec))


def _make_bodies(rgb: RgbImage, spec: FrontSpec) -> dict:
    solids = color.build(panel_design(spec), rgb)
    found = zip(CMY_BODIES.values(), (solids.white, *solids.colors))
    return {body_id: _read_only(*solid_arrays(solid)) for body_id, solid in found if solid is not None}


def solid_arrays(solid: Manifold) -> tuple:
    """(vertices, triangles) of a solid, where it stands."""
    made = solid.to_mesh()
    return np.array(made.vert_properties, dtype=float)[:, :3], np.array(made.tri_verts, dtype=np.int64)


def signed_volume(vertices: np.ndarray, triangles: np.ndarray) -> float:
    """Of a closed mesh in mm³; negative when its triangles face inward."""
    a, b, c = (vertices[triangles[:, corner]] for corner in range(3))
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6)


def lit_preview(rgb: RgbImage, spec: FrontSpec) -> dict:
    """The art with the light behind it, as seen from the room, rows from the top. An estimate, as the optics are.

    A white panel comes as 8-bit gray under "lit", a color one as 8-bit sRGB under "rgb".
    """
    make = _make_color_preview if spec.is_color else _make_preview
    return _remembered(_previews, spec.key, lambda: make(rgb, spec))


def _make_color_preview(rgb: RgbImage, spec: FrontSpec) -> dict:
    columns, rows, pixels = color.render(panel_design(spec, PREVIEW_PITCH), rgb)
    return {"width": columns, "height": rows, "rgb": base64.b64encode(pixels).decode("ascii")}


def _make_preview(rgb: RgbImage, spec: FrontSpec) -> dict:
    design = panel_design(spec, PREVIEW_PITCH)
    thicknesses, columns, rows = relief.thickness_pixels(design, rgb.gray(), relief.PHYSICAL)
    shown = {value: _shown_gray(value, design.filament) for value in set(thicknesses)}
    pixels = bytes(shown[value] for value in thicknesses)
    return {"width": columns, "height": rows, "lit": base64.b64encode(pixels).decode("ascii")}


def _shown_gray(thickness: float, filament: optics.Filament) -> int:
    """Next to the thinnest spot, which is shown white: how bright the light behind it is, nobody has measured."""
    return round(255 * optics.linear_to_srgb(min(1.0, optics.relative_luminance(thickness, filament, THIN))))


_panels, _previews = OrderedDict(), OrderedDict()


def _remembered(results: OrderedDict, key: tuple, make):
    """`make()` once per key. Builds run one at a time, so no lock is needed.

    The relief's own complaints are about controls this plugin does not show, so any failure
    gets the one message the user can act on; the cause stays attached for the log.
    """
    if key not in results:
        try:
            results[key] = make()
        except (ArithmeticError, IndexError, ValueError) as error:
            raise ValueError(BUILD_FAILED) from error
        while len(results) > KEPT_RESULTS:
            results.popitem(last=False)
    return results[key]
