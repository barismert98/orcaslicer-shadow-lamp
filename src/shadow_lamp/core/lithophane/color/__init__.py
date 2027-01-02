"""Backlit color lithophanes from cyan, magenta and yellow bands under a white relief.

Adapted from Lithophane Studio's core/color.py (GPL-3.0-or-later), which is why it lies beside the
byte-for-byte copies and not among them: the filament slots, the keyring cuts and the color strip are
left out, and the relief is solved per band combination, which needs far less memory.

The print lies flat. Its first layer is white, then three bands follow, one per color, each up to
`layers` layers deep; every color layer that a pixel does not use is white. The white relief stands
on top. The solids are mirrored, so the smooth color side faces the viewer and the relief faces the light.

Light through a pixel is modeled channel by channel as exp(-k * t) for each color layer crossed and
exp(-k * t^s) for the white, normalized to an all-white pixel at the thinnest relief. The light values
are estimates (filament_values.COLOR_SOURCE_NOTE): nobody has printed and measured them for this lamp.
"""
from __future__ import annotations

from collections import namedtuple
from dataclasses import dataclass

import numpy as np
from manifold3d import Error, Manifold
from manifold3d import Mesh as SolidMesh

from .. import filament_values, mesh, optics, relief, shape
from .. import image as imaging
from ..field import Field
from . import voxels

FIRST_LAYER_HEIGHT = 0.2  # mm of white the colors stand on; also the plate's first layer
COLOR_LAYER_HEIGHT = 0.08  # mm; ordinary PLA only lets light through thin layers
COLOR_EDGE_INSET = 0.4  # mm the colors keep from the picture's edge
# mm a color steps back from a neighbor that has less of it. Cells that meet at a corner only are then
# two gaps apart instead of sharing an edge; far under a nozzle's width, far over the file's 0.0001 mm.
CELL_INSET = 0.02
DEFAULT_LAYERS, MIN_LAYERS, MAX_LAYERS = 3, 1, 5  # color layers per band
DEFAULT_PIXEL, MIN_PIXEL, MAX_PIXEL = 0.8, 0.4, 1.6  # mm across one color cell; two nozzle widths by default
RELIEF_LEVELS = 16  # relief steps each band combination is matched at
LUMINANCE_STEPS = 64  # relief steps the brightness of each sample is read from
MATCH_CHUNK = 1024  # cells compared with the whole table at once, to bound memory
LUMINANCE_FLOOR = 1e-6
COLOR_CHANNELS = 3
BYTE = 255

CYAN = optics.Filament("Cyan", filament_values.CYAN_ATTENUATION_RGB)
MAGENTA = optics.Filament("Magenta", filament_values.MAGENTA_ATTENUATION_RGB)
YELLOW = optics.Filament("Yellow", filament_values.YELLOW_ATTENUATION_RGB)
WHITE = optics.Filament("White", filament_values.ATTENUATION_RGB, filament_values.STRETCH)

# sRGB primaries to CIE XYZ with the D65 white, and that white
RGB_TO_XYZ = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
D65_WHITE = RGB_TO_XYZ.sum(axis=1)
LAB_EPSILON, LAB_KAPPA = 216 / 24389, 24389 / 27

BAD_DESIGN = "color prints are flat, rectangular panels lying on the plate"
OPEN_RELIEF = "the relief did not come out as a closed solid"

ColorSolids = namedtuple("ColorSolids", "white colors")  # colors: cyan, magenta, yellow; None where a color has nothing to print


@dataclass(frozen=True)
class Palette:
    """The white and the three colors, in the order their bands lie on the plate."""

    white: optics.Filament
    colors: tuple

    def __post_init__(self) -> None:
        if len(self.colors) != COLOR_CHANNELS:
            raise ValueError("a palette has a white and three colors")


DEFAULT_PALETTE = Palette(WHITE, (CYAN, MAGENTA, YELLOW))


@dataclass(frozen=True)
class ColorSettings:
    layers: int = DEFAULT_LAYERS
    pixel: float = DEFAULT_PIXEL

    def validate(self) -> None:
        if not MIN_LAYERS <= self.layers <= MAX_LAYERS:
            raise ValueError(f"color layers must be between {MIN_LAYERS} and {MAX_LAYERS}")
        if not MIN_PIXEL <= self.pixel <= MAX_PIXEL:
            raise ValueError(f"the color pixel must be between {MIN_PIXEL:g} and {MAX_PIXEL:g} mm")


DEFAULT_SETTINGS = ColorSettings()


@dataclass(frozen=True)
class ColorPlan:
    """Band layers per color cell and the white relief per art sample; row 0 is the picture's top in both."""

    counts: np.ndarray  # (cell rows, cell columns, 3)
    sample_counts: np.ndarray  # (rows, columns, 3): the same layers, looked up for every art sample
    relief: np.ndarray  # (rows, columns) in mm above the color zone
    layers: int
    layer_height: float


# --- The layout and the light model ---


def zone_height(layers: int, layer_height: float) -> float:
    """The first layer and the three color bands under the relief."""
    return FIRST_LAYER_HEIGHT + COLOR_CHANNELS * layers * layer_height


def combinations(layers: int) -> np.ndarray:
    """Every count of cyan, magenta and yellow layers, as rows."""
    steps = np.arange(layers + 1)
    return np.stack(np.meshgrid(steps, steps, steps, indexing="ij"), axis=-1).reshape(-1, COLOR_CHANNELS)


def light_through(counts, relief_mm, palette: Palette, layers: int, design: relief.Design) -> np.ndarray:
    """Linear light per channel, 1 for an all-white pixel at the thinnest relief."""
    counts, relief_mm = np.asarray(counts, dtype=float), np.asarray(relief_mm, dtype=float)
    absorbing = np.array([filament.attenuation_rgb for filament in palette.colors])
    white_k, stretch = np.array(palette.white.attenuation_rgb), palette.white.stretch
    zone = zone_height(layers, design.layer_height)
    white = zone - counts.sum(axis=-1) * design.layer_height + relief_mm
    colored = counts @ absorbing * design.layer_height
    return np.exp(-colored - white_k * (white[..., None] ** stretch - (zone + design.thin) ** stretch))


def _luminance(light: np.ndarray) -> np.ndarray:
    return light @ np.array(optics.LUMA_WEIGHTS)


def _lab(light: np.ndarray) -> np.ndarray:
    xyz = (light @ RGB_TO_XYZ.T) / D65_WHITE
    curved = np.where(xyz > LAB_EPSILON, np.cbrt(xyz), (LAB_KAPPA * xyz + 16) / 116)
    x, y, z = curved[..., 0], curved[..., 1], curved[..., 2]
    return np.stack([116 * y - 16, 500 * (x - y), 200 * (y - z)], axis=-1)


def _srgb_to_linear(values) -> np.ndarray:
    values = np.asarray(values, dtype=float)
    low = values / optics.SRGB_LINEAR_SLOPE
    high = ((values + optics.SRGB_OFFSET) / (1 + optics.SRGB_OFFSET)) ** optics.SRGB_EXPONENT
    return np.where(values <= optics.SRGB_THRESHOLD, low, high)


def _linear_to_srgb(values) -> np.ndarray:
    values = np.clip(np.asarray(values, dtype=float), 0.0, 1.0)
    low = values * optics.SRGB_LINEAR_SLOPE
    high = (1 + optics.SRGB_OFFSET) * values ** (1 / optics.SRGB_EXPONENT) - optics.SRGB_OFFSET
    return np.where(values <= optics.SRGB_LINEAR_THRESHOLD, low, high)


# --- Matching the picture ---


def _prepared_luminance(design: relief.Design, image: imaging.RgbImage, columns: int, rows: int) -> np.ndarray:
    """The picture's brightness after the same tone preparation a white print gets."""
    values = imaging.cover_resample(image.gray(), columns, rows)
    if design.auto_tone:
        values = imaging.prepare_tone(values, columns, rows, design.pitch)
    if design.contrast != 1.0 or design.gamma != 1.0:
        values = imaging.apply_contrast_gamma(values, design.contrast, design.gamma)
    return _srgb_to_linear(np.clip(np.array(values).reshape(rows, columns), 0.0, 1.0))


def _picture_light(image: imaging.RgbImage, columns: int, rows: int) -> np.ndarray:
    channels = [np.array(imaging.cover_resample(image.channel(k), columns, rows)).reshape(rows, columns) for k in range(COLOR_CHANNELS)]
    return _srgb_to_linear(np.clip(np.stack(channels, axis=-1), 0.0, 1.0))


def _target_light(design: relief.Design, image: imaging.RgbImage, palette: Palette, layers: int, columns: int, rows: int) -> np.ndarray:
    """The light each art sample should pass: the picture's hue at its prepared brightness, lifted to what prints.

    Only the brightness is lifted to the darkest the white relief reaches, so a deep color keeps its hue
    instead of fading to gray; a black pixel, having no hue, stays neutral.
    """
    channels = _picture_light(image, columns, rows)
    darkest = float(_luminance(light_through(np.zeros(COLOR_CHANNELS), design.thick, palette, layers, design)))
    wanted = darkest + (1 - darkest) * _prepared_luminance(design, image, columns, rows)
    hue = np.where(_luminance(channels)[..., None] > LUMINANCE_FLOOR, channels, 1.0)
    return np.clip(hue * (wanted / np.maximum(_luminance(hue), LUMINANCE_FLOOR))[..., None], 0.0, 1.0)


def _cell_grid(design: relief.Design, pixel: float) -> tuple:
    width_mm, height_mm = design.art_size()
    return max(1, round(height_mm / pixel)), max(1, round(width_mm / pixel))


def _cell_of_each(samples: int, cells: int) -> np.ndarray:
    """Which cell each of `samples` evenly spread samples falls in."""
    return ((np.arange(samples) + 0.5) / samples * cells).astype(int)


def _cell_average(target: np.ndarray, row_of: np.ndarray, column_of: np.ndarray, grid: tuple) -> np.ndarray:
    sums, counts = np.zeros((*grid, COLOR_CHANNELS)), np.zeros((*grid, 1))
    where = np.meshgrid(row_of, column_of, indexing="ij")
    np.add.at(sums, tuple(where), target)
    np.add.at(counts, tuple(where), 1.0)
    return sums / np.maximum(counts, 1.0)


def _nearest_combination(wanted: np.ndarray, palette: Palette, layers: int, design: relief.Design) -> np.ndarray:
    """For each wanted light, the band combination whose look at some relief comes closest in Lab."""
    combos = combinations(layers)
    levels = np.linspace(design.thin, design.thick, RELIEF_LEVELS)
    table = _lab(light_through(combos[:, None, :], levels[None, :], palette, layers, design)).reshape(-1, COLOR_CHANNELS)
    flat = _lab(wanted.reshape(-1, COLOR_CHANNELS))
    best = np.empty(len(flat), dtype=int)
    for start in range(0, len(flat), MATCH_CHUNK):
        chunk = flat[start:start + MATCH_CHUNK]
        distance = ((chunk[:, None, :] - table[None, :, :]) ** 2).sum(axis=-1)
        best[start:start + MATCH_CHUNK] = distance.argmin(axis=1) // RELIEF_LEVELS
    return combos[best].reshape(wanted.shape)


def _relief_for(sample_counts: np.ndarray, wanted: np.ndarray, palette: Palette, layers: int, design: relief.Design) -> np.ndarray:
    """The relief at which each sample's band combination passes the wanted brightness."""
    levels = np.linspace(design.thin, design.thick, LUMINANCE_STEPS)
    goal = _luminance(wanted)
    found = np.empty(goal.shape)
    for combo in combinations(layers):
        chosen = (sample_counts == combo).all(axis=-1)
        if chosen.any():
            curve = _luminance(light_through(combo[None, :], levels, palette, layers, design))
            found[chosen] = np.interp(goal[chosen], curve[::-1], levels[::-1])  # the light falls as the relief grows
    return found


def plan(design: relief.Design, image: imaging.RgbImage, palette: Palette = DEFAULT_PALETTE, settings: ColorSettings = DEFAULT_SETTINGS) -> ColorPlan:
    """Picks the band layers for every color cell and the relief for every art sample."""
    if design.orientation != relief.FLAT_PRINT or design.form != relief.FLAT_PANEL or design.shape != shape.RECTANGLE:
        raise ValueError(BAD_DESIGN)
    settings.validate()
    width_mm, height_mm = design.art_size()
    columns, rows = max(2, round(width_mm / design.pitch)), max(2, round(height_mm / design.pitch))
    target = _target_light(design, image, palette, settings.layers, columns, rows)
    grid = _cell_grid(design, settings.pixel)
    row_of, column_of = _cell_of_each(rows, grid[0]), _cell_of_each(columns, grid[1])
    counts = _nearest_combination(_cell_average(target, row_of, column_of, grid), palette, settings.layers, design)
    sample_counts = counts[row_of][:, column_of]
    relief_mm = _relief_for(sample_counts, target, palette, settings.layers, design)
    return ColorPlan(counts, sample_counts, relief_mm, settings.layers, design.layer_height)


# --- The solids ---


def _build_field(design: relief.Design, color_plan: ColorPlan) -> Field:
    """The white relief standing on the color zone; the frame is raised by the same zone."""
    zone = zone_height(color_plan.layers, color_plan.layer_height)
    rows, columns = color_plan.relief.shape
    values = color_plan.relief.ravel().tolist()

    def raise_frame(field: Field) -> None:
        for vertex in range(len(field.front)):
            if field.used[vertex] and not field.art[vertex]:
                field.front[vertex] += zone

    return relief.build_from_thickness(design, lambda x, y: zone + relief.sample_art(values, columns, rows, design, x, y), raise_frame)


def _closed_solid(vertices: np.ndarray, triangles: np.ndarray) -> Manifold:
    solid = Manifold(SolidMesh(np.asarray(vertices, dtype=np.float32), np.asarray(triangles, dtype=np.uint32)))
    if solid.status() != Error.NoError or solid.is_empty():
        raise ValueError(OPEN_RELIEF)
    return solid


def _color_edges(side_mm: float, cells: int) -> tuple:
    """(edges of the cells that take color, which cells those are) along one side of the art, rising.

    The outer cells give up what lies too near the picture's edge, and go when too little of them is left.
    """
    limit = side_mm / 2 - COLOR_EDGE_INSET
    edges = np.clip(np.linspace(-side_mm / 2, side_mm / 2, cells + 1), -limit, limit)
    kept = np.diff(edges) > 2 * CELL_INSET
    return np.append(edges[:-1][kept], edges[1:][kept][-1]), kept


def _grid_lines(edges: np.ndarray) -> np.ndarray:
    """The lines of voxels.separated's grid: a narrow strip on every edge between two cells."""
    inner = edges[1:-1]
    return np.concatenate([edges[:1], np.stack([inner - CELL_INSET, inner + CELL_INSET], axis=1).ravel(), edges[-1:]])


class _ColorGrid:
    """The colors as boxes on one grid, so that the bodies and the hollow they leave in the white have the same corners."""

    def __init__(self, design: relief.Design, color_plan: ColorPlan) -> None:
        width_mm, height_mm = design.art_size()
        rising = color_plan.counts[::-1]  # the picture's top row comes first, y rises
        columns, kept_columns = _color_edges(width_mm, rising.shape[1])
        rows, kept_rows = _color_edges(height_mm, rising.shape[0])
        kept = rising[kept_rows][:, kept_columns]
        layers = np.arange(color_plan.layers)[:, None, None]
        self._bands = [voxels.separated(kept[:, :, channel]) > layers for channel in range(COLOR_CHANNELS)]
        self._levels = FIRST_LAYER_HEIGHT + color_plan.layer_height * np.arange(COLOR_CHANNELS * color_plan.layers + 1)
        self._rows, self._columns = _grid_lines(rows), _grid_lines(columns)

    def band(self, channel: int) -> tuple | None:
        """(vertices, triangles) of one color in art coordinates, or None where it has nothing to print."""
        layers = len(self._bands[channel])
        return self._surface(self._bands[channel], self._levels[channel * layers:(channel + 1) * layers + 1])

    def hollow(self) -> tuple | None:
        """(vertices, triangles) around all colors together, facing into them: what bounds the white there."""
        joined = self._surface(np.concatenate(self._bands), self._levels)
        return joined and (joined[0], joined[1][:, ::-1])

    def _surface(self, filled: np.ndarray, levels: np.ndarray) -> tuple | None:
        if not filled.any():
            return None
        points, triangles = voxels.surface(filled)
        level, row, column = points.T
        return np.stack([self._columns[column], self._rows[row], levels[level]], axis=1), triangles


def _with_hollow(vertices: np.ndarray, triangles: np.ndarray, hollow: tuple | None) -> tuple:
    if hollow is None:
        return vertices, triangles
    return np.concatenate([vertices, hollow[0]]), np.concatenate([triangles, hollow[1] + len(vertices)])


def build(design: relief.Design, image: imaging.RgbImage, palette: Palette = DEFAULT_PALETTE, settings: ColorSettings = DEFAULT_SETTINGS) -> ColorSolids:
    """The panel's bodies in one shared frame: centered in x and y, the smooth side on z = 0, mirrored for the viewer.

    The colors lie wholly inside the panel: white is below, beside and above them. So the white is the
    whole panel's surface and the colors' own turned inward, and needs no boolean cut, which would leave
    triangles without an area. Together the bodies fill the panel exactly once.
    """
    color_plan = plan(design, image, palette, settings)
    field = _build_field(design, color_plan)
    built, grid = mesh.build_mesh(field, design), _ColorGrid(design, color_plan)
    lowest = min(y for y, used in zip(field.ys, field.used) if used)
    whole = np.array(built.vertices, dtype=float) + (0.0, lowest, 0.0)  # build_mesh stands the panel on y = 0; back to the art's own y
    middle = (whole[:, 1].min() + whole[:, 1].max()) / 2

    def for_the_viewer(vertices: np.ndarray, triangles: np.ndarray) -> Manifold:
        """Mirrored in x, which turns every triangle inside out, so its corners are listed the other way round."""
        return _closed_solid((vertices - (0.0, middle, 0.0)) * (-1.0, 1.0, 1.0), triangles[:, ::-1])

    white = for_the_viewer(*_with_hollow(whole, np.array(built.triangles), grid.hollow()))
    bands = [grid.band(channel) for channel in range(COLOR_CHANNELS)]
    return ColorSolids(white, tuple(None if band is None else for_the_viewer(*band) for band in bands))


# --- The preview ---


def _scattered(light: np.ndarray, relief_mm: np.ndarray, design: relief.Design) -> np.ndarray:
    """One channel with a light and a heavy blur mixed by thickness: thick plastic spreads light further."""
    rows, columns = light.shape

    def blurred(thickness: float) -> np.ndarray:
        sigma = (filament_values.SCATTER_BASE_MM + filament_values.SCATTER_PER_MM * thickness) / design.pitch
        return np.array(imaging.gaussian_blur(light.ravel().tolist(), columns, rows, sigma)).reshape(rows, columns)

    share = np.clip((relief_mm - design.thin) / (design.thick - design.thin), 0.0, 1.0)
    return blurred(design.thin) * (1 - share) + blurred(design.thick) * share


def render(design: relief.Design, image: imaging.RgbImage, palette: Palette = DEFAULT_PALETTE, settings: ColorSettings = DEFAULT_SETTINGS) -> tuple:
    """(width, height, sRGB bytes) of the art with the light behind it, seen from the color side; row 0 is its top."""
    color_plan = plan(design, image, palette, settings)
    printed = np.round(color_plan.relief / design.layer_height) * design.layer_height  # a print is whole layers thick
    light = light_through(color_plan.sample_counts, printed, palette, color_plan.layers, design)
    seen = np.stack([_scattered(light[..., k], printed, design) for k in range(COLOR_CHANNELS)], axis=-1)
    rows, columns = printed.shape
    return columns, rows, np.round(_linear_to_srgb(seen) * BYTE).astype(np.uint8).tobytes()
