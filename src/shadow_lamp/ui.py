"""The page shown in the Shadow Lamp tab: the wall on the left, five steps on the right.

The browser decodes the picture (PNG, JPG or SVG) and sends a gray grid; nothing is uploaded
anywhere. Python answers with the simulated light on the wall, the fit, the checks and the panels
laid flat; the page only draws them. Its markup, style and script live in the page folder.
"""
import base64
import json
import os

from .core.test_lamp import test_lamp_svg
from .style import CSS

PACKAGE_FOLDER = os.path.dirname(os.path.abspath(__file__))
SAMPLE_NAMES = ("cat", "tree", "moon", "bird", "house", "rocket")


def _page_file(name: str) -> str:
    with open(os.path.join(PACKAGE_FOLDER, "page", name), encoding="utf-8") as handle:
        return handle.read()


def _svg_data_url(svg: bytes) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg).decode("ascii")


def _packaged_svg(*parts: str) -> str:
    with open(os.path.join(PACKAGE_FOLDER, *parts), "rb") as handle:
        return _svg_data_url(handle.read())


def page_html() -> str:
    samples = {name: _packaged_svg("samples", f"{name}.svg") for name in SAMPLE_NAMES}
    script = ((_page_file("draw.js") + "\n" + _page_file("box.js") + _page_file("page.js"))
              .replace("/*EXAMPLE*/", _page_file("example.json"))
              .replace("/*SAMPLE*/", _packaged_svg("sample.svg"))
              .replace("/*TEST_LAMP*/", _svg_data_url(test_lamp_svg().encode("utf-8")))
              .replace("/*SAMPLES*/", json.dumps(samples)))
    return (_page_file("page.html")
            .replace("/*STYLE*/", CSS)
            .replace("/*PAGE_STYLE*/", _page_file("page.css"))
            .replace("/*SCRIPT*/", script))
