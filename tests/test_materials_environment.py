from conftest import ascii_stl, box_triangles

SILICONE = {
    "name": "Silicone rubber (example)", "category": "silicone",
    "description": "benign elastomer", "source": "datasheet",
    "properties": [
        {"name": "density", "value": 1100, "unit": "kg/m3", "source": "datasheet"},
        {"name": "youngs_modulus", "value": 2.0, "unit": "MPa",
         "test_method": "tensile", "temperature_c": 23, "uncertainty": 0.2},
        {"name": "poisson_ratio", "value": 0.49, "unit": "dimensionless"},
    ],
}


def test_material_versioning_old_preserved(client):
    r = client.post("/api/materials", json=SILICONE)
    assert r.status_code == 201, r.text
    mat = r.json()
    assert mat["latest_version"]["version_number"] == 1

    v2 = client.post(f"/api/materials/{mat['id']}/versions", json={
        "properties": [{"name": "youngs_modulus", "value": 2.5, "unit": "MPa"}],
        "change_note": "new batch measurement"})
    assert v2.status_code == 201
    assert v2.json()["version_number"] == 2

    versions = client.get(f"/api/materials/{mat['id']}/versions").json()
    assert [v["version_number"] for v in versions] == [1, 2]
    old = client.get(f"/api/materials/{mat['id']}/versions/1").json()
    assert old["properties"][0]["name"] == "density"  # v1 untouched
    by_id = client.get(f"/api/materials/{mat['id']}/versions/{v2.json()['id']}").json()
    assert by_id["version_number"] == 2
    assert client.get(f"/api/materials/{mat['id']}").json()["version_count"] == 2


def test_material_unit_validation(client):
    def attempt(prop):
        body = {**SILICONE, "properties": [prop]}
        return client.post("/api/materials", json=body).status_code

    assert attempt({"name": "density", "value": 1100}) == 422            # bare / missing unit
    assert attempt({"name": "density", "value": 1100, "unit": ""}) == 422
    assert attempt({"name": "density", "value": 1100, "unit": "furlongs"}) == 422
    assert attempt({"name": "density", "value": 1100, "unit": "MPa"}) == 422  # wrong dimension
    assert attempt({"name": "density", "value": -5, "unit": "kg/m3"}) == 422
    assert attempt({"name": "youngs_modulus", "value": -1, "unit": "MPa"}) == 422
    assert client.post("/api/materials",
                       json={**SILICONE, "category": "unknown"}).status_code == 422


def test_assignment_flow(client, project):
    pid = project["id"]
    g = client.post(f"/api/projects/{pid}/geometry",
                    files={"file": ("box.stl", ascii_stl(box_triangles()))},
                    data={"unit": "mm"}).json()
    mat = client.post("/api/materials", json=SILICONE).json()
    client.post(f"/api/materials/{mat['id']}/versions", json={
        "properties": [{"name": "density", "value": 1150, "unit": "kg/m3"}]})

    r = client.post(f"/api/projects/{pid}/assignments", json={
        "geometry_id": g["id"], "material_id": mat["id"], "body_name": "seal"})
    assert r.status_code == 201, r.text
    assignment = r.json()
    # defaults to latest version (v2)
    latest = client.get(f"/api/materials/{mat['id']}").json()["latest_version"]
    assert assignment["material_version_id"] == latest["id"]
    assert len(client.get(f"/api/projects/{pid}/assignments").json()) == 1

    # geometry from another project is rejected
    other = client.post("/api/projects", json={"name": "Other"}).json()
    bad = client.post(f"/api/projects/{other['id']}/assignments", json={
        "geometry_id": g["id"], "material_id": mat["id"]})
    assert bad.status_code == 422

    assert client.delete(
        f"/api/projects/{pid}/assignments/{assignment['id']}").status_code == 204


GOOD_CSV = (b"timestamp,temperature,temperature_unit,relative_humidity,humidity_unit,pressure,pressure_unit\n"
            b"2026-01-01T00:00:00Z,20,C,40,percent,101.325,kPa\n"
            b"2026-01-01T01:00:00Z,68,F,50,%,101.0,kPa\n"
            b"2026-01-01T02:00:00Z,295.15,K,60,percent,100.9,kPa\n")


def test_environment_valid_summary_and_raw(client, project):
    pid = project["id"]
    r = client.post(f"/api/projects/{pid}/environment",
                    files={"file": ("env.csv", GOOD_CSV)})
    assert r.status_code == 201, r.text
    ds = r.json()
    s = ds["summary"]
    assert s["count"] == 3
    assert abs(s["temperature_c"]["mean"] - 20.6667) < 0.01  # 20, 20, 22 C
    assert s["relative_humidity_percent"]["mean"] == 50.0
    assert s["start"].startswith("2026-01-01T00:00:00")
    raw = client.get(f"/api/environment/{ds['id']}/raw")
    assert raw.status_code == 200 and raw.content == GOOD_CSV
    assert client.get(f"/api/environment/{ds['id']}").json()["id"] == ds["id"]


def test_environment_rejections_store_nothing(client, project):
    pid = project["id"]
    header = b"timestamp,temperature,temperature_unit,relative_humidity,humidity_unit\n"
    cases = [
        header + b"2026-01-01T00:00:00Z,20,C,101,percent\n",                    # RH > 100
        header + b"2026-01-01T00:00:00Z,20,C,-1,percent\n",                     # RH < 0
        header + (b"2026-01-01T00:00:00Z,20,C,50,percent\n"
                  b"2026-01-01T00:00:00Z,21,C,50,percent\n"),                   # duplicate ts
        header + b"2026-01-01T00:00:00Z,20,Rankine,50,percent\n",               # bad temp unit
        header + b"2026-01-01T00:00:00Z,20,C,50,fraction\n",                    # bad RH unit
        header + b"not-a-time,20,C,50,percent\n",                               # bad timestamp
        header + b"2026-01-01T00:00:00Z,,C,50,percent\n",                       # missing value
    ]
    for data in cases:
        r = client.post(f"/api/projects/{pid}/environment",
                        files={"file": ("env.csv", data)})
        assert r.status_code == 422, data
        assert r.json()["error"]["detail"]["errors"]
    assert client.get(f"/api/projects/{pid}/environment").json() == []
