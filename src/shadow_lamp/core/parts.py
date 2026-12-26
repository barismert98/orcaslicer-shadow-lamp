"""The base on the wall and the cap that holds the LED kit, modeled in place (wall at z = 0).

The cap sits wholly at or above the light plane, so nothing in it, the kit's cable included, can
cast a shadow: every ray to the wall leaves the light downward.
"""
from __future__ import annotations

import math

from manifold3d import CrossSection, JoinType, Manifold

from .optics import LED_HEIGHT, OCTAGON, PANEL_THICKNESS, Lamp, facet_angle
from .walls import BASE_THICKNESS, GROOVE_DEPTH

GROOVE_CLEARANCE = 0.15
RIM = 2.0  # past the groove's outer wall
EDGE_CHAMFER = 1.0  # the room-side edge is beveled, so the base and the cap look slimmer
SEGMENTS = 96
KEYHOLE_HEAD, KEYHOLE_SLOT, KEYHOLE_LENGTH = 8.0, 4.0, 7.0
KEYHOLE_SPACING = 24.0
MARK_SIZE = 2.0  # a notch in the rim at the bottom, where panel 1 stands; small enough to leave the groove whole

# The cap for Bambu's LED Lamp Kit 001, a lit disc 59 mm across (as its sellers list it; not yet measured here).
KIT_DIAMETER = 59.0
KIT_WINDOWS_MM = (5, 8)  # the window's width: 5 is sharper, 8 about 2.5 times brighter (12 blurred too much)
DEFAULT_KIT_WINDOW_MM = 8
PRINT_LAYER = 0.2  # the cap prints as it sits, wall side down, at this layer height
KIT_SEAT_HEIGHT = 8 * PRINT_LAYER  # the floor between the light plane and the kit's lit face: black enough not to glow
WINDOW_FLARE = 12.0  # mm the window widens per mm up; a ray to the lit circle's edge must not be steeper (see build)
KIT_POCKET_DEPTH = 8.0  # the thinner listed kit sits flush; the 18 mm one stands proud on the room side
KIT_POCKET_RADIUS = KIT_DIAMETER / 2 + 0.7  # loose, so the cable's strain relief and a slightly bigger kit still fit
KIT_RIB_RADIUS = KIT_DIAMETER / 2 + 0.3  # three ribs center the kit; 0.3 mm because printed holes come out small (0.05 squeezed it)
KIT_RIB_ANGLES = (90.0, 210.0, 330.0)  # the lower two carry the kit, clear of the cable below them
KIT_RIB_WIDTH = 3.0
KIT_RIB_LEAD_IN = 1.5  # mm at the ribs' top that slope back into the wall, so the kit finds its way in
CABLE_SLOT_WIDTH = 7.0  # the cable drops in from the room side, switch and plug and all
KIT_GROOVE_CORNER = 0.5  # rounds the groove's outer corners, so its ceiling bridges no wider there than along a side
CABLE_SLOT_FLOOR = 2.0  # mm above the seat: keeps a solid roof over the groove


def polygon(lamp: Lamp, apothem: float) -> CrossSection:
    """The lamp's plan at `apothem`, panel 1's side facing down the wall."""
    corner = apothem / math.cos(math.pi / lamp.sides)
    half_step = math.pi / lamp.sides
    points = [(corner * math.cos(facet_angle(i, lamp) + half_step), corner * math.sin(facet_angle(i, lamp) + half_step)) for i in range(lamp.sides)]
    return CrossSection([points])


def outer_radius(lamp: Lamp = OCTAGON) -> float:
    """The base's and the cap's radius: just past the groove at the lamp's corners."""
    return (lamp.apothem + PANEL_THICKNESS + GROOVE_CLEARANCE) / math.cos(math.pi / lamp.sides) + RIM


def groove(lamp: Lamp = OCTAGON) -> CrossSection:
    """The slot, the lamp's own shape, that both the base and the cap hold the panels in."""
    return polygon(lamp, lamp.apothem + PANEL_THICKNESS + GROOVE_CLEARANCE) - polygon(lamp, lamp.apothem - GROOVE_CLEARANCE)


def _rounded_groove(lamp: Lamp) -> CrossSection:
    """The groove with its outer corners rounded: a corner's gap is 1/cos(180/sides deg) wider than a side's."""
    slot = groove(lamp)
    outer = slot.hull().offset(-KIT_GROOVE_CORNER, JoinType.Round).offset(KIT_GROOVE_CORNER, JoinType.Round)
    return slot ^ outer


def _plate(thickness: float, lamp: Lamp) -> Manifold:
    """A disc from z = 0 to `thickness`, its top edge beveled."""
    radius = outer_radius(lamp)
    disc = CrossSection.circle(radius, SEGMENTS)
    taper = (radius - EDGE_CHAMFER) / radius
    body = Manifold.extrude(disc, thickness - EDGE_CHAMFER)
    edge = Manifold.extrude(disc, EDGE_CHAMFER, scale_top=(taper, taper)).translate((0, 0, thickness - EDGE_CHAMFER))
    return body + edge


def _keyholes() -> Manifold:
    holes = Manifold()
    for x in (KEYHOLE_SPACING / 2, -KEYHOLE_SPACING / 2):
        head = Manifold.cylinder(BASE_THICKNESS * 3, KEYHOLE_HEAD / 2, KEYHOLE_HEAD / 2, 48, center=True)
        slot = Manifold.cube((KEYHOLE_SLOT, KEYHOLE_LENGTH, BASE_THICKNESS * 3), center=True).translate((0, KEYHOLE_LENGTH / 2, 0))
        holes += (head + slot).translate((x, -KEYHOLE_LENGTH / 2, 0))
    return holes


def _bottom_mark(lamp: Lamp) -> Manifold:
    angle = facet_angle(0, lamp)
    x, y = outer_radius(lamp) * math.cos(angle), outer_radius(lamp) * math.sin(angle)
    return Manifold.cube((MARK_SIZE, MARK_SIZE, BASE_THICKNESS * 3), center=True).rotate((0, 0, 45)).translate((x, y, 0))


def base_solid(lamp: Lamp = OCTAGON) -> Manifold:
    """Flat on the wall; it prints as it hangs. Its notch marks the bottom, where panel 1 stands."""
    plate = _plate(BASE_THICKNESS, lamp)
    slot = Manifold.extrude(groove(lamp), GROOVE_DEPTH + 1).translate((0, 0, BASE_THICKNESS - GROOVE_DEPTH))
    return plate - slot - _keyholes() - _bottom_mark(lamp)


def _box(size: tuple, center: tuple) -> Manifold:
    return Manifold.cube(size, center=True).translate(center)


def _kit_window(window_mm: float) -> Manifold:
    """The hole the kit shines through. Its first layer is the knife edge at the light plane; each layer
    above steps out, so no printed layer stands in a ray to the lit circle's edge."""
    seat = LED_HEIGHT + KIT_SEAT_HEIGHT
    window = Manifold()
    for layer in range(round(KIT_SEAT_HEIGHT / PRINT_LAYER)):
        radius = window_mm / 2 + WINDOW_FLARE * PRINT_LAYER * layer
        low = LED_HEIGHT + layer * PRINT_LAYER - (1 if layer == 0 else 0)
        window += Manifold.cylinder(seat + 1 - low, radius, radius, SEGMENTS).translate((0, 0, low))
    return window


def _kit_rib(seat: float, top: float) -> Manifold:
    """One rib on the pocket's wall, pointing along +x; its top slopes back into the wall."""
    embed = KIT_POCKET_RADIUS + 0.6
    straight = Manifold.cube((embed - KIT_RIB_RADIUS, KIT_RIB_WIDTH, top - KIT_RIB_LEAD_IN - seat)).translate(
        (KIT_RIB_RADIUS, -KIT_RIB_WIDTH / 2, seat))
    sliver = Manifold.cube((embed - KIT_POCKET_RADIUS, KIT_RIB_WIDTH, 0.01)).translate(
        (KIT_POCKET_RADIUS, -KIT_RIB_WIDTH / 2, top - 0.01))
    return Manifold.batch_hull([straight, sliver])


def kit_cap_solid(window_mm: float = DEFAULT_KIT_WINDOW_MM, lamp: Lamp = OCTAGON) -> Manifold:
    """In place: its underside is the light plane. It prints as it sits (wall side down); the kit drops
    in from the room side, lit face toward the wall, and its cable leaves through a slot at the bottom."""
    seat = LED_HEIGHT + KIT_SEAT_HEIGHT
    top = seat + KIT_POCKET_DEPTH
    body = _plate(top - LED_HEIGHT, lamp).translate((0, 0, LED_HEIGHT))
    slot = Manifold.extrude(_rounded_groove(lamp), GROOVE_DEPTH + 1).translate((0, 0, LED_HEIGHT - 1))
    pocket = Manifold.cylinder(top + 1 - seat, KIT_POCKET_RADIUS, KIT_POCKET_RADIUS, SEGMENTS).translate((0, 0, seat))
    cable_length = outer_radius(lamp) + 2
    cable_floor = seat + CABLE_SLOT_FLOOR
    cable = _box((CABLE_SLOT_WIDTH, cable_length, top + 1 - cable_floor), (0, -cable_length / 2, (top + 1 + cable_floor) / 2))
    ribs = Manifold()
    for angle in KIT_RIB_ANGLES:
        ribs += _kit_rib(seat, top).rotate((0, 0, angle))
    return body - slot - _kit_window(window_mm) - pocket - cable + ribs
