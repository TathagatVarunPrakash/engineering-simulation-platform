"""Propellant internal-ballistics endpoint.

POST /api/propellant/ballistics - Saint-Robert burn rate, mass
generation, equilibrium chamber pressure, thrust and burn-time
estimates. Properties come from the named material's latest version
when material_id is given, else the representative AP/HTPB defaults.
Stored as an analysis run when project_id is supplied.
GET /api/propellant/defaults - default grain + property defaults the
frontend panel pre-fills from.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..deps import get_db, get_project_or_404
from ..models import AnalysisRun, Material
from ..schemas import BallisticsRequest
from ..services.propellant import (defaults_payload,
                                   properties_from_material, run_ballistics)

router = APIRouter(tags=["propellant"])


@router.get("/propellant/defaults")
def propellant_defaults():
    return defaults_payload()


@router.post("/propellant/ballistics")
def propellant_ballistics(body: BallisticsRequest,
                          db: Session = Depends(get_db)):
    if body.project_id:
        get_project_or_404(db, body.project_id)
    props = properties_from_material(None)
    if body.material_id:
        material = db.get(Material, body.material_id)
        if material is None:
            raise HTTPException(
                status_code=404,
                detail=f"material '{body.material_id}' not found")
        versions = sorted(material.versions, key=lambda v: v.version_number)
        if versions:
            props = properties_from_material(versions[-1].properties)
    try:
        result = run_ballistics(
            pressure_mpa=body.pressure_mpa,
            grain_temperature_c=body.grain_temperature_c,
            burning_area_m2=body.burning_area_m2,
            throat_area_m2=body.throat_area_m2,
            thrust_coefficient=body.thrust_coefficient,
            web_thickness_mm=body.web_thickness_mm,
            props=props)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if body.project_id:
        run = AnalysisRun(project_id=body.project_id,
                          run_type="propellant_ballistics",
                          inputs=body.model_dump(), outputs=result,
                          provenance={"material_id": body.material_id})
        db.add(run)
        db.commit()
        db.refresh(run)
        result = {**result, "run_id": run.id, "project_id": body.project_id}
    return result
