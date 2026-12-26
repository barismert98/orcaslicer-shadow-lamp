"""Central projection from a light through a cage of upright panels onto the wall.

The wall is z = 0, z points into the room and the light sits on the axis at height h, facing the
wall. A lamp has `sides` flat panels standing on the wall around it; their inner faces sit at its
apothem a from the axis. A panel point (u across the panel, height z) casts its shadow at
(a·n + u·t) · h / (h − z). The octagon is the default lamp; every function takes another.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

LED_HEIGHT = 30.0  # mm from the wall: the low choice, and the plane the caps are modeled at
LIGHT_HEIGHTS = (30.0, 60.0)  # a higher light lights the circle far more evenly; the walls grow with it
DEFAULT_LIGHT_HEIGHT = 60.0  # better fit and about 15 times more light at the circle's edge (DECISIONS 2026-12-22)
APOTHEM = 40.0  # axis to a panel's inner face
FACETS = 8
FRAME_RADIUS = 250.0  # the default lit circle on the wall (50 cm across); the walls are solid beyond it
# 2 mm: eight times as stiff as the 1 mm the owner printed; the openings lean along the light's rays
# (panels.panel_solid), so the thickness shades nothing (DECISIONS 2026-12-22, milestone 2).
PANEL_THICKNESS = 2.0
FIRST_FACET_DEGREES = -90.0  # panel 1 faces down the wall


@dataclass(frozen=True)
class Lamp:
    """A lamp's plan: `sides` panels around the light, their inner faces `apothem` from it."""
    name: str
    sides: int
    apothem: float

    @property
    def half_width(self) -> float:
        return self.apothem * math.tan(math.pi / self.sides)

    @property
    def corner_reach(self) -> float:
        return math.hypot(self.apothem, self.half_width)


OCTAGON = Lamp("octagon", FACETS, APOTHEM)
# Every shape's strip must fit a 256 mm bed corner to corner with the 60 mm light and a 5 mm margin,
# and the kit's 59 mm disc must sit inside the groove: so the square is drawn in to 33 mm and the
# hexagon to 39 mm (a 3-sided lamp cannot do both on one strip, see TASKS). "Round" is 24 narrow
# panels: round to the eye, still a flat strip with no cold bending.
LAMPS = {lamp.name: lamp for lamp in (Lamp("square", 4, 33.0), Lamp("hexagon", 6, 39.0), OCTAGON, Lamp("round", 24, APOTHEM))}
DEFAULT_LAMP = OCTAGON.name


def facet_angle(index: int, lamp: Lamp = OCTAGON) -> float:
    """Direction (radians, counterclockwise from +x) of panel `index`'s outward normal."""
    return math.radians(FIRST_FACET_DEGREES + index * 360.0 / lamp.sides)


def half_width(lamp: Lamp = OCTAGON) -> float:
    """Half the width of a panel's inner face."""
    return lamp.half_width


def wall_point(index: int, u, z, height: float = LED_HEIGHT, lamp: Lamp = OCTAGON):
    """Wall x, y of the shadow of panel point(s) (u, z) under a light at `height`; arrays broadcast."""
    angle = facet_angle(index, lamp)
    scale = height / (height - np.asarray(z, dtype=float))
    normal_part, tangent_part = lamp.apothem * scale, np.asarray(u, dtype=float) * scale
    x = normal_part * math.cos(angle) - tangent_part * math.sin(angle)
    y = normal_part * math.sin(angle) + tangent_part * math.cos(angle)
    return x, y


def panel_point(index: int, x: float, y: float, height: float = LED_HEIGHT, lamp: Lamp = OCTAGON):
    """The panel point (u, z) whose shadow lands on wall point (x, y), or None if this panel does not cover it."""
    angle = facet_angle(index, lamp)
    along_normal = x * math.cos(angle) + y * math.sin(angle)
    if along_normal <= lamp.apothem:
        return None
    along_tangent = -x * math.sin(angle) + y * math.cos(angle)
    u = along_tangent * lamp.apothem / along_normal
    if abs(u) > lamp.half_width:
        return None
    return u, height * (1 - lamp.apothem / along_normal)


def frame_height(u, frame_radius=FRAME_RADIUS, height: float = LED_HEIGHT, lamp: Lamp = OCTAGON) -> np.ndarray:
    """Panel height above which the shadow leaves the lit area; `frame_radius` may vary with u."""
    reach = np.hypot(lamp.apothem, np.asarray(u, dtype=float))
    return height * (1 - reach / frame_radius)


def column_direction(index: int, u, lamp: Lamp = OCTAGON) -> np.ndarray:
    """Direction (radians) on the wall of the shadows of panel column u."""
    return facet_angle(index, lamp) + np.arctan2(np.asarray(u, dtype=float), lamp.apothem)


def radial_stretch(wall_radius: float, height: float = LED_HEIGHT) -> float:
    """Wall mm per panel mm, up the panel."""
    return wall_radius**2 / (APOTHEM * height)


def penumbra(wall_radius, emitter_size: float, apothem: float = APOTHEM):
    """Edge blur on the wall from the light's size (the kit's window) for panels `apothem` from it."""
    return emitter_size * np.maximum(0.0, np.asarray(wall_radius, dtype=float) / apothem - 1)


def edge_brightness(wall_radius: float, height: float = LED_HEIGHT) -> float:
    """Wall light relative to the axis for a bare (Lambertian) emitter facing the wall: cos^4."""
    cosine = height / math.hypot(height, wall_radius)
    return cosine**4
