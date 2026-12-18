"""Uncertainty (Monte Carlo) and bar-benchmark endpoints. Runs are stored
as analysis-run records when a project_id is supplied."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import get_db, get_project_or_404
from ..models import AnalysisRun
from ..schemas import BenchmarkBarRequest, UncertaintyRunRequest
from ..serializers import run_dict
from ..services.analysis import run_bar_benchmark, run_monte_carlo, validate_variable

router = APIRouter(tags=["analysis"])


def _store_run(db, project_id, run_type, inputs, outputs):
    if project_id:
        get_project_or_404(db, project_id)
    run = AnalysisRun(project_id=project_id, run_type=run_type, inputs=inputs,
                      outputs=outputs, provenance=outputs.get("provenance", {}))
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


@router.post("/uncertainty/run")
def uncertainty_run(body: UncertaintyRunRequest, db: Session = Depends(get_db)):
    if body.project_id:
        get_project_or_404(db, body.project_id)
    variables = [validate_variable(v.model_dump()) for v in body.variables]
    result = run_monte_carlo(variables, body.operation, body.n_samples, body.seed)
    if body.project_id:
        run = _store_run(db, body.project_id, "uncertainty",
                         body.model_dump(), result)
        result = {**result, "run_id": run.id, "project_id": body.project_id}
    return result


@router.get("/uncertainty/runs")
def list_uncertainty_runs(db: Session = Depends(get_db)):
    rows = db.scalars(select(AnalysisRun)
                      .where(AnalysisRun.run_type == "uncertainty")
                      .order_by(AnalysisRun.created_at)).all()
    return [run_dict(r) for r in rows]


@router.post("/benchmark/bar")
def benchmark_bar(body: BenchmarkBarRequest, db: Session = Depends(get_db)):
    if body.project_id:
        get_project_or_404(db, body.project_id)
    result = run_bar_benchmark(body.length_mm, body.area_mm2,
                               body.youngs_modulus_mpa, body.force_n,
                               body.element_counts, body.area_end_mm2)
    if body.project_id:
        run = _store_run(db, body.project_id, "benchmark_bar",
                         body.model_dump(), result)
        result = {**result, "run_id": run.id, "project_id": body.project_id}
    return result
