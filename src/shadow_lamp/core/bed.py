"""Whether a lamp's parts fit the printer's plate, and into how many pieces its strip has to be cut.

One uncut strip is the easiest to fold and glue, so it is cut only when the plate asks for it, at
the corners: a cut corner closes the way the strip's own two ends do.
"""
from __future__ import annotations

import dataclasses
import math
from functools import lru_cache

from .build import Request, strip_size
from .optics import LAMPS, Lamp
from .panels import panel_pitch, piece_ranges
from .parts import base_solid, kit_cap_solid
from .threemf import PLATE_MARGIN, bed_row_width, row_centers


def bed_side(bed: tuple) -> float:
    """The usable side of the plate (left, bottom, right, top), less the margin."""
    return min(bed[2] - bed[0], bed[3] - bed[1]) - 2 * PLATE_MARGIN


def strip_fits(strip_mm: list, bed: tuple) -> bool:
    """Whether the flat strip fits the plate corner to corner, with a margin."""
    return (strip_mm[0] + strip_mm[1]) / math.sqrt(2) <= bed_side(bed)


def piece_sizes(shape: str, light_height: float, pieces: int) -> list:
    """(width, height) of each piece, lying along the plate's edge."""
    lamp = LAMPS[shape]
    height = strip_size(lamp, light_height)[1]
    return [((end - first) * panel_pitch(lamp), height) for first, end in piece_ranges(lamp.sides, pieces)]


def pieces_for(shape: str, light_height: float, bed: tuple) -> int | None:
    """The fewest pieces that print together on one plate; else the fewest that fit a plate at all; None: no way."""
    if strip_fits(list(strip_size(LAMPS[shape], light_height)), bed):
        return 1
    side = bed_side(bed)
    loose_fit = None
    for pieces in range(2, LAMPS[shape].sides + 1):
        sizes = piece_sizes(shape, light_height, pieces)
        if max(max(size) for size in sizes) > side:
            continue
        loose_fit = loose_fit or pieces
        if _one_plate([*_round_parts(LAMPS[shape]), *sizes], bed):
            return pieces
    return loose_fit


def too_big(shape: str, light_height: float, bed: tuple) -> list:
    """The parts that fit the plate in no way: "base", "cap", "strip". Only the strip can be cut."""
    side = bed_side(bed)
    parts = [name for name, size in zip(("base", "cap"), _round_parts(LAMPS[shape])) if max(size) > side]
    return parts if pieces_for(shape, light_height, bed) else [*parts, "strip"]


def one_plate(shape: str, light_height: float, pieces: int, bed: tuple) -> bool:
    """Whether the base, the cap and the strip print together; an uncut strip shares the diagonal's two free corners."""
    if pieces == 1:
        side = bed_side(bed)
        length, height = strip_size(LAMPS[shape], light_height)
        widest = max(max(size) for size in _round_parts(LAMPS[shape]))
        corner = (height / 2 + widest) / math.sqrt(2) + widest / 2 * (1 - 1 / math.sqrt(2))
        return corner <= side / 2 or length <= side
    return _one_plate([*_round_parts(LAMPS[shape]), *piece_sizes(shape, light_height, pieces)], bed)


def fitted(request: Request, bed: tuple) -> Request:
    """The request with its strip cut for this plate; uncut when no cut would help."""
    return dataclasses.replace(request, pieces=pieces_for(request.shape, request.light_height, bed) or 1)


def print_plan(request: Request, bed: tuple) -> dict:
    """What the page says about the plate, before anything is built."""
    lamp = request.lamp
    length, height = strip_size(lamp, request.light_height)
    parts_too_big = too_big(request.shape, request.light_height, bed)
    return {
        "bed_mm": [round(bed[2] - bed[0]), round(bed[3] - bed[1])],
        "fits": not parts_too_big,
        "too_big": parts_too_big,
        "one_plate": one_plate(request.shape, request.light_height, request.pieces, bed),
        "strip_mm": [round(length), round(height)],
        "pieces": [[first + 1, end] for first, end in piece_ranges(lamp.sides, request.pieces)],
        "round_mm": [round(max(size)) for size in _round_parts(lamp)],
    }


@lru_cache(maxsize=None)
def _round_parts(lamp: Lamp) -> tuple:
    """(width, height) of the base and the cap."""
    boxes = [solid.bounding_box() for solid in (base_solid(lamp), kit_cap_solid(lamp=lamp))]
    return tuple((box[3] - box[0], box[4] - box[1]) for box in boxes)


def _one_plate(sizes: list, bed: tuple) -> bool:
    center = ((bed[0] + bed[2]) / 2, (bed[1] + bed[3]) / 2)
    placed = zip(sizes, row_centers(sizes, center, bed_row_width(bed)))
    return all(bed[0] <= x - w / 2 and x + w / 2 <= bed[2] and bed[1] <= y - h / 2 and y + h / 2 <= bed[3] for (w, h), (x, y) in placed)
