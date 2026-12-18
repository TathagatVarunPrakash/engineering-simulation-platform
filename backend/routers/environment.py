"""Environment CSV datasets: validated import, summary, raw download."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import MAX_UPLOAD_BYTES
from ..deps import get_data_dir, get_db, get_project_or_404, sha256_hex, store_original
from ..models import EnvironmentDataset, new_id
from ..serializers import environment_dict
from ..services.environment import (EnvironmentValidationError,
                                    parse_environment_csv)

router = APIRouter(tags=["environment"])


@router.post("/projects/{project_id}/environment", status_code=201)
async def upload_environment(project_id: str, request: Request,
                             file: UploadFile = File(...),
                             db: Session = Depends(get_db)):
    get_project_or_404(db, project_id)
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="file exceeds the 50 MB upload limit")
    try:
        summary = parse_environment_csv(data)
    except EnvironmentValidationError as exc:
        # Whole import rejected; nothing stored.
        raise HTTPException(status_code=422,
                            detail={"message": "environment CSV validation failed",
                                    "errors": exc.errors})
    eid = new_id()
    stored = store_original(get_data_dir(request), "environment", eid,
                            file.filename or "environment.csv", data)
    dataset = EnvironmentDataset(
        id=eid, project_id=project_id, filename=file.filename or "environment.csv",
        stored_path=stored, size_bytes=len(data), sha256=sha256_hex(data),
        summary=summary)
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return environment_dict(dataset)


@router.get("/projects/{project_id}/environment")
def list_environment(project_id: str, db: Session = Depends(get_db)):
    get_project_or_404(db, project_id)
    rows = db.scalars(select(EnvironmentDataset)
                      .where(EnvironmentDataset.project_id == project_id)
                      .order_by(EnvironmentDataset.created_at)).all()
    return [environment_dict(e) for e in rows]


def _get_dataset_or_404(db: Session, dataset_id: str) -> EnvironmentDataset:
    dataset = db.get(EnvironmentDataset, dataset_id)
    if dataset is None:
        raise HTTPException(status_code=404,
                            detail=f"environment dataset '{dataset_id}' not found")
    return dataset


@router.get("/environment/{dataset_id}")
def get_environment(dataset_id: str, db: Session = Depends(get_db)):
    return environment_dict(_get_dataset_or_404(db, dataset_id))


@router.get("/environment/{dataset_id}/raw")
def download_environment_raw(dataset_id: str, request: Request,
                             db: Session = Depends(get_db)):
    dataset = _get_dataset_or_404(db, dataset_id)
    path = get_data_dir(request) / dataset.stored_path
    if not path.exists():
        raise HTTPException(status_code=404, detail="stored raw CSV is missing")
    return Response(content=path.read_bytes(), media_type="text/csv", headers={
        "Content-Disposition": f'attachment; filename="{dataset.filename}"'})
