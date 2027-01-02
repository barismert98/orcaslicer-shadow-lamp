"""A 3MF with the lamp's parts on one plate: the base, the cap and the walls (a tube or eight panels).

Adapted from the factory's QR Studio writer. It holds no project settings, so OrcaSlicer keeps the
current presets and takes only the geometry and the filament of each object, or of each body of one. `app_version` must be
the running version: an older tag makes OrcaSlicer warn about old files.
"""
from __future__ import annotations

import io
import itertools
import math
import zipfile
from collections import namedtuple
from xml.sax.saxutils import quoteattr

import numpy as np
from manifold3d import CrossSection

from .build import Built, MeshData
from .front import CMY_BODIES, SLOTS_SHARED

HEADER = '<?xml version="1.0" encoding="UTF-8"?>\n'
NAMESPACES = (
    'unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
    'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
    'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"'
)
OBJECTS_PATH = "/3D/Objects/shadow_lamp.model"
MODEL_TYPE = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
IDENTITY = "1 0 0 0 1 0 0 0 1"
GAP = 6.0
PLATE_MARGIN = 5.0  # kept clear along the plate's edges
ROW_WIDTH = 256.0 - 2 * PLATE_MARGIN  # when the plate's own size is not given
DIAGONAL_DEGREES = 45.0  # a part too long for a row (the flat strip) lies corner to corner
CORNER_PARTS = 2  # the diagonal leaves room for two round parts, one in each free corner
DEFAULT_BED = (0.0, 0.0, 256.0, 256.0)  # left, bottom, right, top: a 256 mm plate, for when the host names none

FIRST_COMPONENT_UUID = 1000
NO_BODY_FILAMENT = "No filament slot is set for {name}."

Placement = namedtuple("Placement", "x y degrees")
Volume = namedtuple("Volume", "number name mesh filament")  # one mesh in one filament; numbers count from 1


def _uuid(number: int) -> str:
    return f"{number:08x}-5a1e-4c0d-9e11-5ad0f1a3b000"


def _size(mesh: MeshData) -> np.ndarray:
    return mesh.vertices[:, :2].max(axis=0) - mesh.vertices[:, :2].min(axis=0)


def _rows(sizes: list, row_width: float) -> list:
    """Shelf packing: parts left to right, a new row when the next one would pass `row_width`."""
    rows, current, width = [], [], 0.0
    for index, size in enumerate(sizes):
        if current and width + GAP + size[0] > row_width:
            rows.append(current)
            current, width = [], 0.0
        width += (GAP if current else 0.0) + size[0]
        current.append(index)
    return rows + ([current] if current else [])


def plate_positions(built: Built, bed_center: tuple, row_width: float = ROW_WIDTH) -> list:
    """Each part's Placement: in rows, or with one long part across the diagonal."""
    sizes = [_size(part.mesh) for part in built.parts]
    longest = int(np.argmax([size.max() for size in sizes]))
    if sizes[longest].max() > row_width and len(sizes) - 1 <= CORNER_PARTS:
        return _diagonal(sizes, longest, bed_center)
    return [Placement(x, y, 0.0) for x, y in row_centers(sizes, bed_center, row_width)]


def _diagonal(sizes: list, longest: int, bed_center: tuple) -> list:
    """The long part turned through the bed's center, the others just clear of it in the two free corners."""
    across = sizes[longest].min() / 2
    corners = iter([(-1.0, 1.0), (1.0, -1.0)])  # off the diagonal the long part runs along
    placements = []
    for index, size in enumerate(sizes):
        if index == longest:
            placements.append(Placement(bed_center[0], bed_center[1], DIAGONAL_DEGREES))
            continue
        distance = (across + size.max() / 2 + GAP) / math.sqrt(2)
        dx, dy = next(corners)
        placements.append(Placement(bed_center[0] + dx * distance, bed_center[1] + dy * distance, 0.0))
    return placements


def row_centers(sizes: list, bed_center: tuple, row_width: float) -> list:
    """Centers packed in rows in plate order, the whole block centered on the bed."""
    rows = _rows(sizes, row_width)
    heights = [max(sizes[i][1] for i in row) for row in rows]
    block_width = max(sum(sizes[i][0] for i in row) + GAP * (len(row) - 1) for row in rows)
    block_height = sum(heights) + GAP * (len(rows) - 1)
    positions = [None] * len(sizes)
    top = bed_center[1] + block_height / 2
    for row, height in zip(rows, heights):
        x = bed_center[0] - block_width / 2
        for index in row:
            positions[index] = (x + sizes[index][0] / 2, top - height / 2)
            x += sizes[index][0] + GAP
        top -= height + GAP
    return positions


def _mesh_object(object_id: int, mesh: MeshData) -> str:
    points = "".join(f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in mesh.vertices.tolist())
    cells = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in mesh.triangles.tolist())
    return f'<object id="{object_id}" p:UUID="{_uuid(object_id)}" type="model"><mesh><vertices>{points}</vertices><triangles>{cells}</triangles></mesh></object>'


def _turn(degrees: float) -> np.ndarray:
    """2 x 2 rotation for row vectors, as 3MF applies its transforms."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return np.array([[c, s], [-s, c]])


def _transform(placement: Placement) -> str:
    (m00, m01), (m10, m11) = _turn(placement.degrees)
    return f"{m00:.6f} {m01:.6f} 0 {m10:.6f} {m11:.6f} 0 0 0 1 {placement.x:.3f} {placement.y:.3f} 0"


def _volumes(parts: list, filament: int, body_filaments: dict | None) -> list:
    """Per part its Volumes, numbered through the whole file: one, or one per body of a part in several filaments."""
    if any(body.name in CMY_BODIES.values() for part in parts for body in part.bodies):
        _check_color_slots(body_filaments)
    numbers = itertools.count(1)
    return [
        [Volume(next(numbers), body.name, body.mesh, _body_filament(body.name, body_filaments)) for body in part.bodies]
        or [Volume(next(numbers), part.name, part.mesh, filament)]
        for part in parts
    ]


def _check_color_slots(body_filaments: dict | None) -> None:
    """A color panel needs four slots that differ, as the page asks for them, even when its photo leaves a color out."""
    slots = [_body_filament(name, body_filaments) for name in CMY_BODIES.values()]
    if len(set(slots)) < len(slots):
        raise ValueError(SLOTS_SHARED)


def _body_filament(name: str, body_filaments: dict | None) -> int:
    filament = (body_filaments or {}).get(name)
    if type(filament) is not int or filament < 1:
        raise ValueError(NO_BODY_FILAMENT.format(name=name))
    return filament


def _root_model(volumes: list, positions: list, app_version: str) -> str:
    count = sum(map(len, volumes))

    def component(volume: Volume) -> str:
        return (f'<component p:path="{OBJECTS_PATH}" objectid="{volume.number}" p:UUID="{_uuid(FIRST_COMPONENT_UUID + volume.number - 1)}" '
                f'transform="{IDENTITY} 0 0 0"/>')

    objects = "".join(
        f'<object id="{count + i + 1}" p:UUID="{_uuid(count + i + 1)}" type="model"><components>'
        + "".join(map(component, own)) + "</components></object>"
        for i, own in enumerate(volumes)
    )
    items = "".join(
        f'<item objectid="{count + i + 1}" p:UUID="{_uuid(2000 + i)}" transform="{_transform(placement)}" printable="1"/>'
        for i, placement in enumerate(positions)
    )
    return (
        f"{HEADER}<model {NAMESPACES}>"
        '<metadata name="Application">BambuStudio-02.08.01.55</metadata>'
        f'<metadata name="OrcaSlicer">{app_version}</metadata>'
        '<metadata name="BambuStudio:3mfVersion">1</metadata>'
        f'<resources>{objects}</resources><build p:UUID="{_uuid(3000)}">{items}</build></model>\n'
    )


def _model_settings(parts: list, volumes: list) -> str:
    """An object's own filament is its first volume's; every volume then names its own."""
    count = sum(map(len, volumes))
    objects = "".join(
        f'<object id="{count + i + 1}"><metadata key="name" value={quoteattr(part.name)}/><metadata key="extruder" value="{own[0].filament}"/>'
        + "".join(f'<metadata key="{key}" value={quoteattr(value)}/>' for key, value in part.settings.items())
        + "".join(
            f'<part id="{volume.number}" subtype="normal_part"><metadata key="name" value={quoteattr(volume.name)}/>'
            f'<metadata key="extruder" value="{volume.filament}"/></part>'
            for volume in own
        )
        + "</object>"
        for i, (part, own) in enumerate(zip(parts, volumes))
    )
    return f"{HEADER}<config>{objects}</config>\n"


def _relationships(target: str) -> str:
    return (
        f'{HEADER}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Target="{target}" Id="rel-1" Type="{MODEL_TYPE}"/></Relationships>\n'
    )


def lamp_3mf(built: Built, filament: int, bed_center: tuple, app_version: str, row_width: float = ROW_WIDTH, placements: list | None = None,
             body_filaments: dict | None = None) -> bytes:
    """`placements` puts each part at a planned spot; without them the parts are packed here.

    `body_filaments` is {body ID: filament slot} for a part in several filaments; `filament` prints
    all the others. A body without a slot, or a color panel without four slots that differ, is a
    ValueError, before anything is written.
    """
    parts = built.parts
    volumes = _volumes(parts, filament, body_filaments)
    placements = placements or plate_positions(built, bed_center, row_width)
    meshes = "".join(_mesh_object(volume.number, volume.mesh) for own in volumes for volume in own)
    files = {
        "[Content_Types].xml": (
            f'{HEADER}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>\n'
        ),
        "_rels/.rels": _relationships("/3D/3dmodel.model"),
        "3D/3dmodel.model": _root_model(volumes, placements, app_version),
        "3D/_rels/3dmodel.model.rels": _relationships(OBJECTS_PATH),
        OBJECTS_PATH[1:]: f'{HEADER}<model {NAMESPACES}><metadata name="BambuStudio:3mfVersion">1</metadata><resources>{meshes}</resources><build/></model>\n',
        "Metadata/model_settings.config": _model_settings(parts, volumes),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def _footprint(mesh: MeshData, placement: Placement) -> CrossSection:
    points = mesh.vertices[:, :2] @ _turn(placement.degrees) + (placement.x, placement.y)
    return CrossSection.hull_points(points)


def bed_row_width(bed: tuple) -> float:
    return bed[2] - bed[0] - 2 * PLATE_MARGIN


def footprints_fit(built: Built, bed_center: tuple, bed: tuple = DEFAULT_BED, placements: list | None = None) -> bool:
    """True when every part lies inside `bed` (left, bottom, right, top) without touching another."""
    placements = placements or plate_positions(built, bed_center, bed_row_width(bed))
    shapes = [_footprint(part.mesh, at) for part, at in zip(built.parts, placements)]
    left, bottom, right, top = bed
    inside = all(left <= low_x and bottom <= low_y and high_x <= right and high_y <= top for low_x, low_y, high_x, high_y in (s.bounds() for s in shapes))
    apart = all((shapes[i] ^ shapes[j]).is_empty() for i in range(len(shapes)) for j in range(i + 1, len(shapes)))
    return inside and apart
