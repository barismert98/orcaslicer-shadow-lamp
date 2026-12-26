"""What the page needs to know before it draws an SVG: its proportions and what will not show.

The browser draws the SVG itself (as a picture, so it loads no other files and runs no scripts).
This module only reads the file's structure, with the standard library, and refuses DTDs and
entities outright so a crafted file cannot make the parser expand text without limit.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass, field

MAX_SVG_BYTES = 4 * 1024 * 1024
LENGTH = re.compile(r"^\s*([0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?)\s*(px|mm|cm|in|pt|pc)?\s*$")
EMBEDDED_PREFIX = "data:"
XLINK_HREF = "{http://www.w3.org/1999/xlink}href"

TOO_LARGE = "This SVG is too large (over 4 MB). Simplify it or export a PNG."
HAS_DTD = "This SVG declares a DOCTYPE or entities. Save it again as plain SVG."
UNREADABLE = "This SVG could not be read: {reason}."
NOT_SVG = "This file is not an SVG drawing."
NO_SIZE = "This SVG has no size. Give it a viewBox (or a width and height) and try again."
TEXT_NOTE = "It has {count} text {noun}. Text is drawn with this computer's fonts; convert it to outlines for an exact shape."
LINKED_NOTE = "{count} linked {noun} left out: an SVG drawn as a picture cannot load other files. Embed them, or export a PNG."
SCRIPT_NOTE = "Scripts in it are not run."


@dataclass(frozen=True)
class SvgInfo:
    aspect: float  # width / height
    notes: list = field(default_factory=list)  # plain sentences for the page


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _length(text: str | None) -> float | None:
    """A length in absolute units; percentages and missing values give None."""
    match = LENGTH.match(text or "")
    return float(match.group(1)) if match else None


def _aspect(root) -> float:
    parts = re.split(r"[\s,]+", (root.get("viewBox") or "").strip())
    if len(parts) == 4:
        try:
            width, height = float(parts[2]), float(parts[3])
        except ValueError:
            width = height = 0.0
        if width > 0 and height > 0:
            return width / height
    width, height = _length(root.get("width")), _length(root.get("height"))
    if width and height:
        return width / height
    raise ValueError(NO_SIZE)


def _plural(count: int, one: str, many: str) -> str:
    return one if count == 1 else many


def _notes(root) -> list:
    counts = {"text": 0, "linked": 0, "script": 0}
    for element in root.iter():
        name = _local(element.tag)
        if name == "text":
            counts["text"] += 1
        elif name == "image":
            href = element.get("href") or element.get(XLINK_HREF) or ""
            if not href.strip().startswith(EMBEDDED_PREFIX):
                counts["linked"] += 1
        elif name == "script":
            counts["script"] += 1
    notes = []
    if counts["text"]:
        notes.append(TEXT_NOTE.format(count=counts["text"], noun=_plural(counts["text"], "element", "elements")))
    if counts["linked"]:
        notes.append(LINKED_NOTE.format(count=counts["linked"], noun=_plural(counts["linked"], "picture is", "pictures are")))
    if counts["script"]:
        notes.append(SCRIPT_NOTE)
    return notes


def inspect_svg(text: str) -> SvgInfo:
    if len(text.encode("utf-8", "surrogatepass")) > MAX_SVG_BYTES:
        raise ValueError(TOO_LARGE)
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise ValueError(HAS_DTD)
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        raise ValueError(UNREADABLE.format(reason=str(error).split(":")[0])) from None
    if _local(root.tag) != "svg":
        raise ValueError(NOT_SVG)
    return SvgInfo(aspect=_aspect(root), notes=_notes(root))
