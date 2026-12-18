import hashlib

import pytest

from conftest import STEP_SAMPLE, ascii_stl, binary_stl, box_triangles


def upload(client, project_id, data, filename="box.stl", unit="mm"):
    form = {} if unit is None else {"unit": unit}
    return client.post(f"/api/projects/{project_id}/geometry",
                       files={"file": (filename, data)}, data=form)


def test_health(client):
    for path in ("/health", "/api/health"):
        r = client.get(path)
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok" and body["service"] and body["version"]


def test_project_crud(client, project):
    pid = project["id"]
    assert project["schema_version"] and project["created_at"]
    assert client.get("/api/projects").json()[0]["id"] == pid
    r = client.patch(f"/api/projects/{pid}", json={"name": "Renamed"})
    assert r.json()["name"] == "Renamed"
    assert client.delete(f"/api/projects/{pid}").status_code == 204
    assert client.get(f"/api/projects/{pid}").status_code == 404


def test_ascii_stl_closed_box(client, project):
    data = ascii_stl(box_triangles())
    r = upload(client, project["id"], data, unit="cm")
    assert r.status_code == 201, r.text
    g = r.json()
    assert g["triangle_count"] == 12
    assert g["watertight"] is True
    assert g["degenerate_triangle_count"] == 0
    assert g["bbox"]["size"] == [10.0, 20.0, 30.0]
    assert g["bbox"]["size_mm"] == [100.0, 200.0, 300.0]
    assert g["sha256"] == hashlib.sha256(data).hexdigest()
    # original bytes downloadable for the viewer
    dl = client.get(f"/api/geometry/{g['id']}/file")
    assert dl.status_code == 200 and dl.content == data
    assert client.get(f"/api/projects/{project['id']}/geometry").json()[0]["id"] == g["id"]
    assert client.delete(f"/api/geometry/{g['id']}").status_code == 204
    assert client.get(f"/api/geometry/{g['id']}").status_code == 404


def test_binary_stl(client, project):
    r = upload(client, project["id"], binary_stl(box_triangles(1, 2, 3)), unit="in")
    assert r.status_code == 201, r.text
    g = r.json()
    assert g["metadata"]["encoding"] == "binary"
    assert g["triangle_count"] == 12 and g["watertight"] is True
    assert g["bbox"]["size_mm"] == pytest.approx([25.4, 50.8, 76.2])


def test_stl_degenerate_and_open(client, project):
    tris = box_triangles() + [((0, 0, 0), (0, 0, 0), (1, 1, 1))]
    r = upload(client, project["id"], ascii_stl(tris))
    assert r.status_code == 201
    assert r.json()["degenerate_triangle_count"] == 1
    assert r.json()["warnings"]


def test_geometry_rejections(client, project):
    pid = project["id"]
    assert upload(client, pid, ascii_stl(box_triangles()), unit=None).status_code == 422
    assert upload(client, pid, ascii_stl(box_triangles()), unit="furlong").status_code == 422
    assert upload(client, pid, b"not an stl at all").status_code == 422
    assert upload(client, pid, ascii_stl([])).status_code == 422
    assert upload(client, pid, b"{}", filename="part.obj").status_code == 422
    assert client.get(f"/api/projects/{pid}/geometry").json() == []


def test_step_parse_and_reject(client, project):
    pid = project["id"]
    r = upload(client, pid, STEP_SAMPLE, filename="bracket.step")
    assert r.status_code == 201, r.text
    g = r.json()
    assert g["file_format"] == "step"
    assert g["preview_status"] == "not_generated"
    assert g["metadata"]["header"]["file_schema"] == ["AP214IS"]
    assert "bracket.step" in g["metadata"]["header"]["file_name"]
    types = {e["type"]: e["count"] for e in g["metadata"]["entity_types"]}
    assert types["CARTESIAN_POINT"] == 2
    assert g["bbox"]["size"] == [10.0, 20.0, 30.0]
    assert any("not generated" in w for w in g["warnings"])
    assert upload(client, pid, b"STEP without header", filename="x.stp").status_code == 422


def test_duplicate_and_export_checksums(client, project):
    pid = project["id"]
    data = ascii_stl(box_triangles())
    g = upload(client, pid, data).json()
    env = (b"timestamp,temperature,temperature_unit,relative_humidity,humidity_unit\n"
           b"2026-01-01T00:00:00Z,20,C,50,percent\n")
    e = client.post(f"/api/projects/{pid}/environment",
                    files={"file": ("env.csv", env)}).json()

    dup = client.post(f"/api/projects/{pid}/duplicate")
    assert dup.status_code == 201
    dup_id = dup.json()["id"]
    assert dup.json()["name"].endswith("(copy)")
    assert len(client.get(f"/api/projects/{dup_id}/geometry").json()) == 1

    manifest = client.get(f"/api/projects/{pid}/export").json()
    assert manifest["schema_version"] and manifest["exported_at"]
    assert manifest["project"]["id"] == pid
    assert manifest["geometries"][0]["id"] == g["id"]
    assert manifest["environment_datasets"][0]["id"] == e["id"]
    checksums = {c["id"]: c["sha256"] for c in manifest["file_checksums"]}
    assert checksums[g["id"]] == hashlib.sha256(data).hexdigest()
    assert checksums[e["id"]] == hashlib.sha256(env).hexdigest()
