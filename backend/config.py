"""Runtime configuration via environment variables.

ESP_DATA_DIR      Directory for the SQLite DB and uploaded originals.
                  Default: <repo root>/data (the packaged launcher sets
                  this to a per-user data directory instead).
ESP_DATABASE_URL  SQLAlchemy URL. Default: sqlite:///<data dir>/esp.db
ESP_FRONTEND_DIR  Directory with the built frontend (index.html + assets).
                  Default: auto-detected (PyInstaller bundle, then
                  <repo root>/apps/web/dist). If none exists the backend
                  runs API-only, exactly as in development.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB
APP_DIR_NAME = "EngineeringSimulationPlatform"


def default_user_data_dir() -> Path:
    """Per-user data directory for the packaged (frozen) application.

    Windows: %LOCALAPPDATA%\\EngineeringSimulationPlatform
    macOS:   ~/Library/Application Support/EngineeringSimulationPlatform
    Linux:   $XDG_DATA_HOME/engineering-simulation-platform
             (default ~/.local/share/engineering-simulation-platform)
    """
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / APP_DIR_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "engineering-simulation-platform"


def resolve_frontend_dir() -> Path | None:
    """Locate the built frontend, or None for API-only (dev) mode."""
    candidates: list[Path] = []
    env = os.environ.get("ESP_FRONTEND_DIR")
    if env:  # explicit override is authoritative (also forces API-only
        # mode when it points at a folder without index.html)
        only = Path(env).expanduser()
        return only.resolve() if (only / "index.html").is_file() else None
    bundle = getattr(sys, "_MEIPASS", None)  # PyInstaller onefile extraction dir
    if bundle:
        candidates.append(Path(bundle) / "frontend_dist")
    candidates.append(REPO_ROOT / "apps" / "web" / "dist")
    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate.resolve()
    return None


def resolve_sample_data_dir() -> Path | None:
    """Locate the shipped sample_data/ (material presets, default grain).

    PyInstaller bundle first (the spec ships sample_data/ at the bundle
    root), then the repo checkout. None if neither exists - seeding then
    skips quietly instead of failing startup.
    """
    bundle = getattr(sys, "_MEIPASS", None)
    candidates = ([Path(bundle) / "sample_data"] if bundle else []) + [
        REPO_ROOT / "sample_data"]
    for candidate in candidates:
        if candidate.is_dir():
            return candidate.resolve()
    return None


def seed_defaults_enabled() -> bool:
    """ESP_SEED_DEFAULTS: seed the HTPB/AP material + default grain
    project on startup unless set to 0/false/no/off."""
    return os.environ.get("ESP_SEED_DEFAULTS", "1").strip().lower() \
        not in {"0", "false", "no", "off"}


@dataclass
class Settings:
    data_dir: Path
    database_url: str

    @classmethod
    def resolve(cls, data_dir=None, database_url=None) -> "Settings":
        raw_dir = data_dir or os.environ.get("ESP_DATA_DIR")
        if raw_dir:
            path = Path(raw_dir).expanduser()
            if not path.is_absolute():
                path = (Path.cwd() / path).resolve()
        else:
            path = REPO_ROOT / "data"
        url = database_url or os.environ.get("ESP_DATABASE_URL")
        if not url:
            url = f"sqlite:///{path / 'esp.db'}"
        return cls(data_dir=path, database_url=url)
