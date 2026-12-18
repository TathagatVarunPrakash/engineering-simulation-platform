"""Packaged-app serving: built frontend same-origin, API untouched.

With ESP_FRONTEND_DIR pointing at a dist/ folder the backend must serve
index.html at /, real asset files as-is, SPA fallback for client routes,
and still answer /health and /api/* (404 JSON for unknown API paths,
never index.html). Without a dist/ it stays API-only.
"""
from fastapi.testclient import TestClient

from backend.main import create_app


def _client(tmp_path, monkeypatch, with_frontend=True):
    if with_frontend:
        dist = tmp_path / "dist"
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text("<html>ESP-UI</html>", encoding="utf-8")
        (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
        monkeypatch.setenv("ESP_FRONTEND_DIR", str(dist))
    else:
        monkeypatch.setenv("ESP_FRONTEND_DIR", str(tmp_path / "missing"))
    return TestClient(create_app(data_dir=str(tmp_path / "data")))


def test_frontend_served_same_origin(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    assert "ESP-UI" in client.get("/").text
    assert "ESP-UI" in client.get("/projects/123").text  # SPA fallback
    assert client.get("/assets/app.js").status_code == 200
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/projects").status_code == 200
    unknown_api = client.get("/api/does-not-exist")
    assert unknown_api.status_code == 404
    assert "ESP-UI" not in unknown_api.text


def test_api_only_without_frontend(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch, with_frontend=False)
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 404
