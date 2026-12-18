import struct
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.main import create_app  # noqa: E402


@pytest.fixture()
def client(tmp_path):
    # Seeding off: these tests assume an empty database.
    # Seeded defaults are covered in test_propellant.py.
    app = create_app(data_dir=tmp_path / "data", seed_defaults=False)
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def project(client):
    r = client.post("/api/projects", json={"name": "Bracket study",
                                           "description": "silicone part"})
    assert r.status_code == 201
    return r.json()


def box_triangles(sx=10.0, sy=20.0, sz=30.0):
    """12 outward triangles of an axis-aligned box from origin."""
    v = [(0, 0, 0), (sx, 0, 0), (sx, sy, 0), (0, sy, 0),
         (0, 0, sz), (sx, 0, sz), (sx, sy, sz), (0, sy, sz)]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
    tris = []
    for a, b, c, d in quads:
        tris.append((v[a], v[b], v[c]))
        tris.append((v[a], v[c], v[d]))
    return tris


def ascii_stl(triangles):
    lines = ["solid box"]
    for tri in triangles:
        lines.append(" facet normal 0 0 0")
        lines.append("  outer loop")
        for p in tri:
            lines.append(f"   vertex {p[0]} {p[1]} {p[2]}")
        lines.append("  endloop")
        lines.append(" endfacet")
    lines.append("endsolid box")
    return ("\n".join(lines) + "\n").encode()


def binary_stl(triangles):
    out = [b"\0" * 80, struct.pack("<I", len(triangles))]
    for tri in triangles:
        flat = [c for p in tri for c in p]
        out.append(struct.pack("<12fH", 0, 0, 0, *flat, 0))
    return b"".join(out)


STEP_SAMPLE = b"""ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('demo'),'2;1');
FILE_NAME('bracket.step','2026-12-18T00:00:00',(''),(''),'','','');
FILE_SCHEMA(('AP214IS'));
ENDSEC;
DATA;
#1=CARTESIAN_POINT('',(0.0,0.0,0.0));
#2=CARTESIAN_POINT('',(10.0,20.0,30.0));
#3=DIRECTION('',(1.0,0.0,0.0));
#4=PLANE('',#1,#3);
ENDSEC;
END-ISO-10303-21;
"""
