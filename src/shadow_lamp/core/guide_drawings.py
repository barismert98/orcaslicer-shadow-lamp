"""The assembly guide's small drawings, as SVG text: six in the kit lamp's own number of sides, and the box's own set.

Schematic, not to scale: each shows one action. The wall is always the light bar, the light is always amber.
"""
from __future__ import annotations

import math

from .wiring import RESISTOR_OHM

VIEW_WIDTH, VIEW_HEIGHT = 220, 140
PART, PART_LIGHT, LINE, WALL, LIGHT, ACTION = "#2b2724", "#6b625a", "#8c8279", "#d8cdbd", "#f0b44c", "#c2571a"
RING = 46  # the lamp seen from the room, half its width in drawing units
MOST_DRAWN_FOLDS = 8  # a strip of 24 panels would read as hatching at this size


def _svg(body: str, label: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VIEW_WIDTH} {VIEW_HEIGHT}" role="img" aria-label="{label}" '
            f'font-family="sans-serif" font-size="9" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')


def _corners(sides: int, x: float, y: float, radius: float) -> list:
    """The lamp's outline with a flat side at the bottom, where panel 1 stands, starting at that side."""
    half = math.pi / sides
    return [(x + radius * math.sin(half + 2 * half * i), y + radius * math.cos(half + 2 * half * i)) for i in range(sides)]


def _polygon(points: list, style: str) -> str:
    return f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}" {style}/>'


def _arrow(x1: float, y1: float, x2: float, y2: float) -> str:
    angle = math.atan2(y2 - y1, x2 - x1)
    head = " ".join(f"{x2 - 7 * math.cos(angle + turn):.1f},{y2 - 7 * math.sin(angle + turn):.1f}" for turn in (-0.5, 0.5))
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{ACTION}" stroke-width="2.5"/>'
            f'<polygon points="{x2},{y2} {head}" fill="{ACTION}" stroke="{ACTION}"/>')


def _text(x: float, y: float, words: str, color: str = PART, anchor: str = "middle") -> str:
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}">{words}</text>'


def _rect(x: float, y: float, width: float, height: float, fill: str, extra: str = "") -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}" fill="{fill}" {extra}/>'


def _flat_strip(sides: int, x: float, y: float, width: float, height: float) -> str:
    count = min(sides, MOST_DRAWN_FOLDS)
    step = width / count
    windows = "".join(_rect(x + step * i + step * 0.25, y + height * 0.3, step * 0.5, height * 0.4, "#f3efe8", 'rx="2"') for i in range(count))
    folds = "".join(f'<line x1="{x + step * i:.1f}" y1="{y}" x2="{x + step * i:.1f}" y2="{y + height}" stroke="{LINE}" stroke-dasharray="2 2"/>'
                    for i in range(1, count))
    return _rect(x, y, width, height, PART) + windows + folds


def _base(sides: int, x: float, y: float) -> str:
    keyholes = "".join(f'<circle cx="{x + side}" cy="{y + 3}" r="5" fill="{WALL}"/>' + _rect(x + side - 2.5, y - 9, 5, 12, WALL, 'rx="2.5"')
                       for side in (-14, 14))
    return (f'<circle cx="{x}" cy="{y}" r="{RING + 8}" fill="{PART}"/>'
            + _polygon(_corners(sides, x, y, RING), f'fill="none" stroke="{PART_LIGHT}" stroke-width="4"')
            + keyholes + f'<path d="M{x - 5} {y + RING + 9} L{x} {y + RING + 1} L{x + 5} {y + RING + 9} Z" fill="{WALL}"/>')


def _print(sides: int) -> str:
    return _svg(_flat_strip(sides, 16, 14, 188, 38)
                + f'<circle cx="70" cy="94" r="30" fill="{PART}"/><circle cx="150" cy="94" r="30" fill="{PART}"/>'
                + _text(70, 97, "base", "#fff") + _text(150, 97, "cap", "#fff"), "The strip, the base and the cap, flat")


def _fold(sides: int) -> str:
    ring = _corners(sides, 166, 74, 38)
    return _svg(_flat_strip(sides, 10, 56, 78, 34) + _arrow(96, 73, 116, 73)
                + _polygon(ring, f'fill="none" stroke="{PART}" stroke-width="6"')
                + _text(166, 77, "IN") + _text(49, 48, "UP: toward the cap"), "The flat strip folds into a ring, the side marked IN inward")


def _screw(sides: int) -> str:
    return _svg(_rect(0, 0, VIEW_WIDTH, VIEW_HEIGHT, WALL) + _base(sides, 88, 66)
                + _arrow(178, 128, 104, 122) + _text(186, 122, "notch down", ACTION), "The base on the wall, its notch at the bottom")


def _stand(sides: int) -> str:
    corners = _corners(sides, 88, 66, RING)
    first = corners[0], corners[-1]
    foot = f'x1="{first[1][0]:.1f}" y1="{first[1][1]:.1f}" x2="{first[0][0]:.1f}" y2="{first[0][1]:.1f}"'
    return _svg(_rect(0, 0, VIEW_WIDTH, VIEW_HEIGHT, WALL) + _base(sides, 88, 66)
                + _polygon(corners, 'fill="none" stroke="#fff" stroke-width="5"')
                + f'<line {foot} stroke="{ACTION}" stroke-width="6"/>'
                + _arrow(178, 128, 112, 113) + _text(184, 112, "panel 1", ACTION) + _text(184, 122, "at the notch", ACTION),
                "The panels stand in the groove of the base, panel 1 at the notch")


def _side_cap(x: float, y: float) -> str:
    """The cap cut through, its window toward the bottom of the drawing."""
    return (f'<path d="M{x} {y} v30 h38 v-7 h-26 v-23 Z M{x + 104} {y} v30 h-38 v-7 h26 v-23 Z" fill="{PART}"/>')


def _drop_kit(_sides: int) -> str:
    return _svg(_side_cap(58, 78) + _rect(76, 26, 68, 16, PART_LIGHT, 'rx="3"') + _rect(92, 42, 36, 4, LIGHT)
                + f'<path d="M144 34 C176 34 176 60 200 60" fill="none" stroke="{LINE}" stroke-width="3"/>'
                + _arrow(110, 52, 110, 82) + _text(110, 20, "LED kit, lit face down") + _text(110, 122, "window of the cap, face down on the table"),
                "The LED kit drops into the open side of the cap, lit face first")


def _press_cap(_sides: int) -> str:
    walls = _rect(70, 72, 6, 50, PART) + _rect(144, 72, 6, 24, PART) + _rect(144, 108, 6, 14, PART)
    rays = f'<path d="M110 70 L214 124 L214 128 L150 108 L150 96 Z" fill="{LIGHT}" opacity="0.55"/>'
    return _svg(_rect(0, 128, VIEW_WIDTH, 12, WALL) + rays + walls + _rect(62, 122, 96, 6, PART) + _rect(62, 54, 96, 16, PART, 'rx="3"')
                + f'<circle cx="110" cy="72" r="4" fill="{LIGHT}"/>' + _arrow(110, 18, 110, 46)
                + _text(150, 32, "cap") + _text(34, 137, "wall"), "The cap presses onto the panels and the light falls on the wall")


def step_drawings(sides: int) -> list:
    """Print, fold, screw, stand, drop the kit in, press the cap on."""
    return [draw(sides) for draw in (_print, _fold, _screw, _stand, _drop_kit, _press_cap)]


# --- The rectangular box, seen from the room unless a drawing says otherwise ---

BOX_LEFT, BOX_TOP, BOX_WIDTH, BOX_HEIGHT = 62, 28, 96, 72
BOX_MIDDLE_X, BOX_MIDDLE_Y = BOX_LEFT + BOX_WIDTH / 2, BOX_TOP + BOX_HEIGHT / 2
BOX_LINE = 5
RED_Y, BLACK_Y = 46, 92  # the two sides of the circuit in the wiring drawing
OVERVIEW_SIDE, OVERVIEW_MIDDLE_Y = 108, 78  # the longer side and the middle of the box in its overview, in true proportions


def _box_back() -> str:
    screws = "".join(f'<circle cx="{BOX_MIDDLE_X + side}" cy="{BOX_TOP - 9}" r="3" fill="{WALL}"/>' for side in (-28, 28))
    return _rect(BOX_LEFT - 18, BOX_TOP - 18, BOX_WIDTH + 36, BOX_HEIGHT + 36, PART_LIGHT, 'rx="2"') + screws


def _box_walls(color: str) -> str:
    return _rect(BOX_LEFT, BOX_TOP, BOX_WIDTH, BOX_HEIGHT, "none", f'stroke="{color}" stroke-width="{BOX_LINE}"')


def _box_handle(middle_y: float = BOX_MIDDLE_Y) -> str:
    return (_rect(BOX_MIDDLE_X - 2, middle_y - 2, 4, 20, PART)
            + f'<circle cx="{BOX_MIDDLE_X:g}" cy="{middle_y:g}" r="4" fill="{LIGHT}"/>')


def box_overview(width_mm: float, height_mm: float) -> str:
    """The box from the room: the walls by number, the LED in the middle, the inside's two dimensions."""
    scale = OVERVIEW_SIDE / max(width_mm, height_mm)
    half_x, half_y = width_mm * scale / 2, height_mm * scale / 2
    left, top, right, bottom = BOX_MIDDLE_X - half_x, OVERVIEW_MIDDLE_Y - half_y, BOX_MIDDLE_X + half_x, OVERVIEW_MIDDLE_Y + half_y
    numbers = [(BOX_MIDDLE_X, bottom - 6, "1"), (right - 9, OVERVIEW_MIDDLE_Y + 3, "2"), (BOX_MIDDLE_X, top + 13, "3"), (left + 9, OVERVIEW_MIDDLE_Y + 3, "4")]
    return _svg(_rect(left, top, 2 * half_x, 2 * half_y, "#fff", f'stroke="{PART}" stroke-width="{BOX_LINE}"') + _box_handle(OVERVIEW_MIDDLE_Y)
                + "".join(_text(round(x, 1), round(y, 1), number) for x, y, number in numbers)
                + _text(BOX_MIDDLE_X, round(top - 8, 1), f"{width_mm:g} mm inside") + _text(round(right + 8, 1), OVERVIEW_MIDDLE_Y + 3, f"{height_mm:g} mm", PART, "start"),
                "The box seen from the room: wall 1 at the bottom, 2 on the right, 3 at the top, 4 on the left")


def _box_print() -> str:
    walls = "".join(_rect(12, 14 + 28 * row, 84, 22, PART) + _text(54, 28 + 28 * row, f"wall {row + 1}", "#fff") for row in range(4))
    return _svg(walls + _rect(112, 14, 96, 72, PART) + _text(160, 53, "back panel", "#fff")
                + f'<path d="M112 100 h70 v24 h-8 v-14 h-62 Z" fill="{PART}"/>' + _text(200, 118, "handle"), "Four walls, the back panel and the LED handle, flat")


def _cover(x: float, y: float, width: float) -> str:
    return f'<rect class="cover" x="{x}" y="{y - 9}" width="{width}" height="18" rx="5" fill="{PART_LIGHT}" stroke="{PART}"/>'


def _box_wire() -> str:
    """The whole circuit with the plug out. The covered joints of the red side and of the black side lie at different places."""
    red = f'<path d="M34 {RED_Y} H190 V60" fill="none" stroke="{ACTION}" stroke-width="2.5"/>'
    black = f'<path d="M34 {BLACK_Y} H190 V80" fill="none" stroke="{PART}" stroke-width="2.5"/>'
    resistor = _rect(65, RED_Y - 6, 42, 12, WALL, 'rx="4"') + _text(86, RED_Y + 3, f"{RESISTOR_OHM} ohm")
    return _svg(red + black + _rect(6, 34, 30, 70, PART_LIGHT, 'rx="4"') + _text(21, 67, "USB", "#fff") + _text(21, 78, "cable", "#fff")
                + _cover(48, RED_Y, 76) + resistor + _cover(140, BLACK_Y, 32) + _rect(178, 60, 24, 20, LIGHT, 'rx="2"') + _text(190, 73, "LED")
                + _text(42, 32, "red", ACTION, "start") + _text(42, 107, "black", PART, "start") + _text(199, 56, "+", ACTION) + _text(199, 92, "-")
                + _text(110, 14, "UNPLUGGED", ACTION) + _text(110, 128, "joints apart, every one covered"),
                "With the cable unplugged: the red USB wire goes to the resistor and the resistor to the plus lead of the LED; the minus lead of the LED goes to the black USB wire. "
                "Every joint is covered, and those of the red side and of the black side lie at different places")


def _box_power() -> str:
    """The order that keeps fingers off live wires."""
    rows = ("1  no bare metal, nothing loose?", "2  plug in, look, touch nothing", "3  lit or dark: unplug now", "4  lit, no smell, not warm? glue")
    return _svg("".join(_rect(20, 7 + 33 * row, 180, 26, ACTION if row == 2 else PART_LIGHT, 'rx="4"') + _text(110, 23 + 33 * row, words, "#fff") for row, words in enumerate(rows)),
                "Look at every joint, then plug in and look at the LED; unplug whether it lights or stays dark; glue the handle only after a test in which the LED lit and nothing smelled or got warm")


def _box_photo() -> str:
    slot = _rect(107, 76, 6, 16, WALL, f'stroke="{ACTION}" stroke-width="2"')
    return _svg(_rect(34, 6, 152, 128, PART_LIGHT, 'rx="2"') + _rect(46, 18, 128, 104, "#fff") + _text(110, 50, "photo print") + slot + _arrow(146, 84, 118, 84)
                + _text(160, 100, "slot", ACTION), "The photo print lies in the pocket of the back panel, with a slot below its middle for the handle and the leads")


def _box_seat() -> str:
    """Cut through from the side: the room wall is on the left. The leads pass the stem and run along its lower side."""
    leads = f'<path d="M136 60 L136 88 L4 88" fill="none" stroke="{LINE}" stroke-width="2"/>'
    return _svg(_rect(18, 12, 12, 116, PART_LIGHT) + _rect(26, 74, 118, 10, PART) + _rect(138, 52, 6, 32, PART) + leads + _rect(134, 56, 4, 6, LIGHT)
                + _text(90, 100, "leads along the stem") + _text(94, 111, "and straight out of the back") + _text(160, 60, "LED") + f'<line x1="30" y1="36" x2="134" y2="36" stroke="{ACTION}" stroke-width="2"/>'
                + f'<line x1="30" y1="30" x2="30" y2="42" stroke="{ACTION}" stroke-width="2"/><line x1="134" y1="30" x2="134" y2="42" stroke="{ACTION}" stroke-width="2"/>'
                + _text(82, 28, "LED height", ACTION), "The handle stands in the socket of the back panel; the leads follow it and come straight out of the back through the hole; the LED height is measured from the panel")


def _box_shield() -> str:
    return _svg(_rect(18, 74, 118, 10, PART) + _rect(130, 52, 6, 32, PART) + _rect(126, 56, 4, 6, LIGHT) + _rect(148, 40, 6, 38, PART)
                + _arrow(180, 59, 158, 59) + _text(151, 32, "shade"), "The shade goes on the room side of the hook, behind the LED")


def _box_stand() -> str:
    first = f'<line x1="{BOX_LEFT}" y1="{BOX_TOP + BOX_HEIGHT}" x2="{BOX_LEFT + BOX_WIDTH}" y2="{BOX_TOP + BOX_HEIGHT}" stroke="{ACTION}" stroke-width="{BOX_LINE + 1}"/>'
    turn = _arrow(BOX_LEFT + BOX_WIDTH - 16, BOX_TOP + BOX_HEIGHT - 12, BOX_LEFT + BOX_WIDTH - 16, BOX_TOP + 18)
    return _svg(_box_back() + _box_walls("#fff") + first + _box_handle() + turn + _text(BOX_MIDDLE_X - 14, BOX_TOP + BOX_HEIGHT + 15, "1: one dot", "#fff"),
                "The walls stand in the groove: the bottom one first, then counterclockwise")


def _box_test() -> str:
    rays = f'<path d="M134 59 L14 6 L14 112 Z" fill="{LIGHT}" opacity="0.5"/>'
    return _svg(_rect(0, 0, 14, VIEW_HEIGHT, WALL) + rays + _rect(18, 30, 8, 58, PART_LIGHT) + _rect(26, 34, 96, 4, PART) + _rect(26, 80, 96, 4, PART)
                + f'<circle cx="134" cy="59" r="4" fill="{LIGHT}"/>' + _text(170, 62, "LED") + _text(124, 128, "look, unplug, then glue"),
                "The light falls past the walls onto the room wall")


def _box_hang() -> str:
    return _svg(_rect(0, 0, VIEW_WIDTH, VIEW_HEIGHT, WALL) + _box_back() + _box_walls(PART) + _box_handle()
                + f'<path d="M110 118 V140" fill="none" stroke="{LINE}" stroke-width="3"/>' + _rect(98, 121, 24, 5, "#fff") + _rect(98, 131, 24, 5, "#fff")
                + _arrow(204, 34, 144, 20) + _text(198, 48, "screws", ACTION) + _text(172, 131, "tape the cable", ACTION),
                "The back panel on the wall, held by two screws at its upper edge, the unplugged cable taped to the wall below it")


# --- The box with a photo front, cut through from the side: the room wall is on the left ---


def _front_box() -> str:
    """The back panel, the upper and lower wall, and the LED on its handle."""
    return (_rect(18, 22, 8, 96, PART_LIGHT) + _rect(26, 30, 88, 5, PART) + _rect(26, 105, 88, 5, PART)
            + _rect(26, 74, 70, 6, PART) + _rect(92, 62, 5, 18, PART) + _rect(88, 66, 4, 6, LIGHT))


def _front_collar(x: float) -> str:
    return _rect(x, 24, 14, 11, PART) + _rect(x, 105, 14, 11, PART)


def _front_print(color: bool) -> str:
    photo, pace = ("four colors", "only the photo changes filament") if color else ("white", "one filament at a time")
    plates = ((8, PART, "#fff", "dark", ("walls, handle,", "collar, bezel")), (79, "#fff", PART, "white", ("back panel",)), (150, "#fff", PART, photo, ("photo",)))
    return _svg("".join(_rect(x, 26, 62, 62, fill, f'stroke="{PART}"') + _text(x + 31, 18, name)
                        + "".join(_text(x + 31, 54 + 12 * row, words, ink) for row, words in enumerate(lines)) for x, fill, ink, name, lines in plates)
                + _text(110, 112, pace), f"Dark walls, handle, collar and bezel; the white back panel on its own plate; the photo in {photo} on its own plate")


def _front_back() -> str:
    return _svg(_rect(34, 6, 152, 128, "#fff", f'rx="2" stroke="{PART}"') + _rect(46, 18, 128, 104, "#fff", f'stroke="{LINE}" stroke-dasharray="4 3"')
                + _text(110, 62, "matte white") + _text(110, 78, "pocket stays empty", ACTION), "The matte white back panel with nothing in its pocket")


def _front_glue_collar() -> str:
    return _svg(_front_box() + _front_collar(132) + _arrow(180, 70, 152, 70) + _text(139, 18, "collar") + _text(122, 132, "glue on the rims, outside the opening", ACTION),
                "The collar goes on the rims of the four walls; the glue stays outside the opening")


def _front_lay_photo() -> str:
    """The bezel lies on its face, so its window is at the bottom and the panel goes in from above."""
    bezel = _rect(30, 104, 40, 6, PART) + _rect(150, 104, 40, 6, PART) + _rect(30, 88, 6, 16, PART) + _rect(184, 88, 6, 16, PART)
    return _svg(bezel + _rect(42, 58, 136, 10, "#fff", f'stroke="{PART}"') + _arrow(110, 72, 110, 98) + _text(110, 50, "photo, smooth side down")
                + _text(110, 126, "bezel, face down") + _text(110, 20, "photo's top toward wall 3", ACTION), "The photo goes into the bezel, which lies on its face: smooth side down, its top toward wall 3")


def _front_tape() -> str:
    tape = _rect(116, 17, 24, 5, ACTION) + _rect(116, 118, 24, 5, ACTION)
    return _svg(_front_box() + _front_collar(114) + _rect(128, 24, 14, 92, PART) + _rect(129, 36, 6, 68, "#fff") + tape + _text(128, 12, "removable opaque tape", ACTION)
                + _text(180, 72, "cover"), "The cover sits on the collar; removable opaque tape runs across the outside of the seam between them")


def box_step_drawings(baffle: bool, front: bool = False, color: bool = False) -> list:
    """Print, lay in the photo, seat the handle, wire, test the light, shade it if there is a shade, stand the walls, hang, light it and look.

    With a photo front: the pocket stays empty, there is no shade, and the collar, the photo and its cover come last.
    `color`: that photo prints in four filaments.
    """
    if front:
        draws = [lambda: _front_print(color), _front_back, _box_seat, _box_wire, _box_power, _box_stand, _box_hang, _box_test, _front_glue_collar, _front_lay_photo, _front_tape]
    else:
        draws = [_box_print, _box_photo, _box_seat, _box_wire, _box_power, *([_box_shield] if baffle else []), _box_stand, _box_hang, _box_test]
    return [draw() for draw in draws]
