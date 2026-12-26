"""How wide the shadow may be, from the lamp's own geometry.

Smallest: the lamp hides at most a quarter of the lit circle's area, so the circle is at least
MIN_REACH times the lamp's width. Largest, the lower of two limits that grow with the light's height:
the lit circle's edge must stay below the marks in the panels' top band (else IN and UP show on the
wall), and a ray to the edge must not be steeper than the kit window's stepped layers (else they
shade it).
"""
from __future__ import annotations

import math

from .lettering import LARGE, TOP_BELOW_LIGHT
from .optics import OCTAGON, Lamp
from .parts import WINDOW_FLARE, outer_radius

MIN_REACH = 2.0  # the lamp then covers (1/2)^2 = a quarter of the circle


def lamp_width_mm(lamp: Lamp = OCTAGON) -> float:
    return 2 * outer_radius(lamp)


def reach(circle_cm: float, lamp: Lamp = OCTAGON) -> float:
    """Shadow width over lamp width."""
    return circle_cm * 10 / lamp_width_mm(lamp)


def largest_radius(light_height: float, lamp: Lamp = OCTAGON) -> float:
    """How far from the lamp the lit area may reach on the wall, in mm (see the module's note)."""
    marks_drop = TOP_BELOW_LIGHT + LARGE.height / 2  # the marks' bottom edge, below the light plane
    marks_radius = lamp.apothem * light_height / marks_drop  # IN sits mid-panel, where the reach is shortest
    return min(marks_radius, WINDOW_FLARE * light_height)


def size_limits_cm(light_height: float, lamp: Lamp = OCTAGON) -> tuple:
    """(smallest, largest) lit circle diameter in whole centimeters for this light height and lamp."""
    smallest = math.ceil(MIN_REACH * lamp_width_mm(lamp) / 10)
    return smallest, math.floor(2 * largest_radius(light_height, lamp) / 10)
