"""Materials with immutable version history: an edit creates a new version,
older versions are preserved."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import get_db
from ..models import Material, MaterialVersion, utcnow
from ..schemas import MaterialCreate, MaterialVersionCreate
from ..serializers import material_dict, material_version_dict

router = APIRouter(tags=["materials"])


def _get_material_or_404(db: Session, material_id: str) -> Material:
    material = db.get(Material, material_id)
    if material is None:
        raise HTTPException(status_code=404, detail=f"material '{material_id}' not found")
    return material


@router.post("/materials", status_code=201)
def create_material(body: MaterialCreate, db: Session = Depends(get_db)):
    material = Material(name=body.name, category=body.category,
                        description=body.description, source=body.source)
    db.add(material)
    db.flush()
    db.add(MaterialVersion(
        material_id=material.id, version_number=1,
        properties=[p.model_dump() for p in body.properties],
        change_note=body.change_note))
    db.commit()
    db.refresh(material)
    return material_dict(material)


@router.get("/materials")
def list_materials(db: Session = Depends(get_db)):
    rows = db.scalars(select(Material).order_by(Material.created_at)).all()
    return [material_dict(m) for m in rows]


@router.get("/materials/{material_id}")
def get_material(material_id: str, db: Session = Depends(get_db)):
    return material_dict(_get_material_or_404(db, material_id))


@router.post("/materials/{material_id}/versions", status_code=201)
def create_material_version(material_id: str, body: MaterialVersionCreate,
                            db: Session = Depends(get_db)):
    material = _get_material_or_404(db, material_id)
    next_number = max([v.version_number for v in material.versions], default=0) + 1
    version = MaterialVersion(
        material_id=material.id, version_number=next_number,
        properties=[p.model_dump() for p in body.properties],
        change_note=body.change_note)
    material.updated_at = utcnow()
    db.add(version)
    db.commit()
    db.refresh(version)
    return material_version_dict(version)


@router.get("/materials/{material_id}/versions")
def list_material_versions(material_id: str, db: Session = Depends(get_db)):
    material = _get_material_or_404(db, material_id)
    versions = sorted(material.versions, key=lambda v: v.version_number)
    return [material_version_dict(v) for v in versions]


@router.get("/materials/{material_id}/versions/{version_ref}")
def get_material_version(material_id: str, version_ref: str,
                         db: Session = Depends(get_db)):
    """version_ref may be a version UUID or a version number."""
    material = _get_material_or_404(db, material_id)
    for v in material.versions:
        if v.id == version_ref or str(v.version_number) == version_ref:
            return material_version_dict(v)
    raise HTTPException(status_code=404,
                        detail=f"version '{version_ref}' not found for this material")
