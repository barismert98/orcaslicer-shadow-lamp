"""Saved lamps: the picture's gray grid and the page's settings, one JSON file each, in the plugin's
own data folder. Only what the user saves is kept, and nothing is removed without them deleting it.
"""
from __future__ import annotations

import json
import os
import re

MAX_LAMPS = 12
MAX_NAME = 60
PREFIX, SUFFIX = "lamp-", ".json"
ID_PATTERN = re.compile(r"^lamp-\d+$")
FULL = "12 lamps are saved. Delete one to save another."
MISSING = "That saved lamp is gone. Pick another."
DAMAGED = "That saved lamp is damaged and can’t be opened. Delete it and save the lamp again."
RECORD_FIELDS = {"id": str, "name": str, "saved": (int, float), "settings": dict, "picture": dict}  # what save_lamp writes


def _path(folder: str, lamp_id: str) -> str:
    if not ID_PATTERN.match(str(lamp_id)):
        raise ValueError(MISSING)
    return os.path.join(folder, lamp_id + SUFFIX)


def _ids(folder: str) -> list:
    try:
        names = os.listdir(folder)
    except FileNotFoundError:
        return []
    return [name[: -len(SUFFIX)] for name in names if name.startswith(PREFIX) and name.endswith(SUFFIX)]


def save_lamp(folder: str, name: str, lamp: dict, now: float) -> str:
    """`lamp` holds "settings" and "picture"; returns the new lamp's id."""
    if len(_ids(folder)) >= MAX_LAMPS:
        raise ValueError(FULL)
    lamp_id = f"{PREFIX}{int(now * 1000)}"
    while os.path.exists(_path(folder, lamp_id)):
        lamp_id = f"{PREFIX}{int(lamp_id[len(PREFIX):]) + 1}"
    record = {"id": lamp_id, "name": (name or "").strip()[:MAX_NAME] or "Lamp", "saved": now, **lamp}
    os.makedirs(folder, exist_ok=True)
    with open(_path(folder, lamp_id), "w", encoding="utf-8") as handle:
        json.dump(record, handle)
    return lamp_id


def load_lamp(folder: str, lamp_id: str) -> dict:
    """The saved record. A file that is JSON but not a lamp is refused; what its pictures hold is the caller's to check."""
    try:
        with open(_path(folder, lamp_id), encoding="utf-8") as handle:
            record = json.load(handle)
    except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError(MISSING) from None
    if not _is_record(record):
        raise ValueError(DAMAGED)
    return record


def _is_record(record) -> bool:
    return isinstance(record, dict) and all(isinstance(record.get(field), kind) for field, kind in RECORD_FIELDS.items())


def list_lamps(folder: str) -> list:
    """Newest first, without the pictures: id, name, saved time and shape."""
    found = []
    for lamp_id in _ids(folder):
        try:
            record = load_lamp(folder, lamp_id)
        except ValueError:
            continue  # a broken file is skipped, not shown
        found.append({"id": record["id"], "name": record["name"], "saved": record["saved"], "shape": record.get("settings", {}).get("shape")})
    return sorted(found, key=lambda lamp: lamp["saved"], reverse=True)


def delete_lamp(folder: str, lamp_id: str) -> None:
    try:
        os.remove(_path(folder, lamp_id))
    except FileNotFoundError:
        pass
