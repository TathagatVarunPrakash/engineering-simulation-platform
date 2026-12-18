"""Geometry upload (STL/STEP), listing, original-file download, delete."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import MAX_UPLOAD_BYTES
from ..deps import get_data_dir, get_db, get_project_or_404, sha256_hex, store_original
from ..models import Geometry, new_id
from ..schemas import GEOMETRY_UNITS
from ..serializers import geometry_dict
from ..services.geometry_parse import GeometryParseError, parse_step, parse_stl

router = APIRouter(tags=["geometry"])
ALLOWED_EXTENSIONS = {".stl": "stl", ".step": "step", ".stp": "step"}


@router.post("/projects/{project_id}/geometry", status_code=201)
async def upload_geometry(project_id: str, request: Request,
                          file: UploadFile = File(...),
                          unit: str = Form(...),  # required: missing unit -> 422
                          db: Session = Depends(get_db)):
    get_project_or_404(db, project_id)
    if unit not in GEOMETRY_UNITS:
        raise HTTPException(
            status_code=422,
            detail=f"unit is required and must be one of {sorted(GEOMETRY_UNITS)}, got '{unit}'")
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=f"unsupported geometry file type '{ext}'; accepted: .stl, .step, .stp")
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413,
                            detail=f"file exceeds the 50 MB upload limit ({len(data)} bytes)")
    if not data:
        raise HTTPException(status_code=422, detail="uploaded file is empty")
    fmt = ALLOWED_EXTENSIONS[ext]
    try:
        parsed = parse_stl(data, unit) if fmt == "stl" else parse_step(data, unit)
    except GeometryParseError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    gid = new_id()
    stored = store_original(get_data_dir(request), "geometry", gid, file.filename, data)
    metadata = {k: parsed[k] for k in parsed
                if k not in ("triangle_count", "bbox", "watertight",
                             "degenerate_triangle_count", "warnings")}
    geometry = Geometry(
        id=gid, project_id=project_id, filename=file.filename, stored_path=stored,
        file_format=fmt, unit=unit, size_bytes=len(data), sha256=sha256_hex(data),
        triangle_count=parsed["triangle_count"], bbox=parsed["bbox"],
        watertight=parsed["watertight"],
        degenerate_triangle_count=parsed["degenerate_triangle_count"],
        warnings=parsed["warnings"], metadata_json=metadata)
    db.add(geometry)
    db.commit()
    db.refresh(geometry)
    return geometry_dict(geometry)


@router.get("/projects/{project_id}/geometry")
def list_geometry(project_id: str, db: Session = Depends(get_db)):
    get_project_or_404(db, project_id)
    rows = db.scalars(select(Geometry).where(Geometry.project_id == project_id)
                      .order_by(Geometry.created_at)).all()
    return [geometry_dict(g) for g in rows]


def _get_geometry_or_404(db: Session, geometry_id: str) -> Geometry:
    geometry = db.get(Geometry, geometry_id)
    if geometry is None:
        raise HTTPException(status_code=404, detail=f"geometry '{geometry_id}' not found")
    return geometry


@router.get("/geometry/{geometry_id}")
def get_geometry(geometry_id: str, db: Session = Depends(get_db)):
    return geometry_dict(_get_geometry_or_404(db, geometry_id))


@router.get("/geometry/{geometry_id}/file")
def download_geometry_file(geometry_id: str, request: Request,
                           db: Session = Depends(get_db)):
    geometry = _get_geometry_or_404(db, geometry_id)
    path = get_data_dir(request) / geometry.stored_path
    if not path.exists():
        raise HTTPException(status_code=404, detail="stored geometry file is missing")
    media = "model/stl" if geometry.file_format == "stl" else "application/step"
    return Response(content=path.read_bytes(), media_type=media, headers={
        "Content-Disposition": f'attachment; filename="{geometry.filename}"'})


@router.delete("/geometry/{geometry_id}", status_code=204)
def delete_geometry(geometry_id: str, request: Request, db: Session = Depends(get_db)):
    geometry = _get_geometry_or_404(db, geometry_id)
    path = get_data_dir(request) / geometry.stored_path
    db.delete(geometry)
    db.commit()
    path.unlink(missing_ok=True)
    return None
