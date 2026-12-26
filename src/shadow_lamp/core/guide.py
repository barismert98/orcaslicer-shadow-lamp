"""The assembly guide for one lamp: an HTML fragment the page shows and prints (Save as PDF).

The steps come first, each with a drawing; the numbers behind the lamp follow. The strip fits the page's
width, its panels numbered: at true size it is longer than a sheet of paper. Plain markup only: no script,
no pictures from elsewhere.
"""
from __future__ import annotations

from html import escape

from .build import PANEL_SETTINGS, PART_VIEW_GAP_MM, Request, strip_size
from .guide_drawings import step_drawings
from .optics import LAMPS
from .parts import KEYHOLE_HEAD, KEYHOLE_SLOT, KEYHOLE_SPACING, KIT_DIAMETER, outer_radius
from .panels import HINGE_WIDTH, outer_half_width, piece_ranges

SHAPE_NAMES = {"square": "Square", "hexagon": "Hexagon", "octagon": "Octagon", "round": "Round (24 panels)"}
FRAME_NAMES = {"circle": "Circle", "rectangle": "Picture's rectangle"}
FOLD_FILL = "#8d857b"  # the one-layer folds between the panels: closed, but not wall
STRIP_LABEL_MM = 6  # room under the strip for the panel numbers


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


def guide_html(request: Request, preview: dict) -> str:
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
