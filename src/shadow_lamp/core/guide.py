"""The assembly guide for one lamp: an HTML fragment the page shows and prints (Save as PDF).

The steps come first, each with a drawing; the numbers behind the lamp follow. The strip fits the page's
width, its panels numbered: at true size it is longer than a sheet of paper. Plain markup only: no script,
no pictures from elsewhere.
"""
from __future__ import annotations

from html import escape

from .box import GROOVE_WIDTH, SCREW_HOLE, WALL_THICKNESS, WIRE_HOLE, make_box, screw_points
from .build import PANEL_SETTINGS, PART_VIEW_GAP_MM, Request, strip_size
from .guide_drawings import box_overview, box_step_drawings, step_drawings
from .optics import LAMPS
from .parts import KEYHOLE_HEAD, KEYHOLE_SLOT, KEYHOLE_SPACING, KIT_DIAMETER, outer_radius
from .panels import HINGE_WIDTH, outer_half_width, piece_ranges

SHAPE_NAMES = {"square": "Square", "hexagon": "Hexagon", "octagon": "Octagon", "round": "Round (24 panels)"}
FRAME_NAMES = {"circle": "Circle", "rectangle": "Picture's rectangle"}
FOLD_FILL = "#8d857b"  # the one-layer folds between the panels: closed, but not wall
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
    "A dark line below the box: that is the handle's own shadow. It is normal.",
    "Gray instead of dark: another lamp is on, or the walls let light through. Opaque black stops it.",
]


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


def _box_steps(request: Request, preview: dict) -> str:
    """The box's own steps. The baffle's step is there only when the user chose the baffle."""
    shield = [("Glue on the LED baffle", "On the room side of the hook, right behind the LED. It keeps the LED's glare out of your eyes.")]
    steps = [
        ("Print the parts flat", "Opaque black filament, no supports. Print every plate in the list below."),
        ("Wire and test the LED", "A bare 0603 or 0805 chip LED with the resistor or driver it needs, run from a low-voltage supply. Light it before you fix it. "
         f"It sits under the hook with its lit face toward the wall, and the leads follow the stem to the {WIRE_HOLE:g} mm hole below the socket."),
        ("Dry-fit the handle and the leads", "Stem in the pocket of the back panel, leads through the hole and down the channel in the rear face. "
         f"The LED should be {preview['led_from_back']:g} mm from the back panel's inner face, over the middle, facing the wall. Glue the stem when it does."),
        *(shield if request.box.baffle else []),
        ("Stand the walls in the groove", "The side marked OUT faces outward. Start at the bottom with wall 1 (one dot), then go counterclockwise seen from the room: "
         "right (two dots), top (three), left (four)."),
        ("Check the picture before gluing", "The side walls cover the ends of the top and bottom walls. Hold the box on the wall, light the LED and look: "
         "the picture's lines should meet at the four corners. Then glue the corners so no light leaks."),
        ("Hang it", f"Two screws, {round(screw_points(make_box(request.box))[1][0] * 2)} mm apart, through the holes in the upper edge. The leads leave at the bottom."),
    ]
    return "".join(f"<li>{drawing}<b>{number}. {escape(title)}</b>{escape(text)}</li>"
                   for number, (drawing, (title, text)) in enumerate(zip(box_step_drawings(request.box.baffle), steps), 1))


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
    items = "".join(f"<li>☐ Plate {number}: {escape(', '.join(batch['names']))}</li>" for number, batch in enumerate(plan["batches"], 1))
    return f'<ul class="plates">{items}</ul>'


def _box_guide_html(request: Request, preview: dict) -> str:
    options, box = request.box, make_box(request.box)
    numbers = [
        ("Shadow", f"{2 * box.frame_half[0] / 10:.1f} × {2 * box.frame_half[1] / 10:.1f} cm"),
        ("Inside of the box", f"{options.width_mm:g} × {options.height_mm:g} × {options.depth_mm:g} mm"),
        ("Back panel", f"{2 * box.back_half[0]:.1f} × {2 * box.back_half[1]:.1f} mm"),
        ("LED height", f"{preview['led_from_back']:g} mm from the back panel's inner face, {preview['led_height']:g} mm from the wall"),
    ]
    details = [
        ("Walls", f"{WALL_THICKNESS:g} mm thick, in a groove {GROOVE_WIDTH:g} mm wide"), ("Screw holes", f"two, {SCREW_HOLE:g} mm"),
        ("LED baffle", "included" if options.baffle else "not included"),
        ("Slicer settings sent with the parts", f"infill {PANEL_SETTINGS['sparse_infill_density']} on every part; Arachne walls on the four walls"),
    ]
    return (
        '<article class="guide"><h1>Putting your rectangular box lamp together</h1>'
        f'<ol class="guide-steps">{_box_steps(request, preview)}</ol>'
        f'<h2>Seen from the room</h2><div class="overview">{box_overview(options.width_mm, options.height_mm)}</div>'
        f'<h2>What to print</h2>{_batch_list(preview["print"])}'
        '<h2>Your walls</h2><p>Seen from outside, foot down. Dark is plastic, white is where the light gets out.</p>'
        f'<div class="strip">{_walls_svg(preview["part_view"])}</div>'
        f'<h2>If the shadow looks wrong</h2><ul>{"".join(f"<li>{escape(line)}</li>" for line in BOX_TROUBLE)}</ul>'
        '<h2>The numbers</h2><p>The numbers and the picture on the wall come from our own simulation; no Shadow Lamp has been tested on a real wall yet.</p>'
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
        f'<h2>Your strip</h2><p>Seen from the inner face, panel 1 on the left. Dark is plastic, gray lines are the folds, white is where the light gets out.</p>'
        f'<div class="strip">{_strip_svg(request, preview["part_view"])}</div>'
        f'<h2>If the shadow looks wrong</h2><ul>{"".join(f"<li>{escape(line)}</li>" for line in TROUBLE)}</ul>'
        f'<h2>The numbers</h2><p>The numbers and the picture on the wall come from our own simulation; no Shadow Lamp has been tested on a real wall yet.</p>'
        f'<div class="tables"><table>{_rows(numbers)}</table><table>{_rows(settings)}</table></div>'
        f'<table>{_rows(holes)}</table></article>'
    )
