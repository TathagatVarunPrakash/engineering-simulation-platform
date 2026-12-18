"""Idempotent startup seeding: HTPB/AP propellant material preset and
the default rocket-engine project.

Runs on every startup (unless ESP_SEED_DEFAULTS=0) and only creates
what is missing, matched by name, so restarts and existing user
databases never get duplicates and user edits are never overwritten:
- material "HTPB/AP composite propellant" (from
  sample_data/materials/htpb_ap_propellant.json, validated through the
  same MaterialCreate schema as the API);
- project "Rocket engine (default)" holding the user's default
  model (DEFAULT_MODEL_PATH below) with the propellant assigned.

To swap in a different default model later: replace the file at
DEFAULT_MODEL_PATH (keep the name) or point the constant at the new
file, then delete the seeded project in the app (or use a fresh data
dir) so it re-seeds with the new geometry. Existing databases keep
their already-seeded geometry untouched.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import SCHEMA_VERSION
from ..config import resolve_sample_data_dir
from ..deps import sha256_hex, store_original
from ..models import (Assignment, Geometry, Material, MaterialVersion,
                      Project, new_id)
from ..schemas import MaterialCreate
from .geometry_parse import parse_stl, parse_step

log = logging.getLogger(__name__)

MATERIAL_NAME = "HTPB/AP composite propellant"
PROJECT_NAME = "Rocket engine (default)"
# The one path to change when swapping the default model. The geometry
# keeps the user's original filename in the app.
DEFAULT_MODEL_PATH = Path("cad") / "default_model.step"
DEFAULT_MODEL_FILENAME = "Rocket_engine.step"
MATERIAL_PRESET_PATH = Path("materials") / "htpb_ap_propellant.json"
DEFAULT_MODEL_UNIT = "mm"
BODY_NAME = "rocket engine (propellant)"


def _seed_material(db: Session, sample_dir: Path) -> Material | None:
    existing = db.scalars(select(Material)
                          .where(Material.name == MATERIAL_NAME)).first()
    if existing is not None:
        return existing
    preset_file = sample_dir / MATERIAL_PRESET_PATH
    if not preset_file.is_file():
        log.warning("seed: material preset %s not found, skipping",
                    preset_file)
        return None
    body = MaterialCreate(**json.loads(preset_file.read_text()))
    material = Material(name=body.name, category=body.category,
                        description=body.description, source=body.source)
    db.add(material)
    db.flush()
    db.add(MaterialVersion(
        material_id=material.id, version_number=1,
        properties=[p.model_dump() for p in body.properties],
        change_note=body.change_note))
    db.flush()
    log.info("seed: created material %r", MATERIAL_NAME)
    return material


def _seed_project(db: Session, data_dir: Path, sample_dir: Path,
                  material: Material | None) -> Project | None:
    existing = db.scalars(select(Project)
                          .where(Project.name == PROJECT_NAME)).first()
    if existing is not None:
        return existing
    grain_file = sample_dir / DEFAULT_MODEL_PATH
    if not grain_file.is_file():
        log.warning("seed: default model %s not found, skipping project",
                    grain_file)
        return None
    data = grain_file.read_bytes()
    ext = grain_file.suffix.lower()
    fmt = "step" if ext in {".step", ".stp"} else "stl"
    parsed = (parse_step(data, DEFAULT_MODEL_UNIT) if fmt == "step"
              else parse_stl(data, DEFAULT_MODEL_UNIT))

    project = Project(
        name=PROJECT_NAME,
        description="Default model Rocket_engine.step (AP214 STEP, "
                    "bbox 103 x 42.6 x 42.9 mm) with the HTPB/AP "
                    "composite propellant material assigned.",
        schema_version=SCHEMA_VERSION)
    db.add(project)
    db.flush()

    gid = new_id()
    stored = store_original(data_dir, "geometry", gid,
                            DEFAULT_MODEL_FILENAME, data)
    metadata = {k: parsed[k] for k in parsed
                if k not in ("triangle_count", "bbox", "watertight",
                             "degenerate_triangle_count", "warnings")}
    metadata["seeded_default"] = True
    metadata["original_filename"] = DEFAULT_MODEL_FILENAME
    metadata["seeded_from"] = str(DEFAULT_MODEL_PATH)
    geometry = Geometry(
        id=gid, project_id=project.id, filename=DEFAULT_MODEL_FILENAME,
        stored_path=stored, file_format=fmt, unit=DEFAULT_MODEL_UNIT,
        size_bytes=len(data), sha256=sha256_hex(data),
        triangle_count=parsed["triangle_count"], bbox=parsed["bbox"],
        watertight=parsed["watertight"],
        degenerate_triangle_count=parsed["degenerate_triangle_count"],
        warnings=parsed["warnings"], metadata_json=metadata)
    db.add(geometry)
    db.flush()

    if material is not None:
        versions = sorted(material.versions, key=lambda v: v.version_number)
        if versions:
            db.add(Assignment(project_id=project.id, geometry_id=geometry.id,
                              material_id=material.id,
                              material_version_id=versions[-1].id,
                              body_name=BODY_NAME))
    log.info("seed: created project %r with default model", PROJECT_NAME)
    return project


def seed_defaults(session_factory, data_dir: Path) -> dict:
    """Seed material + default project if absent. Never raises: a
    seeding problem must not stop the app from starting."""
    sample_dir = resolve_sample_data_dir()
    if sample_dir is None:
        log.warning("seed: sample_data not found, skipping")
        return {"seeded": False, "reason": "sample_data not found"}
    db: Session = session_factory()
    try:
        material = _seed_material(db, sample_dir)
        project = _seed_project(db, Path(data_dir), sample_dir, material)
        db.commit()
        return {"seeded": True,
                "material_id": material.id if material else None,
                "project_id": project.id if project else None}
    except Exception:  # noqa: BLE001 - startup must survive seeding bugs
        db.rollback()
        log.exception("seed: failed, continuing without defaults")
        return {"seeded": False, "reason": "seeding error (see log)"}
    finally:
        db.close()
