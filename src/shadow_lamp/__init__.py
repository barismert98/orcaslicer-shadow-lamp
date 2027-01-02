"""Shadow Lamp for OrcaSlicer 2.5: one picture becomes a wall lamp that throws its shadow.

Host calls happen here, on the UI thread. Builds run on one worker thread and touch only plain
data. The picture and the front photo are stored only when the user saves a lamp (in the plugin's own
data folder, until they delete it); the 3MF for the plate holds geometry only and is removed soon after OrcaSlicer has
loaded it.
"""
import base64
import binascii
import contextlib
import glob
import json
import logging
import os
import re
import threading
import time
from dataclasses import dataclass

import orca

from . import plate
from .core.auto import auto_setup
from .core.bed import batch_placements, chosen_batch, box_bed, fitted, pieces_for, print_plan, too_big
from .core.build import Built, build, gallery, request_from
from .core.front import PANEL, body_filaments, parse_front
from .core.guide import guide_html
from .core.library import DAMAGED, delete_lamp, list_lamps, load_lamp, save_lamp
from .core.optics import LIGHT_HEIGHTS
from .core.svg import inspect_svg
from .core.threemf import DEFAULT_BED, bed_row_width, footprints_fit, lamp_3mf
from .project import OpenProject, plate_footprints, plate_objects, still_agreed
from .ui import page_html

PAGE_NAME = "Shadow Lamp"
FILE_NAME = "shadow_lamp.3mf"
FILE_PATTERN = "shadow_lamp*.3mf"  # FILE_NAME, and the numbered ones beside a file still in use
LIBRARY_FOLDER = "lamps"
CLEANUP_DELAY_SECONDS = 120  # counted from the parts reaching the plate, so OrcaSlicer has finished with the file
UNKNOWN_VERSION = "2.5.5"
FALLBACK_COLOR = "#808080"
DEFAULT_NOZZLE_MM = 0.4  # when the printer profile does not say
MISSING_SLOT = "This project has no filament {slot}. Add it in OrcaSlicer, or pick another filament."
STILL_WORKING = "Still working on the last request. Try again when it has finished."
NOTHING_BUILT = "Nothing was sent, because no parts were waiting. Press Add again."
BAD_PICTURE = "The picture data did not arrive complete. Pick the image again."
OFF_THE_BED = "The parts do not all fit on one plate of this printer. In Prepare, add a second plate and move the parts that stick out onto it."
PLATE_OVERFLOW = "This plate's parts do not fit the printer as planned, so nothing was added. Reduce the box size and try again."
CHANGED_SINCE_BUILD = "The filament or the plate changed while the parts were being built, so nothing was sent. Press Add again."
# What the reader is told when a file cannot be read or written. The system's own words can be in any language and
# name local folders, so they go to the log only.
STORAGE_ERROR = "storage"
ADD_NOT_SAVED = "Couldn’t save this plate. Check that you have enough disk space and try again."
LAMP_NOT_SAVED = "Couldn’t save this lamp. Check your storage permissions and try again."
STORAGE_FAILED = "Couldn’t reach this plugin’s files. Check your storage permissions and try again."
STORAGE_TEXTS = {"add": ADD_NOT_SAVED, "save": LAMP_NOT_SAVED}

log = logging.getLogger(__name__)


def preset_value(key):
    try:
        return orca.host.preset_bundle().full_config_value(key)
    except (RuntimeError, KeyError, AttributeError):
        return None


def filament_slots():
    """The project's filaments, in slot order; slot numbers start at 1."""
    try:
        names = list(orca.host.preset_bundle().current_filament_preset_names())
    except (RuntimeError, AttributeError):
        names = []
    colors = re.findall(r"#[0-9A-Fa-f]{6}", str(preset_value("filament_colour") or ""))
    count = max(len(names), len(colors), 1)
    return [
        {"slot": i + 1, "name": names[i] if i < len(names) else f"Filament {i + 1}", "color": colors[i] if i < len(colors) else FALLBACK_COLOR}
        for i in range(count)
    ]


def check_slots_exist(slots):
    existing = {filament["slot"] for filament in filament_slots()}
    for slot in slots:
        if slot not in existing:
            raise ValueError(MISSING_SLOT.format(slot=slot))


def prints_color_photo(request, batch_id):
    """Only that plate needs the four color slots; the housing prints in one filament. A plate's id lists its parts."""
    return request.front is not None and request.front.is_color and PANEL in batch_id.split("-")


def bed_corners():
    """The printable area's corners; none when the profile does not say."""
    return [(float(x), float(y)) for x, y in re.findall(r"([-\d.]+)x([-\d.]+)", str(preset_value("printable_area") or ""))]


def bed_bounds():
    """(left, bottom, right, top) of the printable area."""
    corners = bed_corners()
    if not corners:
        return DEFAULT_BED
    xs, ys = [x for x, _ in corners], [y for _, y in corners]
    return min(xs), min(ys), max(xs), max(ys)


def bed_for(request):
    """The plate to plan on. A box's parts reach into the corners, which a round plate does not have."""
    return bed_bounds() if request.box is None else box_bed(request, bed_bounds(), bed_corners())


def nozzle_mm():
    """The first extruder's nozzle from the printer profile, or the common 0.4 mm."""
    match = re.search(r"[\d.]+", str(preset_value("nozzle_diameter") or ""))
    try:
        value = float(match.group(0)) if match else DEFAULT_NOZZLE_MM
    except ValueError:
        return DEFAULT_NOZZLE_MM
    return value if value > 0 else DEFAULT_NOZZLE_MM


def running_version():
    try:
        return str(orca.host.app_info()["version"] or "").strip() or UNKNOWN_VERSION
    except (RuntimeError, KeyError, AttributeError, TypeError):
        return UNKNOWN_VERSION


def overlap(one, other):
    return min(one[2], other[2]) > max(one[0], other[0]) and min(one[3], other[3]) > max(one[1], other[1])


def remove_file(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def write_file(path, content):
    """Leaves no half-written file behind: OrcaSlicer would be handed it by the next add that finds the name taken."""
    try:
        with open(path, "wb") as handle:
            handle.write(content)
    except OSError:
        with contextlib.suppress(OSError):
            remove_file(path)
        raise


def storage_error(command, error):
    """The page's message for a file that could not be read or written; what the system said about it stays in the log."""
    log.error("Shadow Lamp: %s could not read or write a file: %s", command, error, exc_info=error)
    return {"type": "error", "cmd": command, "kind": STORAGE_ERROR, "message": STORAGE_TEXTS.get(command, STORAGE_FAILED)}


def file_asked_about(command, data):
    """An error about a drawing carries the page's number for its file, as the answer does: one for an earlier file is dropped."""
    return {"load": data.get("load")} if command == "svg" else {}


def decode_base64(text):
    try:
        return base64.b64decode(text or "", validate=True)
    except (binascii.Error, ValueError, TypeError):
        raise ValueError(BAD_PICTURE) from None


def check_saved_lamp(lamp):
    """Refuses a saved lamp whose picture or front photo the page could not draw.

    The file is valid JSON, but anybody may have edited it. The page would stop halfway through opening it, with the
    old lamp's settings mixed into the new one's, and never reach the checks that a preview makes.
    """
    try:
        picture = lamp["picture"]
        cells = int(picture["width"]) * int(picture["height"])
        grids = [picture["gray"], *([picture["alpha"]] if picture.get("alpha") else [])]
        if cells < 1 or any(len(decode_base64(grid)) != cells for grid in grids):
            raise ValueError(DAMAGED)
        parse_front(lamp.get("front"), decode_base64)
    except (KeyError, TypeError, ValueError):
        raise ValueError(DAMAGED) from None


def parse_request(data):
    try:
        return request_from(data, decode_base64)
    except (KeyError, TypeError, IndexError):
        raise ValueError(BAD_PICTURE) from None


def preview_job(request, bed):
    request = fitted(request, bed)
    built = build(request, with_parts=False)
    built.preview["print"] = print_plan(request, bed)
    return {"type": "preview", "preview": built.preview, "warnings": built.warnings}


def gallery_job(request, bed, only=None):
    """`only` names one shape: the page compares them one by one, so a change never waits for all four."""
    shapes = gallery(request, only)
    for shape in shapes:
        shape["fits_bed"] = not too_big(shape["shape"], request.light_height, bed)
        shape["pieces"] = pieces_for(shape["shape"], request.light_height, bed) or 1
    return {"type": "gallery", "shapes": shapes}


def auto_job(request, bed):
    """Shapes are judged by the taller strip, so a later change of the light's distance cannot push one off the bed."""
    tallest = max(LIGHT_HEIGHTS)
    better, changes = auto_setup(request, bed_fits=lambda shape: not too_big(shape, tallest, bed))
    settings = {
        "shape": better.shape, "light_height_mm": better.light_height, "offset": None if better.offset is None else list(better.offset),
        "bar_mm": better.bar_mm, "min_line_mm": better.min_line_mm, "drop_faint": better.drop_faint,
    }
    return {"type": "auto", "set": settings, "changes": changes}


def guide_job(request, bed):
    request = fitted(request, bed)
    preview = {**build(request, with_parts=False).preview, "print": print_plan(request, bed)}
    return {"type": "guide", "html": guide_html(request, preview)}


def bed_center(bed):
    return (bed[0] + bed[2]) / 2, (bed[1] + bed[3]) / 2


def box_batch(request, bed, batch_id, revision):
    """(the chosen plate's parts, their placements). Raises before anything is written when the choice is stale or does not fit."""
    batch = chosen_batch(print_plan(request, bed), batch_id, revision)
    built = build(request)
    by_name = {part.name: part for part in built.parts}
    chosen = Built(parts=[by_name[name] for name in batch["names"]], preview=built.preview, warnings=built.warnings)
    placements = batch_placements(batch)
    if not footprints_fit(chosen, bed_center(bed), bed, placements):
        raise ValueError(PLATE_OVERFLOW)
    return chosen, placements


@dataclass(frozen=True)
class BuiltFile:
    """A lamp's 3MF, written and not yet handed to OrcaSlicer, and what its add was asked with."""
    path: str
    parts: frozenset  # their names
    is_box: bool
    filament: int  # the slot every part in the file is assigned to
    choice: dict  # which plate of a box
    warnings: list
    ask_first: bool
    agreed: str | None  # the state of the open project that the reader said yes to
    slots: dict | None = None  # the four of a color photo, as the page sent them

    def still_shown(self, shown):
        """Whether the page still shows the filaments and the plate this file was built for.

        `shown` is the page's "send". The file took a while to build, and the reader may have chosen another filament
        or plate meanwhile; what "send" does not name is not held against it.
        """
        built_for = {"filament": self.filament, **self.choice}
        if shown.get("slots", self.slots) != self.slots:
            return False
        return all(str(shown[key]) == str(value) for key, value in built_for.items() if key in shown)


class ShadowLampPage(orca.pages.PagesPluginCapabilityBase):
    worker = None  # one build at a time
    cleanup_timer = None
    objects_before = None  # what the project held when the last lamp was sent
    sent_parts = frozenset()  # the names of that lamp's parts
    sent_path = None  # and its file
    sent_box = False
    own_objects = frozenset()  # the ids of what this tab has put into the project
    built = None  # the BuiltFile that waits for the page's "send"
    open_project = OpenProject()  # OrcaSlicer makes one page, so it needs no constructor of its own

    def get_name(self):
        return PAGE_NAME

    def get_ui(self):
        return page_html()

    def get_icon(self):
        """OrcaSlicer strips the extension, adds .svg and uses an existing path as it is."""
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.svg").replace("\\", "/")

    def on_message(self, data):
        """Every error names its command, so the page knows which request it answers."""
        command = data.get("cmd")
        handlers = {"init": self._init, "project": self._project, "svg": self._svg, "preview": self._preview, "gallery": self._gallery, "auto": self._auto, "guide": self._guide,
                    "add": self._add, "send": self._send, "discard": self._discard, "placed": self._placed, "save": self._save, "open": self._open, "delete": self._delete}
        handler = handlers.get(command)
        if handler is None:
            return
        asked_by = "add" if command == "send" else command  # the two halves of one press
        try:
            handler(data)
        except ValueError as error:
            self.post_message({"type": "error", "cmd": asked_by, "message": str(error), **file_asked_about(command, data)})
        except OSError as error:
            self.post_message({**storage_error(asked_by, error), **file_asked_about(command, data)})

    def on_lifecycle_event(self, event, _ctx):
        self.open_project.note(event)

    def _file_path(self):
        return os.path.join(orca.host.plugin.storage(), FILE_NAME)

    def _free_path(self):
        """A file of its own for every add: OrcaSlicer may still ask about the last one, or the user may still have to import it."""
        path, number = self._file_path(), 1
        stem, ending = os.path.splitext(path)
        while os.path.exists(path):
            number += 1
            path = f"{stem}_{number}{ending}"
        return path

    def _library(self):
        return os.path.join(orca.host.plugin.storage(), LIBRARY_FOLDER)

    def _post_lamps(self):
        self.post_message({"type": "lamps", "lamps": list_lamps(self._library())})

    def _save(self, data):
        lamp = {"settings": dict(data.get("settings") or {}), "picture": dict(data.get("picture") or {})}
        if data.get("front"):  # absent without one, so such a lamp is stored as it always was
            lamp["front"] = data["front"]
        parse_request({**lamp["settings"], **lamp["picture"], "front": lamp.get("front")})  # refuse a broken lamp now, not on opening
        save_lamp(self._library(), str(data.get("name") or ""), lamp, time.time())
        self._post_lamps()

    def _open(self, data):
        lamp = load_lamp(self._library(), str(data.get("id") or ""))
        check_saved_lamp(lamp)
        self.post_message({"type": "lamp", "lamp": lamp})

    def _delete(self, data):
        delete_lamp(self._library(), str(data.get("id") or ""))
        self._post_lamps()

    @staticmethod
    def _project_state():
        """What the page needs to know about the printer and its filaments; the reader can change both in Prepare."""
        return {"filaments": filament_slots(), "nozzle_mm": nozzle_mm(), "bed": bed_corners()}

    def _project(self, _data):
        """Asked whenever the reader comes back to the tab. Unlike init it removes no file: OrcaSlicer may still ask about one."""
        self.post_message({"type": "project", **self._project_state()})

    def _init(self, _data):
        for path in glob.glob(os.path.join(glob.escape(orca.host.plugin.storage()), FILE_PATTERN)):  # left by a closed session
            remove_file(path)
        self.post_message({"type": "init", **self._project_state(), "lamps": list_lamps(self._library())})

    def _svg(self, data):
        """Quick enough for the UI thread: it reads the file's structure, the browser draws it.

        `load` is the page's number for the file it asked about, sent back so an answer for an earlier file can be told apart.
        """
        info = inspect_svg(str(data.get("text") or ""))
        self.post_message({"type": "svg", "aspect": info.aspect, "notes": info.notes, "load": data.get("load")})

    def _busy(self):
        return self.worker is not None and self.worker.is_alive()

    def _start(self, command, target, *arguments):
        """On a worker thread; inline when the user has not granted threads (the page waits a moment)."""
        worker = threading.Thread(target=self._guarded, args=(command, target, *arguments), daemon=True)
        try:
            worker.start()
        except PermissionError:
            self.worker = None
            self._guarded(command, target, *arguments)
            return
        self.worker = worker

    def _guarded(self, command, target, *arguments):
        try:
            self.post_message(target(*arguments))
        except ValueError as error:
            self.post_message({"type": "error", "cmd": command, "message": str(error)})
        except OSError as error:
            self.post_message(storage_error(command, error))
        except Exception as error:
            self.post_message({"type": "error", "cmd": command, "message": f"Something went wrong: {type(error).__name__}"})
            raise

    def _preview(self, data):
        request = parse_request(data)
        if self._busy():
            self.post_message({"type": "busy"})  # the page asks again when the running build answers
            return
        self._start("preview", preview_job, request, bed_for(request))

    def _gallery(self, data):
        self._start_job("gallery", gallery_job, parse_request(data), bed_bounds(), data.get("only"))

    def _auto(self, data):
        self._start_job("auto", auto_job, parse_request(data), bed_bounds())

    def _guide(self, data):
        request = parse_request(data)
        self._start_job("guide", guide_job, request, bed_for(request))

    def _start_job(self, command, target, *arguments):
        """Host values are read here, on the UI thread; the job itself runs on the worker."""
        if self._busy():
            raise ValueError(STILL_WORKING)
        self._start(command, target, *arguments)

    def _add(self, data):
        request = parse_request(data)
        if self._busy():
            raise ValueError(STILL_WORKING)
        filament = int(data.get("filament") or 1)
        choice = {"batch_id": str(data.get("batch_id") or ""), "revision": str(data.get("revision") or "")}  # only a box has several plates
        slots = None
        if prints_color_photo(request, choice["batch_id"]):
            slots = data.get("slots")
            check_slots_exist(body_filaments(slots).values())
        check_slots_exist([filament])
        ask_first, agreed = bool(data.get("ask_first")), data.get("told")
        if ask_first and self._ask_about_project(plate_objects(), agreed, changed=bool(agreed)):
            return
        self._start("add", self._build_file, request, filament, self._free_path(), bed_for(request), running_version(), choice, ask_first, agreed, slots)

    def _ask_about_project(self, objects, agreed, changed):
        """True when the page has to ask the reader first, and was told so. `changed`: since the reader's last word."""
        risk = self.open_project.at_risk(objects, self.own_objects)
        if risk is None or still_agreed(agreed, risk["project"]):
            return False
        self.post_message({"type": "occupied", "changed": changed, **risk})
        return True

    def _build_file(self, request, filament, path, bed, version, choice, ask_first, agreed, slots=None):
        """Runs on the worker: no host calls here, so the page answers "built" with "send", which comes in on the UI thread."""
        center = bed_center(bed)
        if request.box is not None:
            built, placements = box_batch(request, bed, **choice)
            warnings = list(built.warnings)
        else:
            built, placements = build(fitted(request, bed)), None
            warnings, choice = list(built.warnings), {}
            if not footprints_fit(built, center, bed):
                warnings.append(OFF_THE_BED)
        color_filaments = None if slots is None else body_filaments(slots)
        write_file(path, lamp_3mf(built, filament, center, version, bed_row_width(bed), placements, color_filaments))
        self.built = BuiltFile(path, frozenset(part.name for part in built.parts), request.box is not None, filament, choice, warnings, ask_first, agreed, slots)
        return {"type": "built"}

    def _discard(self, _data):
        """Drops a built file whose design changed before handoff."""
        lamp, self.built = self.built, None
        if lamp is not None:
            remove_file(lamp.path)

    def _send(self, data):
        """Hands the built file over, after a last look: the project may have changed while the parts were being built,
        and so may the filament or the plate that the page shows."""
        lamp, self.built = self.built, None
        if lamp is None:
            raise ValueError(NOTHING_BUILT)
        if not lamp.still_shown(data):
            remove_file(lamp.path)
            raise ValueError(CHANGED_SINCE_BUILD)
        objects = plate_objects()
        if lamp.ask_first and self._ask_about_project(objects, lamp.agreed, changed=True):
            remove_file(lamp.path)
            return
        self.objects_before, self.sent_parts, self.sent_path, self.sent_box = objects, lamp.parts, lamp.path, lamp.is_box
        answer = {"type": "added", **lamp.choice, "warnings": lamp.warnings}
        if plate.add_to_plate(lamp.path):
            self.post_message({**answer, "plate": "sent", "plate_in_use": bool(objects)})
        else:  # the user imports it by hand, so it stays until the next session
            self.post_message({**answer, "plate": "manual", "path": lamp.path})

    def _placed(self, _data):
        """OrcaSlicer may ask how to open the lamp, and the user may cancel, so the page asks here until all
        the lamp's parts show up. The file stays until then: the question can stay open for any length of time."""
        before, now = self.objects_before, plate_objects()
        if before is None or now is None:
            self.post_message({"type": "placed", "arrived": None, "stacked": False})  # nobody can say
            return
        arrived = self.sent_parts <= {name for number, name in now.items() if number not in before}
        if arrived:
            self.own_objects |= now.keys() - before.keys()
            self._schedule_cleanup(self.sent_path)
        stacked = arrived and bool(now.keys() & before.keys())
        answer = {"type": "placed", "arrived": arrived, "stacked": stacked}
        if self.sent_box:  # its plates share a project, so older parts are fine anywhere but underneath
            answer["on_top"] = stacked and self._landed_on_older_parts(before)
        self.post_message(answer)

    @staticmethod
    def _landed_on_older_parts(before):
        footprints = plate_footprints()
        older = [area for number, area in footprints.items() if number in before]
        return any(overlap(area, under) for number, area in footprints.items() if number not in before for under in older)

    def _schedule_cleanup(self, path):
        """Without threads the file stays; the next session's init removes it."""
        timer = threading.Timer(CLEANUP_DELAY_SECONDS, remove_file, args=(path,))
        timer.daemon = True
        try:
            timer.start()
        except PermissionError:
            return
        self.cleanup_timer = timer


@orca.plugin
class ShadowLampPlugin(orca.base):
    def register_capabilities(self):
        # Builds run on a thread so the slicer stays usable. No network: everything is local.
        orca.request_permissions(threading=True)
        orca.register_capability(ShadowLampPage)
