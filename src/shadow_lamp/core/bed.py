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
from .front import BEZEL, COLLAR, COLOR_GENERATOR_VERSION, FRONT_PART_NAMES, GENERATOR_VERSION, PANEL, front_part_sizes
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
TOO_BIG_WITH_FRONT = "{name} needs {width} × {height} mm. Reduce the Box dimensions or choose a larger printer."
NO_ROOM_FOR_TOWER = ("The color photo needs {width} × {height} mm, and the prime tower needs room behind it."
                     " This plate has {free_x} × {free_y} mm left for the photo. Reduce the Box dimensions or choose a larger printer.")

# OrcaSlicer prints the prime tower on the plate that changes filament, so a color photo has to share its plate with it.
# A tower nobody has moved stands at the back, its brim WIPE_TOWER_AUTO_MARGIN from the edge (libslic3r.h, v2.5.0); a 3MF
# without project settings cannot move it. Its size is only known after slicing: for three changes of 45 mm³ in 0.08 mm
# layers OrcaSlicer's estimate comes to about 57 mm with ribs and brim.
# A plate too small for that still takes both once the reader drags the tower to the edge, so that room is tried second.
TOWER_SIDE = 60.0
TOWER_ROOMS = (TOWER_SIDE + 15.0, TOWER_SIDE + 2.0)

# What a plate of a box with a photo front is printed in. A color photo takes all four of its filaments at once.
DARK, REFLECTOR, PHOTO, COLOR_PHOTO = "dark", "reflector", "photo", "color_photo"
MATERIAL_LABELS = {DARK: "Dark filament", REFLECTOR: "White reflector", PHOTO: "White photo", COLOR_PHOTO: "Color photo"}
ALL_PART_NAMES = {**PART_NAMES, **FRONT_PART_NAMES}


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
    that the user chose on an older one can be told apart. A box with a photo front gets its plates by material.
    """
    sizes = _all_sizes(request)
    problems, batches = _planned(request, sizes, bed)
    return {
        "center": [(bed[0] + bed[2]) / 2, (bed[1] + bed[3]) / 2],
        "bed_mm": [round(bed[2] - bed[0]), round(bed[3] - bed[1])], "fits": not problems, "too_big": problems,
        "one_plate": len(batches) == 1,  # never with a photo front: its three materials take a plate each
        "batches": batches, "message": _blocked_text(request, problems[0], sizes, bed) if problems else "",
        "revision": _revision(request, bed, batches),
    }


def _all_sizes(request: Request) -> dict:
    """(width, height) on the plate of every part of the box by its ID, the front's parts among them."""
    sizes = part_sizes(request.box)
    return sizes if request.front is None else {**sizes, **front_part_sizes(request.front)}


def _planned(request: Request, sizes: dict, bed: tuple) -> tuple:
    """(the parts no plate of this size takes, the batches). No batch is planned while a part is too big."""
    return _open_box_batches(request, sizes, bed) if request.front is None else _front_batches(request, sizes, bed)


def _open_box_batches(request: Request, sizes: dict, bed: tuple) -> tuple:
    walls, wall_problems = _wall_batches(plate_order(request.box), sizes, bed)
    hardware, hardware_problems = _hardware_batches([name for name in sizes if name not in WALL_IDS], sizes, bed)
    problems = wall_problems + hardware_problems
    return problems, [] if problems else [_batch(placements, sizes) for placements in walls + hardware]


def _front_batches(request: Request, sizes: dict, bed: tuple) -> tuple:
    """Of a box with a photo front. Only a color photo mixes filaments, and it shares its plate with nothing but the prime tower;
    for the rest one feeder is enough."""
    dark = [*plate_order(request.box), ("handle", 0), (COLLAR, 0), (BEZEL, 0)]
    tower = _tower_room(sizes, bed) if request.front.is_color else 0.0
    photo = (COLOR_PHOTO if request.front.is_color else PHOTO, [(PANEL, 0)], _before_tower(bed, tower))
    groups = [(DARK, dark, bed), (REFLECTOR, [("back", 0)], bed), photo]
    problems = [name for _, parts, free in groups for name, degrees in parts if _arranged([(name, degrees)], sizes, free) is None]
    if problems:
        return problems, []
    batches = [_material_batch(material, placements, sizes) for material, parts, free in groups for placements in _packed(parts, sizes, free)]
    if request.front.is_color:
        batches[-1]["tower_room"] = [bed[0], bed[3] - tower, bed[2], bed[3]]
    return [], batches


def _tower_room(sizes: dict, bed: tuple) -> float:
    """The depth kept for the prime tower at the back: the most that leaves the photo its place, or the least there is."""
    return next((room for room in TOWER_ROOMS if _arranged([(PANEL, 0)], sizes, _before_tower(bed, room))), min(TOWER_ROOMS))


def _before_tower(bed: tuple, room: float) -> tuple:
    return bed[0], bed[1], bed[2], bed[3] - room


def _packed(parts: list, sizes: dict, bed: tuple) -> list:
    """The placements of each plate: every part goes on the first plate that still takes it. Each fits a plate of its own."""
    plates = []  # of (the parts on it, their placements)
    for part in parts:
        for index, (group, _) in enumerate(plates):
            placements = _arranged([*group, part], sizes, bed)
            if placements is not None:
                plates[index] = ([*group, part], placements)
                break
        else:
            plates.append(([part], _arranged([part], sizes, bed)))
    return [placements for _, placements in plates]


def _material_batch(material: str, placements: dict, sizes: dict) -> dict:
    batch = _batch(placements, sizes)
    return {**batch, "material": material, "label": f"{MATERIAL_LABELS[material]}: {', '.join(batch['names'])}"}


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


def box_bed(request: Request, bounds: tuple, corners: list) -> tuple:
    """The rectangle to plan a box on: the whole plate, or on a round one the inner rectangle that takes the fewest Adds.

    Inside a circle a rectangle pays for width with height, so no fixed proportions suit every box. Each part asks for
    its own, lying either way, and so do all parts together. The plate's own proportions come first and win a tie.
    """
    whole = inner_rectangle(bounds, corners)
    if whole == bounds:
        return bounds
    sizes = _all_sizes(request)
    wanted = _wanted_sides(sizes) + (_sides_with_tower(sizes[PANEL]) if request.front is not None and request.front.is_color else [])
    beds = _distinct([whole, *(inner_rectangle(_covering(bounds, *sides), corners) for sides in wanted)])

    def cost(bed: tuple) -> tuple:
        problems, batches = _planned(request, sizes, bed)
        return bool(problems), len(batches)

    return min(beds, key=cost)


def _wanted_sides(sizes: dict) -> list:
    """(width, height) of the plate rectangles worth a try: what all parts need lying the same way, and what each needs alone."""
    needs = [(max(size) + 2 * PLATE_MARGIN, min(size) + 2 * PLATE_MARGIN) for size in sizes.values()]
    together = (max(long for long, _ in needs), max(short for _, short in needs))
    return [sides[::-1] if degrees else sides for sides in (together, *needs) for degrees in QUARTER_TURNS]


def _sides_with_tower(size: tuple) -> list:
    """(width, height) of the rectangles that take the color photo, lying either way, and the prime tower behind it."""
    return [(width + 2 * PLATE_MARGIN, depth + 2 * PLATE_MARGIN + max(TOWER_ROOMS)) for width, depth in (size, size[::-1])]


def _covering(bounds: tuple, width: float, height: float) -> tuple:
    """A rectangle of these proportions around the middle of `bounds` that holds all of it: inner_rectangle only shrinks."""
    middle_x, middle_y = (bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2
    scale = max((bounds[2] - bounds[0]) / width, (bounds[3] - bounds[1]) / height) / 2
    return middle_x - scale * width, middle_y - scale * height, middle_x + scale * width, middle_y + scale * height


def _distinct(beds: list) -> list:
    """`beds` in their order, without those that are another one again to the 3MF's last digit."""
    found = {}
    for bed in beds:
        found.setdefault(tuple(round(edge, PLACE_DIGITS) for edge in bed), bed)
    return list(found.values())


def inner_rectangle(bounds: tuple, corners: list) -> tuple:
    """`bounds` shrunk around its middle until it lies inside the plate's outline, a convex polygon such as a circle."""
    middle_x, middle_y = (bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2
    half_x, half_y = (bounds[2] - bounds[0]) / 2, (bounds[3] - bounds[1]) / 2
    share = 1.0
    for (x1, y1), (x2, y2) in zip(corners, [*corners[1:], *corners[:1]]):
        normal_x, normal_y = y2 - y1, x1 - x2
        reach = abs(normal_x) * half_x + abs(normal_y) * half_y  # of the rectangle's outermost corner toward this edge
        if reach > 0:
            share = min(share, abs(normal_x * (x1 - middle_x) + normal_y * (y1 - middle_y)) / reach)
    return middle_x - share * half_x, middle_y - share * half_y, middle_x + share * half_x, middle_y + share * half_y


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
    names = [ALL_PART_NAMES[name] for name in placements]
    lying = [sizes[name][::-1] if at.degrees else sizes[name] for name, at in placements.items()]
    return {"id": "-".join(placements), "label": "All four walls" if set(placements) == set(WALL_IDS) else ", ".join(names),
            "parts": list(placements), "names": names, "placements": [list(at) for at in placements.values()],
            "sizes_mm": [[round(side, 1) for side in size] for size in lying]}


def _blocked_text(request: Request, name: str, sizes: dict, bed: tuple) -> str:
    width, height = sizes[name]
    wording = TOO_BIG if request.front is None else TOO_BIG_WITH_FRONT
    if name == PANEL and request.front.is_color:
        wording, bed = NO_ROOM_FOR_TOWER, _before_tower(bed, min(TOWER_ROOMS))
    free = [bed[2] - bed[0] - 2 * PLATE_MARGIN, bed[3] - bed[1] - 2 * PLATE_MARGIN]
    return wording.format(name=ALL_PART_NAMES[name], width=math.ceil(width), height=math.ceil(height), free_x=math.floor(free[0]), free_y=math.floor(free[1]))


def _revision(request: Request, bed: tuple, batches: list) -> str:
    settings = dataclasses.replace(request, gray=b"", alpha=None)
    digest = hashlib.sha256(request.gray)
    digest.update(request.alpha or b"")
    digest.update(repr((settings, tuple(bed), batches)).encode("utf-8"))
    if request.front is not None:
        version = COLOR_GENERATOR_VERSION if request.front.is_color else GENERATOR_VERSION
        digest.update(repr((request.front.mode, request.front.photo_digest, version)).encode("utf-8"))
    return digest.hexdigest()[:REVISION_DIGITS]
