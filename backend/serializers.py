"""ORM -> JSON-able dicts."""
from __future__ import annotations


def _iso(dt):
    return dt.isoformat() if dt is not None else None


def project_dict(p) -> dict:
    return {"id": p.id, "name": p.name, "description": p.description,
            "schema_version": p.schema_version,
            "created_at": _iso(p.created_at), "updated_at": _iso(p.updated_at)}


def geometry_dict(g) -> dict:
    meta = g.metadata_json or {}
    return {
        "id": g.id, "project_id": g.project_id, "filename": g.filename,
        "file_format": g.file_format, "format": g.file_format, "unit": g.unit,
        "size_bytes": g.size_bytes, "sha256": g.sha256,
        "triangle_count": g.triangle_count, "bbox": g.bbox,
        "watertight": g.watertight,
        "degenerate_triangle_count": g.degenerate_triangle_count,
        "degenerate_count": g.degenerate_triangle_count,
        "entity_count": meta.get("entity_count"),
        "warnings": g.warnings or [],
        "preview_status": meta.get("preview_status"),
        "metadata": meta,
        "created_at": _iso(g.created_at),
    }


def material_version_dict(v) -> dict:
    return {"id": v.id, "material_id": v.material_id,
            "version_number": v.version_number, "properties": v.properties or [],
            "change_note": v.change_note, "created_at": _iso(v.created_at)}


def material_dict(m) -> dict:
    versions = sorted(m.versions, key=lambda v: v.version_number)
    latest = versions[-1] if versions else None
    return {"id": m.id, "name": m.name, "category": m.category,
            "description": m.description, "source": m.source,
            "version_count": len(versions),
            "version": latest.version_number if latest else None,
            "properties": (latest.properties or []) if latest else [],
            "latest_version": material_version_dict(latest) if latest else None,
            "created_at": _iso(m.created_at), "updated_at": _iso(m.updated_at)}


def assignment_dict(a) -> dict:
    return {"id": a.id, "project_id": a.project_id, "geometry_id": a.geometry_id,
            "material_id": a.material_id, "material_version_id": a.material_version_id,
            "body_name": a.body_name, "created_at": _iso(a.created_at)}


def environment_dict(e) -> dict:
    return {"id": e.id, "project_id": e.project_id, "filename": e.filename,
            "size_bytes": e.size_bytes, "sha256": e.sha256,
            "summary": e.summary or {},
            "row_count": (e.summary or {}).get("count"),
            "created_at": _iso(e.created_at)}


def run_dict(r) -> dict:
    return {"id": r.id, "project_id": r.project_id, "run_type": r.run_type,
            "inputs": r.inputs or {}, "outputs": r.outputs or {},
            "provenance": r.provenance or {}, "created_at": _iso(r.created_at)}
