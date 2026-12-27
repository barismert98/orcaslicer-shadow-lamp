"""Auto setup: try the settings that change the picture's fit, keep each one that helps, say why.

It moves the lamp, the light's distance and the shape, slides the lamp off a part of the picture it
hides (the score leaves that part out, so it cannot see the loss), then applies the checks' fixes for thin lines
and faint pieces. It leaves the shadow width and the kit window to the user: a smaller shadow and a
smaller window always score better, but they trade away size and brightness, which the score does
not see. Every step compares fit scores from our own simulation, not from a wall.
"""
from __future__ import annotations

import dataclasses

from .build import Request, build
from .optics import LAMPS, LIGHT_HEIGHTS
from .size import size_limits_cm

MIN_GAIN = 0.01  # a smaller rise shows as the same percentage, so it is no reason to change what the user chose
SHAPE_NAMES = {"square": "Square", "hexagon": "Hexagon", "octagon": "Octagon", "round": "Round"}
BOX_HAS_NO_AUTO = "The LED stays centered. Adjust the box dimensions or shadow size."


def _percent(score: float) -> str:
    return f"{round(score * 100)}%"


def _try(request: Request, best: tuple, candidate: Request) -> tuple:
    """(request, preview) of whichever scores higher; a rise too small to show keeps the current one."""
    preview = build(candidate, with_parts=False).preview
    return (candidate, preview) if preview["fit"]["score"] >= best[1]["fit"]["score"] + MIN_GAIN else best


def _covered(preview: dict) -> dict | None:
    """The check that says the lamp hides a part of the picture and knows a clearer spot."""
    return next((check for check in preview["picture_checks"] if check["id"] == "covered" and "clear" in check), None)


def _place(best: tuple, changes: list) -> tuple:
    request, preview = best
    if request.offset is None:
        return best
    moved = _try(request, best, dataclasses.replace(request, offset=None))
    if _covered(moved[1]):
        return best
    if moved[0] is not request:
        changes.append({"what": "Lamp position", "from": "where you put it", "to": "the darkest spot near the middle",
                        "why": f"the fit rises from {_percent(preview['fit']['score'])} to {_percent(moved[1]['fit']['score'])}"})
    return moved


def _light(best: tuple, changes: list) -> tuple:
    request, preview = best
    for height in LIGHT_HEIGHTS:
        if height == request.light_height or not _size_allowed(request, request.shape, height):
            continue
        tried = _try(request, best, dataclasses.replace(request, light_height=height))
        if tried[0] is not request:
            changes.append({"what": "Light distance", "from": f"{request.light_height:g} mm", "to": f"{height:g} mm",
                            "why": f"the fit rises from {_percent(preview['fit']['score'])} to {_percent(tried[1]['fit']['score'])}"})
            return tried
    return best


def _size_allowed(request: Request, shape: str, light_height: float) -> bool:
    low, high = size_limits_cm(light_height, LAMPS[shape])
    return low <= request.circle_cm <= high


def _shape(best: tuple, changes: list, bed_fits) -> tuple:
    start_request, start_preview = best
    candidates = [name for name in LAMPS if bed_fits(name) and _size_allowed(start_request, name, start_request.light_height)]
    if not candidates:
        return best
    forced = start_request.shape not in candidates  # the chosen shape does not fit the bed
    if forced:
        first = dataclasses.replace(start_request, shape=candidates[0])
        best = (first, build(first, with_parts=False).preview)
    for name in candidates:
        if name != best[0].shape:
            best = _try(best[0], best, dataclasses.replace(best[0], shape=name))
    if best[0].shape != start_request.shape:
        why = (f"your shape does not fit the printer's bed; this one fits and scores {_percent(best[1]['fit']['score'])}" if forced
               else f"the best fit of the shapes that fit your bed: {_percent(start_preview['fit']['score'])} to {_percent(best[1]['fit']['score'])}")
        changes.append({"what": "Shape", "from": SHAPE_NAMES[start_request.shape], "to": SHAPE_NAMES[best[0].shape], "why": why})
    return best


def _uncover(best: tuple, changes: list) -> tuple:
    request, preview = best
    check = _covered(preview)
    if not check:
        return best
    moved = dataclasses.replace(request, offset=tuple(check["clear"]))
    why = "the lamp's body hid that part from the wall"
    if "cropped" in check:
        why += f"; no spot keeps the whole picture lit, and about {_percent(check['cropped'])} of its dark parts stay outside the light"
    changes.append({"what": "Lamp position", "from": "over a part of the picture", "to": "beside it", "why": why})
    return moved, build(moved, with_parts=False).preview


def _fixes(best: tuple, changes: list) -> tuple:
    request, preview = best
    for check in preview["checks"]:
        if check["status"] != "warn" or not check["fix"] or check["id"] == "parts":
            continue
        request = dataclasses.replace(request, **check["fix"]["set"])  # the fixes use the request's field names
        changes.append({"what": check["title"], "from": f"{check['count']} found", "to": check["fix"]["label"],
                        "why": "sturdier panels", "fix": True})
    if request is best[0]:
        return best
    return request, build(request, with_parts=False).preview


def auto_setup(request: Request, bed_fits=lambda shape: True) -> tuple:
    """(better request, changes); each change is {what, from, to, why}, plus fix when a check's fix was applied. `bed_fits(shape)` says if every part fits."""
    if request.box is not None:
        raise ValueError(BOX_HAS_NO_AUTO)
    best = (request, build(request, with_parts=False).preview)
    changes: list = []
    best = _place(best, changes)
    best = _light(best, changes)
    best = _shape(best, changes, bed_fits)
    best = _uncover(best, changes)  # after the shape: a wider lamp hides more
    best = _fixes(best, changes)
    return best[0], changes
