"""What is open in OrcaSlicer, and whether a yes the reader gave still covers it.

Everything here asks the host, so it runs on the UI thread only. The host has no version number for a project, so a
state is put together from what it does tell: the objects, the settings, the unsaved mark and the edits it reports.
"""
from __future__ import annotations

import hashlib
import json

import orca

SILENT = (RuntimeError, AttributeError, TypeError)  # what a host call raises when OrcaSlicer cannot answer
NEAREST_MM = 3  # digits kept of a position; less is rounding, not a move
EDITS = frozenset({
    orca.LifecycleEvent.NewProject, orca.LifecycleEvent.ProjectOpened, orca.LifecycleEvent.ProjectClosed,
    orca.LifecycleEvent.ObjectAdded, orca.LifecycleEvent.ObjectDeleted, orca.LifecycleEvent.ObjectTransformed,
    orca.LifecycleEvent.ObjectChanged, orca.LifecycleEvent.ObjectRenamed,
})


def _told(ask):
    """The host's answer, or None when it does not say."""
    try:
        return ask()
    except SILENT:
        return None


def plate_objects():
    """The names of the objects in the project by id, or None when OrcaSlicer does not say."""
    return _told(lambda: {model_object.id(): model_object.name for model_object in orca.host.model().objects()})


def plate_footprints():
    """(left, front, right, back) of every object in the project by id; empty when OrcaSlicer does not say."""
    def read():
        bounds = {model_object.id(): model_object.bounding_box() for model_object in orca.host.model().objects()}
        return {number: (*box.min[:2], *box.max[:2]) for number, box in bounds.items()}
    return _told(read) or {}


def project_is_unsaved():
    """None when OrcaSlicer does not say."""
    return _told(lambda: bool(orca.host.plater().is_project_dirty()))


def _settings(owner):
    return _told(lambda: {key: owner.config_value(key) for key in owner.config_keys()})


def _object_details():
    def bounds(model_object):
        box = model_object.bounding_box()
        return [round(float(value), NEAREST_MM) for value in (*box.min, *box.max)]
    return _told(lambda: [[_told(lambda: bounds(one)), _told(lambda: one.facets_count()), _settings(one)]
                          for one in orca.host.model().objects()])


def _presets():
    """The settings in use, edits that were never saved included."""
    def read():
        bundle = orca.host.preset_bundle()
        chosen = [_told(lambda: bundle.current_process_preset()), _told(lambda: bundle.current_printer_preset()),
                  *(_told(lambda: list(bundle.current_filament_presets())) or [])]
        return [[preset.name, _settings(preset)] for preset in chosen if preset is not None]
    return _told(read)


class OpenProject:
    """Describes the open project to the page, and tells an agreed state from a changed one."""

    def __init__(self):
        self.edits = 0
        self.plates_added = 0

    def note(self, event):
        """Called for every event of OrcaSlicer's, on any thread: count and return."""
        if event in EDITS:
            self.edits += 1
        elif event == orca.LifecycleEvent.PlateCreated:
            self.plates_added += 1

    def at_risk(self, objects, own_objects):
        """What an add could take away, for the page to say first; None only for an empty plate in a project known to be saved.

        `objects` as from plate_objects: what OrcaSlicer does not name counts as the user's. "project" stands for this
        very state; the page sends it back when the reader agrees.
        """
        unsaved = project_is_unsaved()
        if objects == {} and unsaved is False:
            return None
        return {"objects": None if objects is None else len(objects), "own": bool(objects) and objects.keys() <= own_objects, "unsaved": unsaved,
                "project": json.dumps({"contents": self._contents(objects), "unsaved": unsaved, "plates_added": self.plates_added})}

    def _contents(self, objects):
        named = None if objects is None else sorted((str(number), name) for number, name in objects.items())
        everything = json.dumps([self.edits, named, _object_details(), _presets()], default=str)
        return hashlib.sha256(everything.encode("utf-8")).hexdigest()


def still_agreed(agreed, now) -> bool:
    """Whether a yes to the state `agreed` covers `now` (both the "project" of at_risk).

    Two changes need no second question, because the panel itself asks for them: saving the project, and adding an
    empty plate, which makes OrcaSlicer call a saved project unsaved although nothing else in it changed.
    """
    if not agreed:
        return False
    before, after = json.loads(agreed), json.loads(now)
    if before["contents"] != after["contents"]:
        return False
    return after["unsaved"] in (False, before["unsaved"]) or after["plates_added"] > before["plates_added"]
