"""FastAPI application factory.

Run:  uvicorn backend.main:app --reload --port 8000
Config: ESP_DATA_DIR, ESP_DATABASE_URL (see backend/config.py).
Tables are created with SQLAlchemy create_all on startup; Alembic
migrations are deferred beyond v0.1.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from . import __version__
from .config import Settings, resolve_frontend_dir, seed_defaults_enabled
from .models import Base
from .routers import (analysis, environment, geometry, materials,
                      projects, propellant)
from .services.seed import seed_defaults as _seed_defaults

SERVICE_NAME = "engineering-simulation-platform"


def create_app(data_dir=None, database_url=None, seed_defaults=None) -> FastAPI:
    settings = Settings.resolve(data_dir=data_dir, database_url=database_url)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    connect_args = ({"check_same_thread": False}
                    if settings.database_url.startswith("sqlite") else {})
    engine = create_engine(settings.database_url, connect_args=connect_args)
    Base.metadata.create_all(engine)

    app = FastAPI(title="Engineering Simulation Platform API", version=__version__)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = sessionmaker(bind=engine, autoflush=False,
                                             expire_on_commit=False)

    # Seed the HTPB/AP propellant preset + default grain project
    # (idempotent by name; ESP_SEED_DEFAULTS=0 disables, tests pass
    # seed_defaults=False explicitly).
    if seed_defaults is None:
        seed_defaults = seed_defaults_enabled()
    if seed_defaults:
        app.state.seed_result = _seed_defaults(
            app.state.session_factory, settings.data_dir)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException):
        detail = exc.detail
        message = detail if isinstance(detail, str) else (
            detail.get("message", "request failed") if isinstance(detail, dict)
            else "request failed")
        return JSONResponse(status_code=exc.status_code, content={
            "error": {"status_code": exc.status_code, "message": message,
                      "detail": detail}})

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        errors = [{"field": ".".join(str(p) for p in e["loc"]),
                   "message": e["msg"]} for e in exc.errors()]
        return JSONResponse(status_code=422, content={
            "error": {"status_code": 422, "message": "validation failed",
                      "detail": errors}})

    @app.get("/health")
    @app.get("/api/health")
    def health():
        return {"status": "ok", "service": SERVICE_NAME, "version": __version__}

    for module in (projects, geometry, materials, environment, analysis,
                   propellant):
        app.include_router(module.router, prefix="/api")

    # Serve the built frontend same-origin when it exists (packaged exe,
    # or after `npm run build`). Guarded: with no dist/ the backend stays
    # API-only for the Vite dev workflow. Registered last so /api, /health
    # and /docs always win over the SPA fallback.
    frontend_dir = resolve_frontend_dir()
    app.state.frontend_dir = frontend_dir
    if frontend_dir is not None:
        assets_dir = frontend_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        index_file = frontend_dir / "index.html"

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa_fallback(full_path: str):
            # Real files shipped in dist/ (favicon etc.) are served as-is;
            # everything else is a client-side route -> index.html.
            # Path traversal is impossible: the resolved target must stay
            # inside frontend_dir.
            is_api = full_path == "api" or full_path.startswith("api/")
            if full_path and not is_api:
                target = (frontend_dir / full_path).resolve()
                if target.is_file() and target.is_relative_to(frontend_dir):
                    return FileResponse(target)
            if is_api:
                raise HTTPException(status_code=404, detail="not found")
            return FileResponse(index_file)

    return app


def __getattr__(name):  # lazy module-level app: no data dir created on import
    if name == "app":
        return create_app()
    raise AttributeError(name)
