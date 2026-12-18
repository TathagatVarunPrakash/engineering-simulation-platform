"""Real STL parsing (binary + ASCII) and STEP header/entity inspection.

STEP in v0.1: the original file is stored and inspected only; no mesh
preview or conversion is generated (preview_status="not_generated").
"""
from __future__ import annotations

import math
import re
import struct
from collections import Counter

UNIT_TO_MM = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "in": 25.4}


class GeometryParseError(ValueError):
    pass


def _bbox(points, unit):
    mins = [min(p[i] for p in points) for i in range(3)]
    maxs = [max(p[i] for p in points) for i in range(3)]
    size = [maxs[i] - mins[i] for i in range(3)]
    f = UNIT_TO_MM[unit]
    return {
        "unit": unit,
        "min": mins, "max": maxs, "size": size,
        "min_mm": [v * f for v in mins],
        "max_mm": [v * f for v in maxs],
        "size_mm": [v * f for v in size],
    }


def _parse_binary_stl(data: bytes):
    count = struct.unpack_from("<I", data, 80)[0]
    triangles, normals = [], []
    offset = 84
    for _ in range(count):
        vals = struct.unpack_from("<12fH", data, offset)
        offset += 50
        normals.append(tuple(vals[0:3]))
        triangles.append((tuple(vals[3:6]), tuple(vals[6:9]), tuple(vals[9:12])))
    return triangles, normals


_VERTEX_RE = re.compile(
    r"vertex\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)")
_FACET_RE = re.compile(
    r"facet\s+normal\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)")


def _parse_ascii_stl(text: str):
    vertices = [tuple(float(x) for x in m) for m in _VERTEX_RE.findall(text)]
    normals = [tuple(float(x) for x in m) for m in _FACET_RE.findall(text)]
    if len(vertices) % 3 != 0:
        raise GeometryParseError(
            f"ASCII STL vertex count {len(vertices)} is not a multiple of 3")
    triangles = [tuple(vertices[i:i + 3]) for i in range(0, len(vertices), 3)]
    return triangles, normals


def parse_stl(data: bytes, unit: str) -> dict:
    is_binary = False
    if len(data) >= 84:
        count = struct.unpack_from("<I", data, 80)[0]
        if count > 0 and 84 + 50 * count == len(data):
            is_binary = True
    if is_binary:
        triangles, normals = _parse_binary_stl(data)
        encoding = "binary"
    else:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            try:
                text = data.decode("latin-1")
            except Exception:
                raise GeometryParseError("STL file is neither valid binary nor ASCII STL")
        if "solid" not in text[:200].lower() or "facet" not in text.lower():
            raise GeometryParseError("file content is not a recognisable STL (no solid/facet records)")
        triangles, normals = _parse_ascii_stl(text)
        encoding = "ascii"

    if not triangles:
        raise GeometryParseError("STL contains 0 triangles")

    points = [p for tri in triangles for p in tri]
    if not all(math.isfinite(c) for p in points for c in p):
        raise GeometryParseError("STL contains non-finite vertex coordinates")

    degenerate = 0
    inconsistent_normals = 0
    edge_counts: Counter = Counter()
    for idx, (a, b, c) in enumerate(triangles):
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        cx, cy, cz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        area2 = math.sqrt(cx * cx + cy * cy + cz * cz)
        if area2 <= 1e-12:
            degenerate += 1
        elif idx < len(normals):
            n = normals[idx]
            nlen = math.sqrt(sum(v * v for v in n))
            if nlen > 0 and (cx * n[0] + cy * n[1] + cz * n[2]) < 0:
                inconsistent_normals += 1
        for p, q in ((a, b), (b, c), (c, a)):
            edge_counts[tuple(sorted((p, q)))] += 1

    watertight = bool(edge_counts) and all(v == 2 for v in edge_counts.values())
    warnings = []
    if not watertight:
        open_edges = sum(1 for v in edge_counts.values() if v != 2)
        warnings.append(f"mesh is not watertight: {open_edges} edge(s) are not shared by exactly 2 triangles")
    if degenerate:
        warnings.append(f"{degenerate} degenerate (zero-area) triangle(s)")
    if inconsistent_normals:
        warnings.append(f"{inconsistent_normals} triangle(s) have stored normals opposite to vertex winding")

    return {
        "encoding": encoding,
        "triangle_count": len(triangles),
        "bbox": _bbox(points, unit),
        "watertight": watertight,
        "degenerate_triangle_count": degenerate,
        "inconsistent_normal_count": inconsistent_normals,
        "warnings": warnings,
        "preview_status": "available",
    }


_ENTITY_RE = re.compile(r"^#\d+\s*=\s*([A-Z][A-Z0-9_]*)\s*\(", re.MULTILINE)
_CARTESIAN_RE = re.compile(
    r"CARTESIAN_POINT\s*\(\s*'[^']*'\s*,\s*\(\s*([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)\s*\)\s*\)")


def _header_field(text: str, name: str):
    m = re.search(name + r"\s*\((.*?)\)\s*;", text, re.DOTALL | re.IGNORECASE)
    if not m:
        return None
    return [s.strip() for s in re.findall(r"'([^']*)'", m.group(1))]


def parse_step(data: bytes, unit: str) -> dict:
    text = data.decode("utf-8", errors="replace")
    if "ISO-10303-21" not in text[:2000]:
        raise GeometryParseError("file is not a STEP file: missing ISO-10303-21 header")
    file_name = _header_field(text, "FILE_NAME")
    file_schema = _header_field(text, "FILE_SCHEMA")
    entities = Counter(_ENTITY_RE.findall(text))
    points = [tuple(float(x) for x in m) for m in _CARTESIAN_RE.findall(text)]
    warnings = ["STEP preview/conversion is not generated in v0.1; original file stored only"]
    if not points:
        warnings.append("no CARTESIAN_POINT coordinates found; bounding box unavailable")
    return {
        "triangle_count": None,
        "bbox": _bbox(points, unit) if points else None,
        "watertight": None,
        "degenerate_triangle_count": None,
        "warnings": warnings,
        "preview_status": "not_generated",
        "header": {"file_name": file_name, "file_schema": file_schema},
        "entity_count": int(sum(entities.values())),
        "entity_types": [{"type": t, "count": c} for t, c in entities.most_common(20)],
        "cartesian_point_count": len(points),
    }
