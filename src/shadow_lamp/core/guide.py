"""The assembly guide for one lamp: an HTML fragment the page shows and prints (Save as PDF).

The steps come first, each with a drawing; the numbers behind the lamp follow. The strip fits the page's
width, its panels numbered: at true size it is longer than a sheet of paper. Plain markup only: no script,
no pictures from elsewhere.
"""
from __future__ import annotations

import math
from html import escape

from .box import (
    BOX_NEW, BOX_OPEN_QUESTIONS, GROOVE_WIDTH, LONG_SIDE_MM, SCREW_HOLE, SHORT_SIDE_MM, SOCKET_CLEARANCE, STEM_NEAR, WALL_THICKNESS, WIRE_HOLE, WIRE_Y, handle_shadow_cm, make_box, screw_points,
)
from .build import PANEL_SETTINGS, PART_VIEW_GAP_MM, Request, strip_size
from .front import FrontSpec, front_sizes
from .guide_drawings import box_overview, box_step_drawings, step_drawings
from .lithophane.color import COLOR_LAYER_HEIGHT, FIRST_LAYER_HEIGHT
from .optics import LAMPS
from .parts import KEYHOLE_HEAD, KEYHOLE_SLOT, KEYHOLE_SPACING, KIT_DIAMETER, outer_radius
from .panels import HINGE_WIDTH, outer_half_width, piece_ranges
from .wiring import BESIDES_THE_LIGHT, CIRCUIT_NEW, HANG, LIGHT, TEST, light_card

SHAPE_NAMES = {"square": "Square", "hexagon": "Hexagon", "octagon": "Octagon", "round": "Round (24 panels)"}
FRAME_NAMES = {"circle": "Circle", "rectangle": "Picture's rectangle"}
FOLD_FILL = "#8d857b"  # the one-layer folds between the panels: closed, but not wall
KIT_SHOPPING = [  # for the four folding lamps; the tab and docs/PLUGIN.md have the same lines
    f"Bambu Lab LED Lamp Kit 001: the round light, {KIT_DIAMETER:g} mm across, with its cable",
    "A 5 V USB charger",
    "Two screws with heads 5 to 7.5 mm wide",
    "Superglue: a drop for the ring's open corner, and for a strip that is printed in pieces",
]
STRIP_LABEL_MM = 6  # room under the strip for the panel numbers
BOX_LABELS_PER_WIDTH = 60  # the walls' names, as a share of the four walls' width together


def _strip_svg(request: Request, part_view: dict) -> str:
    """The panels side by side as on the plate, seen from the inner face, in millimeters."""
    length, width = strip_size(request.lamp, request.light_height)
    half = outer_half_width(request.lamp)
    step = 2 * half + PART_VIEW_GAP_MM  # the flat view keeps a gap between panels; on the strip they touch
    paths = []
    for loop in part_view["loops"]:
        panel = round(sum(x for x, _ in loop) / len(loop) / step)
        points = " L".join(f"{x - panel * PART_VIEW_GAP_MM + half:.2f},{part_view['top'] - y:.2f}" for x, y in loop)
        paths.append(f"M{points} Z")
    folds = "".join(f'<rect x="{2 * joint * half - HINGE_WIDTH / 2:.2f}" width="{HINGE_WIDTH:g}" height="{width:.2f}" fill="{FOLD_FILL}"/>'
                    for joint in range(1, request.lamp.sides))
    names = "".join(f'<text x="{step_x:.1f}" y="{width + STRIP_LABEL_MM:.1f}" text-anchor="middle" font-size="{STRIP_LABEL_MM - 1:g}">{panel + 1}</text>'
                    for panel in range(request.lamp.sides) for step_x in [(2 * panel + 1) * half])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {length:.2f} {width + STRIP_LABEL_MM + 1:.2f}">'
            f'<path d="{" ".join(paths)}" fill="#222" fill-rule="evenodd"/>{folds}{names}</svg>')


def _rows(pairs: list) -> str:
    return "".join(f"<tr><th>{escape(name)}</th><td>{escape(value)}</td></tr>" for name, value in pairs)


TROUBLE = [
    "Soft everywhere: the kit is not flat on its ledge, or the lamp stands off the wall.",
    "One slice of the picture out of place: that panel is not down in its groove.",
    "The whole picture turned: panel 1 is not at the notch.",
    "Gray instead of dark: another lamp is on, or the filament lets light through. Black stops it.",
]


BOX_TROUBLE = [
    "Lines do not meet at a corner: a wall is not down in its groove, or two walls have changed places. Count the dots.",
    "The picture sits to one side: the LED is not over the middle, or the handle leans.",
    "The picture is too big or too small: check the LED height.",
    "A dark wedge straight below the box: that is the handle's own shadow. It is normal, and the preview does not draw it.",
    "The LED stays dark: go through the checks in step 5.",
    "Gray instead of dark: another lamp is on, or the walls let light through. Opaque black stops it.",
]


# A box with a photo front: what it does instead of the first two steps, and what follows the last one.
WHITE_PHOTO_PLATE = ["White photo plate: the photo panel alone, smooth face down, in white. 100% scale, solid fill, no supports, no adaptive layers. First layer 0.20 mm, the others 0.10 mm. Check that it sticks and that no edge lifts."]
COLOR_PHOTO_PLATE = [
    "Color photo plate: load White, Cyan, Magenta and Yellow in the AMS. Before you slice, check in Prepare that each body of the photo has its own color: front_panel_white, front_panel_cyan, front_panel_magenta, front_panel_yellow.",
    f"Print the photo panel alone, smooth face down. 100% scale, solid fill, no supports, no adaptive layers. First layer {FIRST_LAYER_HEIGHT:.2f} mm, the others {COLOR_LAYER_HEIGHT:.2f} mm: the colors are whole layers, so another height changes them.",
    "Keep the prime tower on: it cleans the nozzle at every change of color. The photo lies toward the front of the plate, so the tower has room behind it. If the two touch in Prepare, drag them apart before you slice.",
    "Purge well from a dark color to white. Check that the panel sticks and that no edge lifts.",
]


def _front_beginning(photo_plate: list) -> list:
    return [
        ("Print the parts", [
            "Dark plates: the walls with OUT facing up, the handle on its side, the collar with its flat face down, the bezel with its viewer face down. Opaque dark filament, no supports.",
            "White reflector plate: the back panel, in opaque matte white, groove up.",
            *photo_plate,
        ]),
        ("Take the matte white back", "Use a matte white back. Leave the photo pocket empty. The white face sends more light to the photo."),
    ]


FRONT_END = [
    ("Bond the collar, cable unplugged", [
        "Unplug the cable and take the lamp off the wall.",
        "Lay the collar on the front ends of the walls, stepped side toward them, so that each step meets its matching wall end.",
        "Glue it there. Keep adhesive outside the opening, and let it set.",
    ]),
    ("Lay the photo in the bezel", "Lay the bezel face down. Place the photo smooth side down in it, with the top of the photo toward the side that goes to wall 3 (three dots, the top)."),
    ("Close the front", [
        "Seat the cover on the collar, the top of the photo at wall 3.",
        "Apply removable opaque tape across the outer seam between bezel and collar, clear of the cutouts in the walls. No glue here: the front has to come off again.",
        "Check that the tape holds the cover before you hang the lamp. Support the cover while you take the tape off.",
        "Hang the lamp and plug it in.",
    ]),
]
ONE_FEEDER = "One feeder is enough: finish the dark plates. Unload the dark filament, load white, and purge until clean. Print the reflector and photo."
FOUR_COLORS = "The dark plates and the reflector print in one filament each. Only the photo plate needs the AMS, with White, Cyan, Magenta and Yellow in four slots. The colors in the preview are simulated, so expect the print to differ."
FRONT_TAPE = "Removable opaque tape, for the seam between bezel and collar"


def _pieces_note(request: Request) -> str:
    """How the strip's pieces join, when the plate was too small for one."""
    ranges = piece_ranges(request.lamp.sides, request.pieces)
    if len(ranges) < 2:
        return ""
    names = [f"{first + 1}-{end}" if end > first + 1 else f"{end}" for first, end in ranges]
    return f" The strip comes in {len(names)} pieces: glue panels {', '.join(names[:-1])} and {names[-1]} end to end first."


def _steps(request: Request) -> str:
    """Each step as a list item: its drawing, what to do in a few words, and what to watch for."""
    steps = [
        ("Print the parts flat", "Black filament, no supports. The cap in PETG if you have it: the kit runs warm."),
        ("Fold the strip into a ring", "Slowly at each hinge, the side marked IN inward and UP toward the cap, until the edges meet." + _pieces_note(request)),
        ("Screw the base to the wall", f"Two screws {KEYHOLE_SPACING:g} mm apart, notch at the bottom."),
        ("Stand the ring in the groove", "Panel 1, the one with a small hole at its foot, goes at the notch. A drop of glue at the open corner holds it."),
        ("Drop the LED kit into the cap", "From the open side, lit face first, until it rests on the ledge. The cable leaves through the slot."),
        ("Press the cap on", "Cable slot pointing down. Plug it in and turn the room light off."),
    ]
    return "".join(f"<li>{drawing}<b>{number}. {escape(title)}</b>{escape(text)}</li>"
                   for number, (drawing, (title, text)) in enumerate(zip(step_drawings(request.lamp.sides), steps), 1))


def _bullets(lines: list) -> str:
    return f'<ul class="do">{"".join(f"<li>{escape(line)}</li>" for line in lines)}</ul>'


def _groups(groups: list) -> str:
    """Short lists under headings of their own, from (heading, lines)."""
    return "".join(f"<b>{escape(heading)}</b>{_bullets(lines)}" for heading, lines in groups)


def _step(number: int, drawing: str, title: str, text: str | list) -> str:
    """A list of instructions, or of (heading, instructions), gets the guide's full width; a sentence or two share a row with other steps."""
    head = f"<b>{number}. {escape(title)}</b>"
    if isinstance(text, str):
        return f"<li>{drawing}{head}{escape(text)}</li>"
    return f'<li class="wide">{drawing}<div>{head}{_groups(text) if isinstance(text[0], tuple) else _bullets(text)}</div></li>'


def _box_steps(request: Request, preview: dict) -> str:
    """The box's own steps. The baffle's step is there only when the user chose the baffle."""
    shield = [("Glue on the LED shade", "The 12 mm square, on the room side of the hook, its middle over the LED. It is designed to hide the LED from people in front of the lamp without blocking light on its way to the wall.")]
    options, slot = request.box, (math.floor(STEM_NEAR - SOCKET_CLEARANCE), math.ceil(-WIRE_Y + WIRE_HOLE / 2))
    photo_sized = sorted((options.width_mm, options.height_mm)) == [SHORT_SIDE_MM, LONG_SIDE_MM]
    print_size = "A 10 × 15 cm print (trim a 4 × 6 in one a little) fits the pocket of the back panel" if photo_sized else f"Cut a print to {options.width_mm:g} × {options.height_mm:g} mm and lay it in the pocket of the back panel (a 10 × 15 cm print fits a box of {SHORT_SIDE_MM:g} × {LONG_SIDE_MM:g} mm)"
    screws_apart = round(screw_points(make_box(options))[1][0] * 2)
    beginning = [
        ("Print the parts flat", "Opaque black filament, no supports. Print every plate in the list below."),
        ("Lay in the photo, if you like", f"{print_size}. Cut a slot 5 mm wide in it, from {slot[0]} to {slot[1]} mm below its middle, where the handle and the leads go through."),
    ]
    has_front = request.front is not None
    if has_front:
        beginning = _front_beginning(COLOR_PHOTO_PLATE if request.front.is_color else WHITE_PHOTO_PLATE)
    steps = [
        *beginning,
        ("Seat the LED and the handle", f"Note which of the LED's leads is plus before you glue anything. Glue the LED under the tip of the hook, its lit face toward the back panel. Lead its wires along the lower side of the stem and through the {WIRE_HOLE:g} mm hole, and let them come straight out of the back for now. Fix them to the stem near the LED with a drop of superglue, so that a pull never reaches the LED. "
         f"Try the stem in its socket, without glue: the LED should be {preview['led_from_back']:g} mm from the back panel's inner face and over its middle. Leave the handle loose until the light has worked; it is glued in step 5."),
        ("Wire the light, cable unplugged", light_card(preview["lead_cm"])),
        ("Test the light, then unplug", TEST),
        *(shield if options.baffle else []),
        ("Stand the walls in the groove", "The side marked OUT faces outward. Start at the bottom with wall 1 (one dot), then go counterclockwise seen from the room: "
         "right (two dots), top (three), left (four). The side walls cover the ends of the top and bottom walls. Tape the corners, and the walls to the back panel. No glue yet."),
        ("Hang it, cable unplugged", " ".join([f"Two screws, {screws_apart} mm apart, through the holes in the upper edge. The leads leave at the bottom.", *HANG])),
        ("Light it, then glue the corners", LIGHT),
        *(FRONT_END if has_front else []),
    ]
    return "".join(_step(number, drawing, title, text)
                   for number, (drawing, (title, text)) in enumerate(zip(box_step_drawings(options.baffle, has_front, has_front and request.front.is_color), steps, strict=True), 1))


def _walls_svg(part_view: dict) -> str:
    """The four walls side by side, seen from outside with the foot down, in millimeters."""
    width, height = part_view["right"] - part_view["left"], part_view["top"] - part_view["bottom"]
    path = " ".join("M" + " L".join(f"{x - part_view['left']:.1f},{part_view['top'] - y:.1f}" for x, y in loop) + " Z" for loop in part_view["loops"])
    letters = width / BOX_LABELS_PER_WIDTH
    names = "".join(f'<text x="{label["x"] - part_view["left"]:.1f}" y="{height + 1.5 * letters:.1f}" text-anchor="middle" font-size="{letters:.1f}">{escape(label["text"])}</text>'
                    for label in part_view["labels"])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {width:.1f} {height + 2 * letters:.1f}">'
            f'<path d="{path}" fill="#222" fill-rule="evenodd"/>{names}</svg>')


def _batch_list(plan: dict) -> str:
    if not plan["batches"]:
        return f"<p>{escape(plan['message'])}</p>"
    count = len(plan["batches"])
    more = "" if count == 1 else (
        f"<p>Slice and print plate 1. If you changed anything in the project that you want to keep, save it (Ctrl+S in Prepare). Then go back to the tab and press Add plate 2 of {count}. If OrcaSlicer asks how to open the file, choose Open as project: the new plate takes the place of the printed one. "
        "To keep all plates in one project, add an empty plate in Prepare, click on it, press Add and choose Import geometry only.</p>")
    items = "".join(f"<li>☐ Plate {number}: {escape(', '.join(batch['names']))}</li>" for number, batch in enumerate(plan["batches"], 1))
    return f'<ul class="plates">{items}</ul>{more}'


def _front_numbers(front: FrontSpec) -> list:
    sizes = front_sizes(front)
    return [
        ("Panel size", "{:.1f} × {:.1f} mm".format(*sizes["panel"])), ("Visible area", "{:.1f} × {:.1f} mm".format(*sizes["visible"])),
        ("Assembled depth", f"{sizes['assembled_depth']:.1f} mm from the wall to the front of the bezel"),
    ]


def _feeder_note(front: FrontSpec | None) -> str:
    if front is None:
        return ""
    return f"<p>{FOUR_COLORS if front.is_color else ONE_FEEDER}</p>"


def _box_guide_html(request: Request, preview: dict) -> str:
    options, box, front = request.box, make_box(request.box), request.front
    numbers = [
        ("Shadow", f"{2 * box.frame_half[0] / 10:.1f} × {2 * box.frame_half[1] / 10:.1f} cm"),
        ("Inside of the box", f"{options.width_mm:g} × {options.height_mm:g} × {options.depth_mm:g} mm"),
        ("Back panel", f"{2 * box.back_half[0]:.1f} × {2 * box.back_half[1]:.1f} mm"),
        ("Handle's shadow", f"a dark wedge below the box, about {handle_shadow_cm(box)} cm wide at the picture's lower edge"),
        ("LED height", f"{preview['led_from_back']:g} mm from the back panel's inner face, {preview['led_height']:g} mm from the wall"),
        *(_front_numbers(front) if front else []),
    ]
    details = [
        ("Walls", f"{WALL_THICKNESS:g} mm thick, in a groove {GROOVE_WIDTH:g} mm wide"), ("Screw holes", f"two, {SCREW_HOLE:g} mm"),
        ("LED shade", "included" if options.baffle else "not included"),
        ("Slicer settings sent with the parts", f"infill {PANEL_SETTINGS['sparse_infill_density']} on every part; Arachne walls on the four walls"),
    ]
    return (
        '<article class="guide"><h1>Putting your rectangular box lamp together</h1>'
        f'<p><b>{BOX_NEW}</b> {BOX_OPEN_QUESTIONS} {CIRCUIT_NEW} Try how the printed parts fit before you glue anything.</p>'
        '<p>The light is a small soldering job. Read step 4 before you print: it says what the light needs and who it is for.</p>'
        f'<ol class="guide-steps">{_box_steps(request, preview)}</ol>'
        f'<h2>Seen from the room</h2><div class="overview">{box_overview(options.width_mm, options.height_mm)}</div>'
        f'<h2>What to buy</h2><p>For the light: see step 4. For the rest:</p>{_bullets([*BESIDES_THE_LIGHT, FRONT_TAPE] if front else BESIDES_THE_LIGHT)}'
        f'<h2>What to print</h2>{_feeder_note(front)}{_batch_list(preview["print"])}'
        '<h2>Your walls</h2><p>Seen from outside, foot down. Dark is plastic, white is where the light gets out.</p>'
        f'<div class="strip">{_walls_svg(preview["part_view"])}</div>'
        f'<h2>If the shadow looks wrong</h2><p><b>Unplug the cable before you touch anything.</b></p><ul>{"".join(f"<li>{escape(line)}</li>" for line in BOX_TROUBLE)}</ul>'
        '<h2>The numbers</h2><p>The numbers and the picture on the wall come from our own simulation; no Shadow Lamp has been measured on a real wall yet.</p>'
        f'<div class="tables"><table>{_rows(numbers)}</table><table>{_rows(details)}</table></div></article>'
    )


def guide_html(request: Request, preview: dict) -> str:
    """For a box, `preview` also holds the plates' plan under "print"."""
    if request.box is not None:
        return _box_guide_html(request, preview)
    size, fit = preview["size"], preview["fit"]
    shape = SHAPE_NAMES[request.shape]
    sides = LAMPS[request.shape].sides
    numbers = [
        ("Shadow width", f"{size['circle_cm']:g} cm ({size['circle_cm'] / 2.54:.1f} in)"),
        ("Lamp width", f"{size['lamp_mm']} mm"), ("Reach", f"{size['reach']:g} x the lamp"),
        ("Fit", f"{round(fit['score'] * 100)}% (our simulation)"), ("Edge length", f"{fit['edge_length']:g} picture widths ({fit['edge_word']})"),
        ("Light at the edge", f"1/{size['edge_light']} of the middle"),
    ]
    settings = [
        ("Shape", f"{shape}, {sides} panels"), ("Lit area", FRAME_NAMES[request.frame]),
        ("Light distance", f"{request.light_height:g} mm from the wall"), ("Kit window", f"{request.window_mm} mm"),
        ("Nozzle", f"{request.nozzle_mm:g} mm"), ("Bar width", f"{request.bar_width:g} mm"),
        ("Thin lines thickened to", f"{request.min_line_mm:g} mm" if request.min_line_mm else "not changed"),
        ("Faint pieces", "left out" if request.drop_faint else "kept"),
        ("Slicer settings sent with the parts", f"infill {PANEL_SETTINGS['sparse_infill_density']} on every part; Arachne walls on the panels"),
    ]
    holes = [
        ("Keyholes in the base", f"two, {KEYHOLE_SPACING:g} mm apart: {KEYHOLE_HEAD:g} mm head opening, {KEYHOLE_SLOT:g} mm slot; screws with 5 to 7.5 mm heads"),
        ("Kit pocket in the cap", f"for Bambu Lab's LED Lamp Kit 001, {KIT_DIAMETER:g} mm across"),
        ("Window in the cap", f"{request.window_mm} mm"), ("Base and cap", f"{2 * outer_radius(request.lamp):.0f} mm across"),
    ]
    return (
        f'<article class="guide"><h1>Putting your {escape(shape.lower())} lamp together</h1>'
        f'<ol class="guide-steps">{_steps(request)}</ol>'
        f'<h2>What to buy</h2>{_bullets(KIT_SHOPPING)}'
        f'<h2>Your strip</h2><p>Seen from the inner face, panel 1 on the left. Dark is plastic, gray lines are the folds, white is where the light gets out.</p>'
        f'<div class="strip">{_strip_svg(request, preview["part_view"])}</div>'
        f'<h2>If the shadow looks wrong</h2><ul>{"".join(f"<li>{escape(line)}</li>" for line in TROUBLE)}</ul>'
        f'<h2>The numbers</h2><p>The numbers and the picture on the wall come from our own simulation; no Shadow Lamp has been measured on a real wall yet.</p>'
        f'<div class="tables"><table>{_rows(numbers)}</table><table>{_rows(settings)}</table></div>'
        f'<table>{_rows(holes)}</table></article>'
    )
