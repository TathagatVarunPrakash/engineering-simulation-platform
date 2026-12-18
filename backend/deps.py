"""Shared FastAPI dependencies / helpers."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from .models import Project


def get_db(request: Request):
    session: Session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def get_data_dir(request: Request) -> Path:
    return request.app.state.settings.data_dir


def get_project_or_404(db: Session, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail=f"project '{project_id}' not found")
    return project


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_filename(name: str) -> str:
    base = Path(name or "upload").name
    return re.sub(r"[^A-Za-z0-9._-]", "_", base) or "upload"


def store_original(data_dir: Path, kind: str, record_id: str, filename: str, data: bytes) -> str:
    """Write the original upload under <data_dir>/files/<kind>/; return relative path."""
    rel = Path("files") / kind / f"{record_id}_{safe_filename(filename)}"
    dest = data_dir / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return str(rel)
