"""Whether a lamp's parts fit the printer's plate, and into how many pieces its strip has to be cut.

One uncut strip is the easiest to fold and glue, so it is cut only when the plate asks for it, at
the corners: a cut corner closes the way the strip's own two ends do.
"""
from __future__ import annotations

import dataclasses
import hashlib
import math
from functools import lru_cache
from itertools import product

from .box import PART_NAMES, WALL_IDS, part_sizes, plate_order
from .build import Request, strip_size
from .optics import LAMPS, Lamp
from .panels import panel_pitch, piece_ranges
from .parts import base_solid, kit_cap_solid
from .threemf import PLATE_MARGIN, Placement, bed_row_width, row_centers

QUARTER_TURNS = (0, 90)
PLACE_DIGITS = 3  # as the 3MF writes them
ROUNDING = 1e-6
REVISION_DIGITS = 16
STALE_PLAN = "The box or the printer changed after this plate was shown. Look at the new plates, then add again."
TOO_BIG = ("{name} needs {width} × {height} mm. Reduce the box size or choose a larger printer."
           " This plate has {free_x} × {free_y} mm free.")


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
    """The request with its strip cut for this plate; uncut when no cut would help. A box has no strip to cut."""
    if request.box is not None:
        return request
    return dataclasses.replace(request, pieces=pieces_for(request.shape, request.light_height, bed) or 1)


def print_plan(request: Request, bed: tuple) -> dict:
    """What the page says about the plate, before anything is built."""
    if request.box is not None:
        return box_plan(request, bed)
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


# --- The rectangular box: separate parts, on as many plates as they need ---


def box_plan(request: Request, bed: tuple) -> dict:
    """Every part of the box on a plate, or the first part no plate of this printer can take.

    Each batch is one Add: its parts and where they go. `revision` names exactly this plan, so an Add
    that the user chose on an older one can be told apart.
    """
    sizes = part_sizes(request.box)
    walls, wall_problems = _wall_batches(plate_order(request.box), sizes, bed)
    hardware, hardware_problems = _hardware_batches([name for name in sizes if name not in WALL_IDS], sizes, bed)
    problems = wall_problems + hardware_problems
    batches = [] if problems else [_batch(placements, sizes) for placements in walls + hardware]
    return {
        "bed_mm": [round(bed[2] - bed[0]), round(bed[3] - bed[1])], "fits": not problems, "too_big": problems,
        "one_plate": len(batches) == 1, "batches": batches, "message": _blocked_text(problems[0], sizes, bed) if problems else "",
        "revision": _revision(request, bed, batches),
    }


def chosen_batch(plan: dict, batch_id: str, revision: str) -> dict:
    """The batch the user chose, unless the plan has changed since the page showed it."""
    if not plan["fits"]:
        raise ValueError(plan["message"])
    batch = next((batch for batch in plan["batches"] if batch["id"] == batch_id), None)
    if batch is None or revision != plan["revision"]:
        raise ValueError(STALE_PLAN)
    return batch


def batch_placements(batch: dict) -> list:
    return [Placement(*at) for at in batch["placements"]]


def _wall_batches(order: list, sizes: dict, bed: tuple) -> tuple:
    """(batches, IDs that fit nowhere): four walls together, else in pairs, else one by one."""
    return _first_that_fits([[order], [order[:2], order[2:]], [[wall] for wall in order]], sizes, bed)


def _hardware_batches(names: list, sizes: dict, bed: tuple) -> tuple:
    """The back panel, the handle and the baffle; the small ones share a plate of their own when the back fills one."""
    parts = [(name, 0) for name in names]
    return _first_that_fits([[parts], [parts[:1], parts[1:]], [[part] for part in parts]], sizes, bed)


def _first_that_fits(groupings: list, sizes: dict, bed: tuple) -> tuple:
    for groups in groupings:
        batches = [_arranged(group, sizes, bed) for group in groups]
        if all(batches):
            return batches, []
    # The last grouping has one part in each group.
    return [], [group[0][0] for group, batch in zip(groups, batches) if not batch]


def _arranged(parts: list, sizes: dict, bed: tuple) -> dict | None:
    """{ID: Placement} of `parts`, (ID, preferred degrees) each, on one plate; turned otherwise when only that fits."""
    center = ((bed[0] + bed[2]) / 2, (bed[1] + bed[3]) / 2)
    wanted = tuple(degrees for _, degrees in parts)
    for turns in sorted(product(QUARTER_TURNS, repeat=len(parts)), key=lambda turns: sum(a != b for a, b in zip(turns, wanted))):
        turned = [sizes[name][::-1] if degrees else sizes[name] for (name, _), degrees in zip(parts, turns)]
        spots = row_centers(turned, center, bed_row_width(bed))
        if _inside_margin(turned, spots, bed):
            return {name: Placement(round(x, PLACE_DIGITS), round(y, PLACE_DIGITS), degrees)
                    for (name, _), (x, y), degrees in zip(parts, spots, turns)}
    return None


def _inside_margin(sizes: list, spots: list, bed: tuple) -> bool:
    left, bottom, right, top = bed[0] + PLATE_MARGIN, bed[1] + PLATE_MARGIN, bed[2] - PLATE_MARGIN, bed[3] - PLATE_MARGIN
    return all(left <= x - w / 2 + ROUNDING and x + w / 2 <= right + ROUNDING and bottom <= y - h / 2 + ROUNDING and y + h / 2 <= top + ROUNDING
               for (w, h), (x, y) in zip(sizes, spots))


def _batch(placements: dict, sizes: dict) -> dict:
    """`sizes_mm` are the parts' (width, height) as they lie on the plate, already turned."""
    names = [PART_NAMES[name] for name in placements]
    lying = [sizes[name][::-1] if at.degrees else sizes[name] for name, at in placements.items()]
    return {"id": "-".join(placements), "label": "All four walls" if set(placements) == set(WALL_IDS) else ", ".join(names),
            "parts": list(placements), "names": names, "placements": [list(at) for at in placements.values()],
            "sizes_mm": [[round(side, 1) for side in size] for size in lying]}


def _blocked_text(name: str, sizes: dict, bed: tuple) -> str:
    width, height = sizes[name]
    free = [bed[2] - bed[0] - 2 * PLATE_MARGIN, bed[3] - bed[1] - 2 * PLATE_MARGIN]
    return TOO_BIG.format(name=PART_NAMES[name], width=math.ceil(width), height=math.ceil(height), free_x=math.floor(free[0]), free_y=math.floor(free[1]))


def _revision(request: Request, bed: tuple, batches: list) -> str:
    settings = dataclasses.replace(request, gray=b"", alpha=None)
    digest = hashlib.sha256(request.gray)
    digest.update(request.alpha or b"")
    digest.update(repr((settings, tuple(bed), batches)).encode("utf-8"))
    return digest.hexdigest()[:REVISION_DIGITS]
