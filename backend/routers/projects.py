"""Projects CRUD, duplicate, export manifest, assignments, run listing."""
from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import SCHEMA_VERSION
from ..deps import get_data_dir, get_db, get_project_or_404
from ..models import (AnalysisRun, Assignment, EnvironmentDataset, Geometry,
                      Material, MaterialVersion, Project, new_id, utcnow)
from ..schemas import AssignmentCreate, ProjectCreate, ProjectPatch
from ..serializers import (assignment_dict, environment_dict, geometry_dict,
                           material_dict, material_version_dict, project_dict,
                           run_dict)

router = APIRouter(tags=["projects"])


@router.post("/projects", status_code=201)
def create_project(body: ProjectCreate, db: Session = Depends(get_db)):
    project = Project(name=body.name, description=body.description,
                      schema_version=SCHEMA_VERSION)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project_dict(project)


@router.get("/projects")
def list_projects(db: Session = Depends(get_db)):
    rows = db.scalars(select(Project).order_by(Project.created_at)).all()
    return [project_dict(p) for p in rows]


@router.get("/projects/{project_id}")
def get_project(project_id: str, db: Session = Depends(get_db)):
    return project_dict(get_project_or_404(db, project_id))


@router.patch("/projects/{project_id}")
def patch_project(project_id: str, body: ProjectPatch, db: Session = Depends(get_db)):
    project = get_project_or_404(db, project_id)
    if body.name is not None:
        project.name = body.name
    if body.description is not None:
        project.description = body.description
    project.updated_at = utcnow()
    db.commit()
    db.refresh(project)
    return project_dict(project)


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project_id: str, db: Session = Depends(get_db)):
    project = get_project_or_404(db, project_id)
    db.delete(project)
    db.commit()
    return None


def _copy_stored_file(data_dir: Path, rel_path: str, new_record_id: str) -> str:
    src = data_dir / rel_path
    dest_rel = Path(rel_path).parent / f"{new_record_id}_{Path(rel_path).name.split('_', 1)[-1]}"
    dest = data_dir / dest_rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.exists():
        shutil.copyfile(src, dest)
    return str(dest_rel)


@router.post("/projects/{project_id}/duplicate", status_code=201)
def duplicate_project(project_id: str, request: Request, db: Session = Depends(get_db)):
    """Deep-copy the project: geometries and environment files are copied,
    assignments are remapped; analysis runs (history) are not copied."""
    source = get_project_or_404(db, project_id)
    data_dir = get_data_dir(request)
    clone = Project(name=f"{source.name} (copy)", description=source.description,
                    schema_version=source.schema_version)
    db.add(clone)
    db.flush()

    geometry_id_map = {}
    for g in source.geometries:
        gid = new_id()
        geometry_id_map[g.id] = gid
        db.add(Geometry(
            id=gid, project_id=clone.id, filename=g.filename,
            stored_path=_copy_stored_file(data_dir, g.stored_path, gid),
            file_format=g.file_format, unit=g.unit, size_bytes=g.size_bytes,
            sha256=g.sha256, triangle_count=g.triangle_count, bbox=g.bbox,
            watertight=g.watertight,
            degenerate_triangle_count=g.degenerate_triangle_count,
            warnings=list(g.warnings or []), metadata_json=dict(g.metadata_json or {})))
    for e in source.environment_datasets:
        eid = new_id()
        db.add(EnvironmentDataset(
            id=eid, project_id=clone.id, filename=e.filename,
            stored_path=_copy_stored_file(data_dir, e.stored_path, eid),
            size_bytes=e.size_bytes, sha256=e.sha256, summary=dict(e.summary or {})))
    for a in source.assignments:
        if a.geometry_id in geometry_id_map:
            db.add(Assignment(project_id=clone.id,
                              geometry_id=geometry_id_map[a.geometry_id],
                              material_id=a.material_id,
                              material_version_id=a.material_version_id,
                              body_name=a.body_name))
    db.commit()
    db.refresh(clone)
    return project_dict(clone)


@router.get("/projects/{project_id}/export")
def export_project(project_id: str, db: Session = Depends(get_db)):
    project = get_project_or_404(db, project_id)
    assignments = []
    for a in project.assignments:
        material = db.get(Material, a.material_id)
        version = db.get(MaterialVersion, a.material_version_id)
        entry = assignment_dict(a)
        entry["material"] = material_dict(material) if material else None
        entry["material_version"] = material_version_dict(version) if version else None
        assignments.append(entry)
    checksums = (
        [{"kind": "geometry", "id": g.id, "filename": g.filename, "sha256": g.sha256}
         for g in project.geometries]
        + [{"kind": "environment", "id": e.id, "filename": e.filename, "sha256": e.sha256}
           for e in project.environment_datasets])
    return {
        "schema_version": SCHEMA_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "project": project_dict(project),
        "geometries": [geometry_dict(g) for g in project.geometries],
        "material_assignments": assignments,
        "environment_datasets": [environment_dict(e) for e in project.environment_datasets],
        "analysis_runs": [run_dict(r) for r in project.runs],
        "file_checksums": checksums,
    }


@router.post("/projects/{project_id}/assignments", status_code=201)
def create_assignment(project_id: str, body: AssignmentCreate,
                      db: Session = Depends(get_db)):
    get_project_or_404(db, project_id)
    geometry = db.get(Geometry, body.geometry_id)
    if geometry is None:
        raise HTTPException(status_code=404, detail=f"geometry '{body.geometry_id}' not found")
    if geometry.project_id != project_id:
        raise HTTPException(status_code=422,
                            detail="geometry does not belong to this project")
    material = db.get(Material, body.material_id)
    if material is None:
        raise HTTPException(status_code=404, detail=f"material '{body.material_id}' not found")
    if body.material_version_id:
        version = db.get(MaterialVersion, body.material_version_id)
        if version is None or version.material_id != material.id:
            raise HTTPException(status_code=422,
                                detail="material_version_id does not belong to this material")
    else:
        versions = sorted(material.versions, key=lambda v: v.version_number)
        if not versions:
            raise HTTPException(status_code=422, detail="material has no versions")
        version = versions[-1]
    assignment = Assignment(project_id=project_id, geometry_id=geometry.id,
                            material_id=material.id, material_version_id=version.id,
                            body_name=body.body_name)
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment_dict(assignment)


@router.get("/projects/{project_id}/assignments")
def list_assignments(project_id: str, db: Session = Depends(get_db)):
    get_project_or_404(db, project_id)
    rows = db.scalars(select(Assignment).where(Assignment.project_id == project_id)
                      .order_by(Assignment.created_at)).all()
    return [assignment_dict(a) for a in rows]


@router.delete("/projects/{project_id}/assignments/{assignment_id}", status_code=204)
def delete_assignment(project_id: str, assignment_id: str, db: Session = Depends(get_db)):
    get_project_or_404(db, project_id)
    assignment = db.get(Assignment, assignment_id)
    if assignment is None or assignment.project_id != project_id:
        raise HTTPException(status_code=404, detail="assignment not found in this project")
    db.delete(assignment)
    db.commit()
    return None


@router.get("/projects/{project_id}/runs")
def list_project_runs(project_id: str, db: Session = Depends(get_db)):
    get_project_or_404(db, project_id)
    rows = db.scalars(select(AnalysisRun).where(AnalysisRun.project_id == project_id)
                      .order_by(AnalysisRun.created_at)).all()
    return [run_dict(r) for r in rows]
