"""HTPB/AP propellant preset, default-grain seeding, ballistics math."""
import math

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.services.propellant import (DEFAULT_BURNING_AREA_M2,
                                         burn_rate_mm_s,
                                         equilibrium_pressure_pa,
                                         run_ballistics)
from backend.services.seed import MATERIAL_NAME, PROJECT_NAME


@pytest.fixture()
def seeded_client(tmp_path):
    app = create_app(data_dir=tmp_path / "data", seed_defaults=True)
    with TestClient(app) as c:
        yield c


def test_seeding_creates_material_project_assignment(seeded_client):
    materials = seeded_client.get("/api/materials").json()
    propellant = [m for m in materials if m["name"] == MATERIAL_NAME]
    assert len(propellant) == 1
    assert propellant[0]["category"] == "propellant"

    projects = seeded_client.get("/api/projects").json()
    default = [p for p in projects if p["name"] == PROJECT_NAME]
    assert len(default) == 1
    pid = default[0]["id"]

    geometry = seeded_client.get(f"/api/projects/{pid}/geometry").json()
    assert len(geometry) == 1
    grain = geometry[0]
    assert grain["filename"] == "Rocket_engine.step"  # original name kept
    assert grain["format"] == "step"
    assert grain["bbox"]["size_mm"] == pytest.approx(
        [103.28, 42.6, 42.91], abs=0.05)
    assert grain["metadata"]["seeded_default"] is True

    assignments = seeded_client.get(f"/api/projects/{pid}/assignments").json()
    assert len(assignments) == 1
    assert assignments[0]["geometry_id"] == grain["id"]
    assert assignments[0]["material_id"] == propellant[0]["id"]
    assert assignments[0]["body_name"] == "rocket engine (propellant)"


def test_seeding_idempotent_across_restarts(tmp_path):
    data_dir = tmp_path / "data"
    for _ in range(3):
        app = create_app(data_dir=data_dir, seed_defaults=True)
        with TestClient(app) as c:
            assert len([m for m in c.get("/api/materials").json()
                        if m["name"] == MATERIAL_NAME]) == 1
            projects = c.get("/api/projects").json()
            assert len([p for p in projects
                        if p["name"] == PROJECT_NAME]) == 1
            pid = projects[0]["id"]
            assert len(c.get(f"/api/projects/{pid}/geometry").json()) == 1
            assert len(c.get(f"/api/projects/{pid}/assignments").json()) == 1


def test_seeding_can_be_disabled(tmp_path):
    app = create_app(data_dir=tmp_path / "data", seed_defaults=False)
    with TestClient(app) as c:
        assert c.get("/api/materials").json() == []
        assert c.get("/api/projects").json() == []


def test_propellant_properties_present(seeded_client):
    material = [m for m in seeded_client.get("/api/materials").json()
                if m["name"] == MATERIAL_NAME][0]
    props = {p["name"]: p for p in material["properties"]}
    expected = {
        "density": (1715, "kg/m3"),
        "youngs_modulus": (5, "MPa"),
        "poissons_ratio": (0.49, "dimensionless"),
        "tensile_strength": (0.7, "MPa"),
        "elongation_at_break": (40, "%"),
        "glass_transition_temperature": (-66, "C"),
        "thermal_conductivity": (0.23, "W/mK"),
        "specific_heat": (1400, "J/kgK"),
        "burn_rate_coefficient_a": (5.06, "mm/s/MPa^n"),
        "burn_rate_exponent_n": (0.35, "dimensionless"),
        "reference_burn_rate": (10, "mm/s"),
        "characteristic_velocity": (1520, "m/s"),
        "specific_impulse": (245, "s"),
        "flame_temperature": (2600, "K"),
        "adiabatic_exponent_gamma": (1.25, "dimensionless"),
    }
    for name, (value, unit) in expected.items():
        assert name in props, name
        assert props[name]["value"] == pytest.approx(value), name
        assert props[name]["unit"] == unit, name
        assert props[name]["notes"], name  # ranges/caveats documented
    assert "literature" in material["source"].lower()


def test_burn_rate_anchor_and_temperature():
    # Anchored to ~10 mm/s at 7 MPa, 20 C (ISRO HTPB reference).
    assert burn_rate_mm_s(7.0, 20.0) == pytest.approx(10.0, rel=0.01)
    # Hotter grain burns faster; colder slower (sigma = 0.2%/C).
    assert burn_rate_mm_s(7.0, 50.0) > burn_rate_mm_s(7.0, 20.0)
    assert burn_rate_mm_s(7.0, -20.0) < burn_rate_mm_s(7.0, 20.0)
    ratio = burn_rate_mm_s(7.0, 50.0) / burn_rate_mm_s(7.0, 20.0)
    assert ratio == pytest.approx(math.exp(0.002 * 30), rel=1e-9)
    # Saint-Robert pressure scaling.
    assert burn_rate_mm_s(14.0) / burn_rate_mm_s(7.0) == \
        pytest.approx(2 ** 0.35, rel=1e-9)


def test_default_burning_area_is_editable_placeholder():
    # Not derived from the model geometry: a labelled user input.
    assert DEFAULT_BURNING_AREA_M2 == 0.01


def test_equilibrium_pressure_round_trip():
    """At the equilibrium pressure, generation == discharge, and
    solving back for throat area returns the original throat."""
    ab, at = 0.03204, math.pi / 4 * 0.02**2
    pc_pa = equilibrium_pressure_pa(ab, at, 20.0)
    r_m_s = burn_rate_mm_s(pc_pa / 1e6, 20.0) / 1000
    generation = 1715 * ab * r_m_s
    discharge = pc_pa * at / 1520
    assert generation == pytest.approx(discharge, rel=1e-9)
    # Inverse: At = rho*c**Ab*r(Pc)/Pc recovers the throat area.
    assert 1715 * 1520 * ab * r_m_s / pc_pa == pytest.approx(at, rel=1e-9)


def test_ballistics_endpoint_defaults(seeded_client):
    r = seeded_client.post("/api/propellant/ballistics",
                           json={"pressure_mpa": 7.0})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["burn_rate_mm_s"] == pytest.approx(10.0, rel=0.01)
    assert body["mass_generation_rate_kg_s"] == pytest.approx(
        1715 * DEFAULT_BURNING_AREA_M2 * 0.01, rel=0.01)
    assert body["burn_time_s"] == pytest.approx(1.0, rel=0.01)  # 10 mm web
    assert body["equilibrium_pressure_mpa"] is None
    assert body["thrust_n"] is None
    assert body["formulas"] and body["assumptions"]


def test_ballistics_endpoint_equilibrium_and_thrust(seeded_client):
    at = math.pi / 4 * 0.02**2
    r = seeded_client.post("/api/propellant/ballistics",
                           json={"throat_area_m2": at})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["equilibrium_pressure_mpa"] == pytest.approx(
        body["operating_pressure_mpa"])
    assert body["thrust_n"] == pytest.approx(
        1.5 * body["operating_pressure_mpa"] * 1e6 * at, rel=1e-9)
    assert body["kn_ratio"] == pytest.approx(
        DEFAULT_BURNING_AREA_M2 / at, rel=1e-9)


def test_ballistics_uses_material_properties(seeded_client):
    material = [m for m in seeded_client.get("/api/materials").json()
                if m["name"] == MATERIAL_NAME][0]
    r = seeded_client.post("/api/propellant/ballistics", json={
        "pressure_mpa": 7.0, "material_id": material["id"]})
    assert r.status_code == 200, r.text
    assert r.json()["properties_used"]["density_kg_m3"] == 1715
    assert r.json()["burn_rate_mm_s"] == pytest.approx(10.0, rel=0.01)


def test_ballistics_validation(seeded_client):
    assert seeded_client.post("/api/propellant/ballistics",
                              json={}).status_code == 422
    assert seeded_client.post(
        "/api/propellant/ballistics",
        json={"pressure_mpa": -1}).status_code == 422
    assert seeded_client.post(
        "/api/propellant/ballistics",
        json={"pressure_mpa": 7.0,
              "material_id": "missing"}).status_code == 404


def test_run_ballistics_rejects_bad_inputs():
    with pytest.raises(ValueError):
        run_ballistics()
    with pytest.raises(ValueError):
        run_ballistics(pressure_mpa=7.0, burning_area_m2=0)
