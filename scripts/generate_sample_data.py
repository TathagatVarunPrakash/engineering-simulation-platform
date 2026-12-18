#!/usr/bin/env python3
"""Generate the benign sample data shipped with the platform.

Deterministic, standard-library only. Regenerates:

- sample_data/cad/polymer_tensile_specimen.stl
    A tensile-specimen-like "dogbone": a 2D dogbone profile (100 mm long,
    20 mm wide grips, 10 mm wide gauge section, smooth transitions)
    extruded to 3 mm thickness. Binary STL, millimetres, watertight.
    The script parses the file back and verifies triangle count,
    bounding box and manifold/watertight status before reporting success.
- sample_data/environment/lab_environment_sample.csv
    48 hourly laboratory temperature / relative-humidity rows.
- sample_data/materials/epoxy_sample.json
- sample_data/materials/silicone_sample.json
    Illustrative example material properties (value + unit + source).

Benign polymers only. Example values are illustrative, not design data.
"""

from __future__ import annotations

import csv
import json
import math
import struct
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "sample_data"

# --------------------------------------------------------------------------
# Dogbone profile
# --------------------------------------------------------------------------

LENGTH_MM = 100.0        # overall, x from -50 to +50
GRIP_HALF_WIDTH_MM = 10.0    # grips 20 mm wide
GAUGE_HALF_WIDTH_MM = 5.0    # gauge section 10 mm wide
GAUGE_HALF_LENGTH_MM = 12.0  # straight gauge, x from -12 to +12
TRANSITION_END_MM = 25.0     # transitions run |x| = 12 .. 25
THICKNESS_MM = 3.0


def _smoothstep(t: float) -> float:
    """Smooth 0->1 ramp with zero slope at both ends."""
    return t * t * (3.0 - 2.0 * t)


def dogbone_profile(transition_segments: int = 10) -> list[tuple[float, float]]:
    """Closed 2D dogbone outline (CCW), not repeating the first point."""
    half_len = LENGTH_MM / 2.0
    pts: list[tuple[float, float]] = []

    # Bottom edge, left to right: grip -> transition -> gauge -> transition -> grip
    pts.append((-half_len, -GRIP_HALF_WIDTH_MM))
    pts.append((-TRANSITION_END_MM, -GRIP_HALF_WIDTH_MM))
    for i in range(1, transition_segments):
        t = i / transition_segments
        x = -TRANSITION_END_MM + t * (TRANSITION_END_MM - GAUGE_HALF_LENGTH_MM)
        y = -(GRIP_HALF_WIDTH_MM
              + _smoothstep(t) * (GAUGE_HALF_WIDTH_MM - GRIP_HALF_WIDTH_MM))
        pts.append((x, y))
    pts.append((-GAUGE_HALF_LENGTH_MM, -GAUGE_HALF_WIDTH_MM))
    pts.append((GAUGE_HALF_LENGTH_MM, -GAUGE_HALF_WIDTH_MM))
    for i in range(1, transition_segments):
        t = i / transition_segments
        x = GAUGE_HALF_LENGTH_MM + t * (TRANSITION_END_MM - GAUGE_HALF_LENGTH_MM)
        y = -(GAUGE_HALF_WIDTH_MM
              + _smoothstep(t) * (GRIP_HALF_WIDTH_MM - GAUGE_HALF_WIDTH_MM))
        pts.append((x, y))
    pts.append((TRANSITION_END_MM, -GRIP_HALF_WIDTH_MM))
    pts.append((half_len, -GRIP_HALF_WIDTH_MM))

    # Right end, then top edge right to left (mirror of the bottom).
    pts.append((half_len, GRIP_HALF_WIDTH_MM))
    pts.append((TRANSITION_END_MM, GRIP_HALF_WIDTH_MM))
    for i in range(1, transition_segments):
        t = i / transition_segments
        x = TRANSITION_END_MM - t * (TRANSITION_END_MM - GAUGE_HALF_LENGTH_MM)
        y = GRIP_HALF_WIDTH_MM + _smoothstep(t) * (
            GAUGE_HALF_WIDTH_MM - GRIP_HALF_WIDTH_MM)
        pts.append((x, y))
    pts.append((GAUGE_HALF_LENGTH_MM, GAUGE_HALF_WIDTH_MM))
    pts.append((-GAUGE_HALF_LENGTH_MM, GAUGE_HALF_WIDTH_MM))
    for i in range(1, transition_segments):
        t = i / transition_segments
        x = -GAUGE_HALF_LENGTH_MM - t * (TRANSITION_END_MM - GAUGE_HALF_LENGTH_MM)
        y = GAUGE_HALF_WIDTH_MM + _smoothstep(t) * (
            GRIP_HALF_WIDTH_MM - GAUGE_HALF_WIDTH_MM)
        pts.append((x, y))
    pts.append((-TRANSITION_END_MM, GRIP_HALF_WIDTH_MM))
    pts.append((-half_len, GRIP_HALF_WIDTH_MM))

    # Ensure counter-clockwise winding (positive signed area).
    area2 = sum(
        x1 * y2 - x2 * y1
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1])
    )
    if area2 < 0:
        pts.reverse()
    return pts


# --------------------------------------------------------------------------
# Ear-clipping triangulation of the (simple, possibly concave) profile
# --------------------------------------------------------------------------

def _cross(a, b, c) -> float:
    """Z of (b-a) x (c-a); >0 means a->b->c turns left (CCW polygon)."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _point_in_triangle(p, a, b, c) -> bool:
    d1 = _cross(a, b, p)
    d2 = _cross(b, c, p)
    d3 = _cross(c, a, p)
    eps = 1e-12
    return d1 > eps and d2 > eps and d3 > eps


def triangulate(profile: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Ear clipping. Returns index triples into `profile`, CCW."""
    idx = list(range(len(profile)))
    triangles: list[tuple[int, int, int]] = []
    guard = 0
    while len(idx) > 3:
        guard += 1
        if guard > 10000:
            raise RuntimeError("ear clipping failed to progress")
        clipped = False
        for k in range(len(idx)):
            i_prev, i_cur, i_next = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = profile[i_prev], profile[i_cur], profile[i_next]
            if _cross(a, b, c) <= 1e-12:
                continue  # reflex or degenerate: not an ear tip
            if any(
                _point_in_triangle(profile[j], a, b, c)
                for j in idx
                if j not in (i_prev, i_cur, i_next)
            ):
                continue
            triangles.append((i_prev, i_cur, i_next))
            del idx[k]
            clipped = True
            break
        if not clipped:
            raise RuntimeError("no ear found; profile may not be simple")
    triangles.append((idx[0], idx[1], idx[2]))
    return triangles


# --------------------------------------------------------------------------
# Extrusion + binary STL writing / reading
# --------------------------------------------------------------------------

Vec3 = tuple[float, float, float]


def extrude(profile, thickness: float) -> list[tuple[Vec3, Vec3, Vec3]]:
    """Extrude a CCW 2D profile from z=0 to z=thickness. Outward winding."""
    top = [(x, y, thickness) for x, y in profile]
    bottom = [(x, y, 0.0) for x, y in profile]
    tris: list[tuple[Vec3, Vec3, Vec3]] = []
    for i, j, k in triangulate(profile):
        tris.append((top[i], top[j], top[k]))          # top, +Z
        tris.append((bottom[i], bottom[k], bottom[j]))  # bottom, -Z
    n = len(profile)
    for i in range(n):
        j = (i + 1) % n
        tris.append((bottom[i], bottom[j], top[j]))    # side quad
        tris.append((bottom[i], top[j], top[i]))
    return tris


def _normal(a: Vec3, b: Vec3, c: Vec3) -> Vec3:
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    if length == 0.0:
        return (0.0, 0.0, 0.0)
    return (nx / length, ny / length, nz / length)


def write_binary_stl(path: Path, tris) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = b"Engineering Simulation Platform sample: polymer tensile specimen (mm)"
    header = header.ljust(80, b"\0")[:80]
    with path.open("wb") as fh:
        fh.write(header)
        fh.write(struct.pack("<I", len(tris)))
        for a, b, c in tris:
            fh.write(struct.pack("<3f", *_normal(a, b, c)))
            for v in (a, b, c):
                fh.write(struct.pack("<3f", *v))
            fh.write(struct.pack("<H", 0))


def read_binary_stl(path: Path):
    data = path.read_bytes()
    if len(data) < 84:
        raise ValueError("STL too short")
    (count,) = struct.unpack_from("<I", data, 80)
    expected = 84 + 50 * count
    if len(data) != expected:
        raise ValueError(f"STL size {len(data)} != expected {expected}")
    tris = []
    offset = 84
    for _ in range(count):
        vals = struct.unpack_from("<12fH", data, offset)
        offset += 50
        tris.append((tuple(vals[3:6]), tuple(vals[6:9]), tuple(vals[9:12])))
    return tris


def mesh_stats(tris) -> dict:
    xs = [v[0] for t in tris for v in t]
    ys = [v[1] for t in tris for v in t]
    zs = [v[2] for t in tris for v in t]
    volume6 = 0.0
    area = 0.0
    edges: Counter = Counter()
    for a, b, c in tris:
        volume6 += (
            a[0] * (b[1] * c[2] - c[1] * b[2])
            - a[1] * (b[0] * c[2] - c[0] * b[2])
            + a[2] * (b[0] * c[1] - c[0] * b[1])
        )
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        cx, cy, cz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        area += 0.5 * math.sqrt(cx * cx + cy * cy + cz * cz)
        for p, q in ((a, b), (b, c), (c, a)):
            edges[tuple(sorted((p, q)))] += 1
    watertight = all(n == 2 for n in edges.values())
    return {
        "triangle_count": len(tris),
        "bbox_min": (min(xs), min(ys), min(zs)),
        "bbox_max": (max(xs), max(ys), max(zs)),
        "bbox_size": (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)),
        "surface_area_mm2": area,
        "signed_volume_mm3": volume6 / 6.0,
        "watertight": watertight,
    }


# --------------------------------------------------------------------------
# Environment CSV and material JSON
# --------------------------------------------------------------------------

def write_environment_csv(path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    start = datetime(2026, 1, 5, 0, 0, 0)
    rows = 48
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(["timestamp", "temperature", "temperature_unit", "relative_humidity", "humidity_unit"])
        for h in range(rows):
            ts = start + timedelta(hours=h)
            # Gentle diurnal lab cycle: warmest mid-afternoon, driest then too.
            phase = 2.0 * math.pi * ((h % 24) - 9) / 24.0
            temp = 22.0 + 1.3 * math.sin(phase) + 0.2 * math.sin(h / 5.0)
            rh = 47.0 - 5.0 * math.sin(phase) + 1.5 * math.cos(h / 7.0)
            writer.writerow([
                ts.isoformat() + "Z",
                f"{temp:.2f}", "C",
                f"{rh:.1f}", "percent",
            ])
    return rows


MATERIALS = {
    "epoxy_sample.json": {
        "name": "Epoxy (sample)",
        "category": "epoxy",
        "source": "Illustrative example values for demonstration only - "
                  "not measured data and not for design use.",
        "properties": {
            "density": {"value": 1150, "unit": "kg/m3",
                        "note": "typical cured epoxy, illustrative"},
            "youngs_modulus": {"value": 3.0, "unit": "GPa",
                               "note": "room temperature, illustrative"},
            "poissons_ratio": {"value": 0.35, "unit": "-",
                               "note": "dimensionless, illustrative"},
            "thermal_expansion_coefficient": {"value": 6.0e-05, "unit": "1/K",
                                              "note": "below Tg, illustrative"},
            "glass_transition_temperature": {"value": 80, "unit": "degC",
                                             "note": "illustrative"},
        },
    },
    "silicone_sample.json": {
        "name": "Silicone rubber (sample)",
        "category": "silicone",
        "source": "Illustrative example values for demonstration only - "
                  "not measured data and not for design use.",
        "properties": {
            "density": {"value": 1100, "unit": "kg/m3",
                        "note": "typical silicone rubber, illustrative"},
            "youngs_modulus": {"value": 2.0, "unit": "MPa",
                               "note": "soft elastomer, illustrative; "
                                       "strongly strain-dependent in reality"},
            "poissons_ratio": {"value": 0.49, "unit": "-",
                               "note": "nearly incompressible, illustrative"},
            "thermal_expansion_coefficient": {"value": 2.5e-04, "unit": "1/K",
                                              "note": "illustrative"},
        },
    },
}


def write_materials() -> list[Path]:
    written = []
    for filename, payload in MATERIALS.items():
        path = SAMPLE / "materials" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        written.append(path)
    return written


# --------------------------------------------------------------------------

def main() -> None:
    profile = dogbone_profile()
    tris = extrude(profile, THICKNESS_MM)
    stl_path = SAMPLE / "cad" / "polymer_tensile_specimen.stl"
    write_binary_stl(stl_path, tris)

    # Parse back and verify: the shipped file, not just the in-memory mesh.
    parsed = read_binary_stl(stl_path)
    stats = mesh_stats(parsed)
    assert stats["triangle_count"] == len(tris), "triangle count mismatch"
    assert stats["watertight"], "sample STL is not watertight/manifold"
    for got, want in zip(stats["bbox_size"],
                         (LENGTH_MM, 2 * GRIP_HALF_WIDTH_MM, THICKNESS_MM)):
        assert abs(got - want) < 1e-5, f"bbox {stats['bbox_size']} != expected"
    assert stats["signed_volume_mm3"] > 0, "signed volume should be positive"

    print(f"STL: {stl_path.relative_to(ROOT)}")
    print(f"  profile points : {len(profile)}")
    print(f"  triangles      : {stats['triangle_count']}")
    print(f"  bbox min (mm)  : {stats['bbox_min']}")
    print(f"  bbox max (mm)  : {stats['bbox_max']}")
    print(f"  bbox size (mm) : {stats['bbox_size']}")
    print(f"  surface area   : {stats['surface_area_mm2']:.2f} mm^2")
    print(f"  signed volume  : {stats['signed_volume_mm3']:.2f} mm^3")
    print(f"  watertight     : {stats['watertight']}")

    csv_path = SAMPLE / "environment" / "lab_environment_sample.csv"
    n = write_environment_csv(csv_path)
    print(f"CSV: {csv_path.relative_to(ROOT)} ({n} hourly rows)")

    for path in write_materials():
        print(f"JSON: {path.relative_to(ROOT)}")

    print("Sample data generated and verified.")


if __name__ == "__main__":
    main()
