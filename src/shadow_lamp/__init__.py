"""Shadow Lamp for OrcaSlicer 2.5: one picture becomes a wall lamp that throws its shadow.

Host calls happen here, on the UI thread. Builds run on one worker thread and touch only plain
data. The picture is stored only when the user saves a lamp (in the plugin's own data folder, until
they delete it); the 3MF for the plate holds geometry only and is removed soon after OrcaSlicer has
loaded it.
"""
import base64
import binascii
import os
import re
import threading
import time

import orca

from . import plate
from .core.auto import auto_setup
from .core.bed import batch_placements, chosen_batch, fitted, pieces_for, print_plan, too_big
from .core.build import Built, build, gallery, request_from
from .core.guide import guide_html
from .core.library import delete_lamp, list_lamps, load_lamp, save_lamp
from .core.optics import LIGHT_HEIGHTS
from .core.svg import inspect_svg
from .core.threemf import DEFAULT_BED, bed_row_width, footprints_fit, lamp_3mf
from .ui import page_html

PAGE_NAME = "Shadow Lamp"
FILE_NAME = "shadow_lamp.3mf"
LIBRARY_FOLDER = "lamps"
CLEANUP_DELAY_SECONDS = 120  # counted from the parts reaching the plate, so OrcaSlicer has finished with the file
UNKNOWN_VERSION = "2.5.0"
FALLBACK_COLOR = "#808080"
DEFAULT_NOZZLE_MM = 0.4  # when the printer profile does not say
MISSING_SLOT = "This project has no filament {slot}. Add it in OrcaSlicer, or pick another filament."
STILL_WORKING = "Still working on the last request. Try again when it has finished."
BAD_PICTURE = "The picture data did not arrive complete. Pick the image again."
OFF_THE_BED = "The parts do not all fit on one plate of this printer. In Prepare, add a second plate and move the parts that stick out onto it."
PLATE_OVERFLOW = "This plate's parts do not fit the printer as planned, so nothing was added. Reduce the box size and try again."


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


def bed_bounds():
    """(left, bottom, right, top) of the printable area."""
    corners = re.findall(r"([-\d.]+)x([-\d.]+)", str(preset_value("printable_area") or ""))
    if not corners:
        return DEFAULT_BED
    xs, ys = [float(x) for x, _ in corners], [float(y) for _, y in corners]
    return min(xs), min(ys), max(xs), max(ys)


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
        return str(orca.host.app_info()["version"])
    except (RuntimeError, KeyError, AttributeError, TypeError):
        return UNKNOWN_VERSION


def plate_objects():
    """The names of the objects in the project by id, or None when OrcaSlicer does not say."""
    try:
        return {model_object.id(): model_object.name for model_object in orca.host.model().objects()}
    except (RuntimeError, AttributeError, TypeError):
        return None


def remove_file(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def decode_base64(text):
    try:
        return base64.b64decode(text or "", validate=True)
    except (binascii.Error, ValueError, TypeError):
        raise ValueError(BAD_PICTURE) from None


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


class ShadowLampPage(orca.pages.PagesPluginCapabilityBase):
    worker = None  # one build at a time
    cleanup_timer = None
    objects_before = None  # what the project held when the last lamp was sent
    sent_parts = frozenset()  # the names of that lamp's parts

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
        handlers = {"init": self._init, "svg": self._svg, "preview": self._preview, "gallery": self._gallery, "auto": self._auto, "guide": self._guide, "add": self._add, "placed": self._placed,
                    "save": self._save, "open": self._open, "delete": self._delete}
        handler = handlers.get(command)
        if handler is None:
            return
        try:
            handler(data)
        except (ValueError, OSError) as error:
            self.post_message({"type": "error", "cmd": command, "message": str(error)})

    def _file_path(self):
        return os.path.join(orca.host.plugin.storage(), FILE_NAME)

    def _library(self):
        return os.path.join(orca.host.plugin.storage(), LIBRARY_FOLDER)

    def _post_lamps(self):
        self.post_message({"type": "lamps", "lamps": list_lamps(self._library())})

    def _save(self, data):
        lamp = {"settings": dict(data.get("settings") or {}), "picture": dict(data.get("picture") or {})}
        parse_request({**lamp["settings"], **lamp["picture"]})  # refuse a broken lamp now, not on opening
        save_lamp(self._library(), str(data.get("name") or ""), lamp, time.time())
        self._post_lamps()

    def _open(self, data):
        self.post_message({"type": "lamp", "lamp": load_lamp(self._library(), str(data.get("id") or ""))})

    def _delete(self, data):
        delete_lamp(self._library(), str(data.get("id") or ""))
        self._post_lamps()

    def _init(self, _data):
        remove_file(self._file_path())  # a file left by a closed session
        self.post_message({"type": "init", "filaments": filament_slots(), "nozzle_mm": nozzle_mm(), "lamps": list_lamps(self._library())})

    def _svg(self, data):
        """Quick enough for the UI thread: it reads the file's structure, the browser draws it."""
        info = inspect_svg(str(data.get("text") or ""))
        self.post_message({"type": "svg", "aspect": info.aspect, "notes": info.notes})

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
        except (ValueError, OSError) as error:
            self.post_message({"type": "error", "cmd": command, "message": str(error)})
        except Exception as error:
            self.post_message({"type": "error", "cmd": command, "message": f"Something went wrong: {type(error).__name__}"})
            raise

    def _preview(self, data):
        request = parse_request(data)
        if self._busy():
            self.post_message({"type": "busy"})  # the page asks again when the running build answers
            return
        self._start("preview", preview_job, request, bed_bounds())

    def _gallery(self, data):
        self._start_job("gallery", gallery_job, parse_request(data), bed_bounds(), data.get("only"))

    def _auto(self, data):
        self._start_job("auto", auto_job, parse_request(data), bed_bounds())

    def _guide(self, data):
        self._start_job("guide", guide_job, parse_request(data), bed_bounds())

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
        if filament not in {f["slot"] for f in filament_slots()}:
            raise ValueError(MISSING_SLOT.format(slot=filament))
        if self.cleanup_timer is not None:
            self.cleanup_timer.cancel()  # an older timer must not remove this add's file
        path = self._file_path()
        remove_file(path)
        self.objects_before = plate_objects()
        choice = {"batch_id": str(data.get("batch_id") or ""), "revision": str(data.get("revision") or "")}  # only a box has several plates
        self._start("add", self._build_and_place, request, filament, path, bed_bounds(), running_version(), bool(self.objects_before), choice)

    def _build_and_place(self, request, filament, path, bed, version, plate_in_use, choice):
        """Runs on the worker: no host calls here."""
        center = bed_center(bed)
        if request.box is not None:
            built, placements = box_batch(request, bed, **choice)
            warnings, answer = list(built.warnings), {"type": "added", **choice}
        else:
            built, placements = build(fitted(request, bed)), None
            warnings, answer = list(built.warnings), {"type": "added"}
            if not footprints_fit(built, center, bed):
                warnings.append(OFF_THE_BED)
        self.sent_parts = frozenset(part.name for part in built.parts)
        with open(path, "wb") as handle:
            handle.write(lamp_3mf(built, filament, center, version, bed_row_width(bed), placements))
        if not plate.add_to_plate(path):
            # the user imports it by hand, so it stays until the next add or the next session
            return {**answer, "plate": "manual", "path": path, "warnings": warnings}
        return {**answer, "plate": "sent", "plate_in_use": plate_in_use, "warnings": warnings}

    def _placed(self, _data):
        """OrcaSlicer may ask how to open the lamp, and the user may cancel, so the page asks here until all
        the lamp's parts show up. The file stays until then: the question can stay open for any length of time."""
        before, now = self.objects_before, plate_objects()
        if before is None or now is None:
            self.post_message({"type": "placed", "arrived": None, "stacked": False})  # nobody can say
            return
        arrived = self.sent_parts <= {name for number, name in now.items() if number not in before}
        if arrived:
            self._schedule_cleanup(self._file_path())
        stacked = arrived and bool(now.keys() & before.keys())
        self.post_message({"type": "placed", "arrived": arrived, "stacked": stacked})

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
