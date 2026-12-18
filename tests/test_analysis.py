import math

NORMAL = {"variables": [{"name": "modulus", "unit": "MPa",
                         "distribution": "normal",
                         "params": {"mean": 10.0, "std": 2.0}}],
          "operation": "identity", "n_samples": 50000, "seed": 42}


def test_monte_carlo_seeded_reproducible_and_accurate(client):
    r1 = client.post("/api/uncertainty/run", json=NORMAL)
    r2 = client.post("/api/uncertainty/run", json=NORMAL)
    assert r1.status_code == 200, r1.text
    a, b = r1.json(), r2.json()
    assert a["mean"] == b["mean"] and a["quantiles"] == b["quantiles"]
    assert abs(a["mean"] - 10.0) < 0.05          # analytical mean, ~5 SE margin
    assert abs(a["std"] - 2.0) < 0.05
    assert a["seed"] == 42 and a["n_samples"] == 50000
    assert a["ci95_mean"]["low"] < a["mean"] < a["ci95_mean"]["high"]
    assert len(a["histogram"]["counts"]) == 30
    assert sum(a["histogram"]["counts"]) == 50000
    assert a["convergence"][-1]["n"] == 50000
    assert abs(a["convergence"][-1]["running_mean"] - a["mean"]) < 1e-9
    assert a["provenance"]["software_version"] and a["provenance"]["method"]


def test_monte_carlo_sum_and_stored_run(client, project):
    body = {"variables": [
                {"name": "a", "unit": "mm", "distribution": "uniform",
                 "params": {"low": 0, "high": 2}},
                {"name": "b", "unit": "mm", "distribution": "lognormal",
                 "params": {"mu": 0.0, "sigma": 0.1}}],
            "operation": "sum", "n_samples": 20000, "seed": 7,
            "project_id": project["id"]}
    r = client.post("/api/uncertainty/run", json=body)
    assert r.status_code == 200, r.text
    expected = 1.0 + math.exp(0.005)  # E[U(0,2)] + E[lognormal]
    assert abs(r.json()["mean"] - expected) < 0.05
    assert r.json()["run_id"]
    runs = client.get(f"/api/projects/{project['id']}/runs").json()
    assert len(runs) == 1 and runs[0]["run_type"] == "uncertainty"
    assert runs[0]["inputs"]["seed"] == 7
    assert len(client.get("/api/uncertainty/runs").json()) == 1


def test_monte_carlo_invalid_params(client):
    def attempt(**overrides):
        body = {**NORMAL, **overrides}
        return client.post("/api/uncertainty/run", json=body).status_code

    bad_std = {"variables": [{"name": "x", "unit": "MPa", "distribution": "normal",
                              "params": {"mean": 1, "std": 0}}]}
    bad_uniform = {"variables": [{"name": "x", "unit": "mm", "distribution": "uniform",
                                  "params": {"low": 2, "high": 2}}]}
    bad_logn = {"variables": [{"name": "x", "unit": "mm", "distribution": "lognormal",
                               "params": {"mu": 0, "sigma": -1}}]}
    bad_dist = {"variables": [{"name": "x", "unit": "mm", "distribution": "cauchy",
                               "params": {}}]}
    bad_unit = {"variables": [{"name": "x", "unit": "furlongs",
                               "distribution": "normal",
                               "params": {"mean": 1, "std": 1}}]}
    for overrides in (bad_std, bad_uniform, bad_logn, bad_dist, bad_unit):
        assert attempt(**overrides) == 422
    assert attempt(n_samples=10) == 422
    assert attempt(n_samples=200001) == 422
    no_seed = {k: v for k, v in NORMAL.items() if k != "seed"}
    assert client.post("/api/uncertainty/run", json=no_seed).status_code == 422
    assert attempt(operation="eval") == 422


BAR = {"length_mm": 100.0, "area_mm2": 10.0, "youngs_modulus_mpa": 3000.0,
       "force_n": 100.0, "element_counts": [1, 2, 4, 8]}


def test_fem_prismatic_exact(client):
    r = client.post("/api/benchmark/bar", json=BAR)
    assert r.status_code == 200, r.text
    body = r.json()
    expected = 100.0 * 100.0 / (3000.0 * 10.0)  # F*L/(E*A)
    assert abs(body["analytical"]["tip_displacement_mm"] - expected) < 1e-12
    assert body["analytical"]["stress_mpa"] == 10.0  # F/A
    for mesh in body["meshes"]:
        assert abs(mesh["tip_displacement_mm"] - expected) < 1e-9
        assert mesh["relative_error"] < 1e-9


def test_fem_tapered_convergence(client, project):
    body = {**BAR, "area_end_mm2": 5.0,
            "element_counts": [1, 2, 4, 8, 16, 64],
            "project_id": project["id"]}
    r = client.post("/api/benchmark/bar", json=body)
    assert r.status_code == 200, r.text
    result = r.json()
    analytical = (100.0 * 100.0 / (3000.0 * (5.0 - 10.0))) * math.log(5.0 / 10.0)
    assert abs(result["analytical"]["tip_displacement_mm"] - analytical) < 1e-12
    errors = [m["error_vs_analytical"] for m in result["meshes"]]
    assert all(errors[i + 1] < errors[i] for i in range(len(errors) - 1)), errors
    assert result["meshes"][-1]["relative_error"] < 1e-3
    runs = client.get(f"/api/projects/{project['id']}/runs").json()
    assert len(runs) == 1 and runs[0]["run_type"] == "benchmark_bar"


def test_fem_invalid_inputs(client):
    for overrides in ({"length_mm": 0}, {"area_mm2": -1},
                      {"youngs_modulus_mpa": 0}, {"force_n": 0},
                      {"element_counts": []}, {"element_counts": [0]},
                      {"area_end_mm2": -5}):
        assert client.post("/api/benchmark/bar",
                           json={**BAR, **overrides}).status_code == 422
